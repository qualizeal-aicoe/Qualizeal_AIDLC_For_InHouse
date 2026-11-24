/**
 * The agent over HTTP: ask, answer what waits for a person, and health. A waiting run lives in the state database
 * (src/durable.ts), so a restart, a deploy or a rollback does not lose it, and any instance can answer it.
 *
 *   GET  /health                          {"status": "ok", "waiting": n}: no sign-in, for the container check and the platform
 *   POST /ask                {"message"}  the result; a run that waits says so, with its thread
 *   GET  /runs/<thread>                   how the run stands and what waits (its asker or an approver)
 *   POST /runs/<thread>/approve           the result after a person's yes
 *   POST /runs/<thread>/decline           the result after a person's no
 *   POST /runs/<thread>/decided {"approve"}  in shadow: what a person did about the agent's proposal (src/rollout.ts)
 *
 * Who is asking comes from the identity provider, never from the body (go-live gate 1, src/identity.ts). The role is the
 * first of access.groupRoles the person's groups name (gate 2); approving needs one of access.approverGroups, and nobody
 * approves a request they made.
 *
 * Backpressure: at most policy.maxRunsAtOnce runs at once, policy.queue more waiting up to policy.queueWaitS for a turn,
 * and policy.ratePerMinute requests a minute for each person. Past any of them the answer is 429 with Retry-After, before
 * a run starts: a refused request leaves no thread, no state and nothing changed. Every reply is checked against
 * REPLY_SCHEMA before it is sent; one that does not fit is never sent (500, and an audit line).
 *
 *   npx tsx src/server.ts [--host 127.0.0.1] [--port 8080]      npx tsx src/server.ts --health   (the image's health check)
 */
import { createServer, request, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { pathToFileURL } from "node:url";
import { answer, run } from "./agent.ts";
import { append as audit } from "./audit.ts";
import { load, waiting } from "./durable.ts";
import { validate, type Schema } from "./guardrails.ts";
import { conf, Refused, who as identify, type Who } from "./identity.ts";
import { access, policy } from "./policy.ts";
import { decide } from "./rollout.ts";

const MAX_BODY = 64 * 1024;
const MAX_MESSAGE = 4000;
const TIMEOUT_MS = 30_000;   // a client that has not sent its whole request by then is dropped, so it cannot hold the server
const RUN = /^\/runs\/([0-9a-f]{32})(?:\/(approve|decline|decided))?$/;
const OUTCOMES = ["acted", "answered", "refused", "withheld", "awaiting_approval", "proposed", "declined", "failed"];
const CALL: Schema = { type: "object", required: ["name", "status"], properties: { name: { type: "string", maxLength: 200 },
  status: { type: "string", enum: ["ok", "pending", "denied", "invalid", "proposed", "not_allowed", "failed", "error"] } } };
export const REPLY_SCHEMA: Schema = { type: "object", required: ["output", "outcome", "thread_id", "tool_calls", "ai_generated"], properties: {
  output: { type: "string", maxLength: 20000 }, outcome: { type: "string", enum: OUTCOMES }, thread_id: { type: "string", pattern: "^[0-9a-f]{32}$" },
  tool_calls: { type: "array", maxItems: 50, items: CALL }, ai_generated: { type: "boolean" }, ai_notice: { type: "string" }, awaiting_approval: { type: "boolean" } } };

/** Backpressure for the interface: runs at once, a short queue, and a token bucket for each person. */
export class Limits {
  private running = 0;
  private waiters: Array<() => void> = [];
  private buckets = new Map<string, { tokens: number; at: number }>();
  constructor(readonly runs: number, readonly queue: number, readonly waitS: number, readonly perMinute: number) {}

  /** 0 when this person may ask now, else the seconds until they may. */
  rate(who: string): number {
    const now = Date.now() / 1000;
    const b = this.buckets.get(who) ?? { tokens: this.perMinute, at: now };
    const tokens = Math.min(this.perMinute, b.tokens + ((now - b.at) * this.perMinute) / 60);
    if (tokens >= 1) {
      this.buckets.set(who, { tokens: tokens - 1, at: now });
      return 0;
    }
    this.buckets.set(who, { tokens, at: now });
    return Math.max(1, Math.ceil(((1 - tokens) * 60) / this.perMinute));
  }

  /** 0 with a turn taken (leave() gives it back), else the seconds to wait before trying again. */
  enter(): Promise<number> {
    const later = Math.max(1, Math.ceil(this.waitS / 2));
    if (this.running < Math.max(1, this.runs)) {
      this.running++;
      return Promise.resolve(0);
    }
    if (this.waiters.length >= Math.max(0, this.queue)) return Promise.resolve(later);
    return new Promise<number>((resolve) => {
      const go = () => {
        clearTimeout(timer);
        this.running++;
        resolve(0);
      };
      const timer = setTimeout(() => {
        const i = this.waiters.indexOf(go);
        if (i >= 0) this.waiters.splice(i, 1);
        resolve(later);
      }, this.waitS * 1000);
      this.waiters.push(go);
    });
  }

  leave(): void {
    this.running--;
    const next = this.waiters.shift();
    if (next) next();
  }
}

export const limits = (): Limits => new Limits(policy.maxRunsAtOnce, policy.queue, policy.queueWaitS, policy.ratePerMinute);

const roleOf = (groups: string[]): string | undefined => Object.entries(access.groupRoles).find(([g]) => groups.includes(g))?.[1];
const approver = (groups: string[]): boolean => access.approverGroups.some((g) => groups.includes(g));
const pub = (r: Record<string, unknown>) => { const { state: _s, ...rest } = r; return rest; };

function send(res: ServerResponse, status: number, body: unknown, retryAfter = 0): void {
  const data = Buffer.from(JSON.stringify(body));
  res.writeHead(status, { "Content-Type": "application/json", "Content-Length": data.length, "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
    ...(retryAfter ? { "Retry-After": String(retryAfter) } : {}) });
  res.end(data);
}

/** A run's result, sent only when it fits REPLY_SCHEMA (OWASP LLM05: output checked before it goes on). */
function reply(res: ServerResponse, status: number, r: Record<string, unknown>, w: Who): void {
  const out = pub(r);
  const bad = validate(out, REPLY_SCHEMA, "reply");
  if (bad.length) {
    audit("schema", w.user, String(out.role ?? ""), { run_id: String(out.thread_id ?? ""), problems: bad.slice(0, 5) });
    return send(res, 500, { error: "the reply did not match its schema, so it was not sent" });
  }
  send(res, status, out);
}

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  let n = 0;
  for await (const c of req) {
    n += (c as Buffer).length;
    if (n > MAX_BODY) throw new Error("too large");
    chunks.push(c as Buffer);
  }
  const data = JSON.parse(Buffer.concat(chunks).toString("utf8") || "null");
  if (!data || typeof data !== "object" || Array.isArray(data)) throw new Error("not an object");
  return data as Record<string, unknown>;
}

async function caller(req: IncomingMessage, keys?: any[]): Promise<Who> {
  const demo = String(req.headers["x-demo-user"] ?? "");
  const c = conf();
  if (c.mode === "demo" && !(demo in access.demoUsers)) throw new Refused(401, `name a demo user in X-Demo-User: ${Object.keys(access.demoUsers).join(", ")}`);
  return identify(c, req.headers, req.socket.remoteAddress ?? "", demo, access.demoUsers[demo] ?? [], keys);
}

export function makeServer(keys?: any[], lim: Limits = limits()): Server {
  const busy = async (w: Who): Promise<number> => lim.rate(w.user) || lim.enter();   // 0: a turn is held until lim.leave()
  const srv = createServer(async (req, res) => {
    try {
      const path = (req.url ?? "/").split("?")[0];
      if (req.method === "GET" && path === "/health") {
        try {
          return send(res, 200, { status: "ok", waiting: waiting().length });
        } catch (e) {
          return send(res, 503, { status: "unavailable", error: (e as Error).name });
        }
      }
      const m = RUN.exec(path);
      if (!(req.method === "POST" && path === "/ask") && !m) return send(res, 404, { error: "not found" });
      let w: Who;
      try {
        w = await caller(req, keys);
      } catch (e) {
        if (e instanceof Refused) return send(res, e.status, { error: e.message });
        throw e;
      }
      if (req.method === "GET" && m && !m[2]) {
        const saved = load(m[1]);
        if (!saved || (saved.actor !== w.user && !approver(w.groups))) return send(res, 404, { error: "no such run" });
        return send(res, 200, { thread: saved.thread, status: saved.status, asked_by: saved.actor, role: saved.role,
          waiting_for: saved.pending.map((c: any) => ({ name: c.name, args: c.args })), answered_by: saved.answered_by,
          result: saved.answer ? JSON.parse(saved.answer) : null });
      }
      if (req.method !== "POST") return send(res, 404, { error: "not found" });
      if (path === "/ask") {
        const role = roleOf(w.groups);
        if (!role) return send(res, 403, { error: "none of your groups may use this agent" });
        let msg: string;
        try {
          msg = String((await body(req)).message ?? "").trim();
        } catch {
          return send(res, 400, { error: 'send JSON: {"message": "..."}' });
        }
        if (!msg || msg.length > MAX_MESSAGE) return send(res, 400, { error: `the message must be 1 to ${MAX_MESSAGE} characters` });
        const wait = await busy(w);
        if (wait) return send(res, 429, { error: "too many requests: try again shortly" }, wait);
        let r;
        try {
          r = await run(msg, undefined, { role, actor: w.user });
        } finally {
          lim.leave();
        }
        return reply(res, r.awaiting_approval ? 202 : 200, r as Record<string, unknown>, w);
      }
      const [, t, verb] = m!;
      if (!approver(w.groups)) return send(res, 403, { error: "only an approver may answer a waiting action" });
      const saved = load(t);
      if (!saved) return send(res, 404, { error: "no such run" });
      if (saved.actor === w.user && !access.selfApproval) return send(res, 403, { error: "nobody approves a request they made: ask another approver" });
      if (verb === "decided") {   // shadow: what a person did about the agent's proposal, kept as the agent's record; nothing runs
        if (saved.status !== "proposed") return send(res, 409, { error: `the run is ${saved.status}, not a proposal` });
        let approve: unknown;
        try {
          approve = (await body(req)).approve;
        } catch {
          approve = undefined;
        }
        if (typeof approve !== "boolean") return send(res, 400, { error: 'send JSON: {"approve": true} when you did what the agent proposed, false when not' });
        if (!decide(t, approve, w.user, "shadow")) return send(res, 409, { error: "what was done about this proposal is already recorded" });
        audit("decided", w.user, saved.role ?? "", { run_id: t, approve, mode: "shadow" });
        return send(res, 200, { thread: t, recorded: approve ? "approve" : "decline", by: w.user });
      }
      if (saved.status !== "awaiting_approval") return send(res, 409, { error: `the run is ${saved.status}, not waiting`, answered_by: saved.answered_by });
      const wait = await busy(w);
      if (wait) return send(res, 429, { error: "too many requests: try again shortly" }, wait);
      let done;
      try {
        done = await answer(t, verb === "approve", w.user);
      } finally {
        lim.leave();
      }
      return reply(res, 200, done as Record<string, unknown>, w);
    } catch (e) {
      return send(res, 500, { error: `the run failed (${(e as Error).name})` });
    }
  });
  srv.requestTimeout = TIMEOUT_MS;   // the whole request, headers and body, within this time
  srv.headersTimeout = TIMEOUT_MS;
  return srv;
}

/** The image's health check: a server here must answer /health; with none running (the image runs its gold set), the
 *  agent must load. */
async function health(port: number): Promise<number> {
  const status = await new Promise<number>((resolve) => {
    const r = request({ host: "127.0.0.1", port, path: "/health", timeout: 5000 }, (res) => { res.resume(); resolve(res.statusCode ?? 0); });
    r.on("error", () => resolve(-1));
    r.on("timeout", () => { r.destroy(); resolve(0); });
    r.end();
  });
  if (status === -1) {
    await import("./agent.ts");
    return 0;
  }
  return status === 200 ? 0 : 1;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const args = process.argv.slice(2);
  const opt = (n: string, d: string) => (args.includes(n) ? args[args.indexOf(n) + 1] : d);
  const port = Number(opt("--port", process.env.AGENT_PORT ?? "8080"));
  if (args.includes("--health")) process.exit(await health(port));
  const host = opt("--host", process.env.AGENT_HOST ?? "127.0.0.1");
  makeServer().listen(port, host, () => console.log(`Serving on http://${host}:${port} (identity: ${conf().mode}); Ctrl+C stops it.`));
}
