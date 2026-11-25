/* A fake Refund Desk with the replies the desk's HTTP interface gives (agent/server.py in the crew starter), so the
   client and the screen are tested against the contract with no desk running. Every request is kept, with its headers. */
import type { FetchLike } from "../src/desk";

type Call = { method: string; path: string; headers: Record<string, string>; body?: any };
type Run = { thread: string; asked_by: string; message: string; status: string; args: { order_id: string; amount: number } };

export function fakeDesk(opts: { down?: boolean } = {}) {
  let down = !!opts.down;
  const calls: Call[] = [];
  const runs: Run[] = [];
  let n = 0;
  const reply = (status: number, data: unknown) => ({ status, text: async () => JSON.stringify(data) }) as unknown as Response;

  const fetchFn: FetchLike = async (url, init = {}) => {
    const headers = { ...((init.headers as Record<string, string>) || {}) };
    const path = url.replace(/^https?:\/\/[^/]+/, "");
    const body = init.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ method: init.method || "GET", path, headers, body });
    if (down) throw new TypeError("Network request failed");
    const token = (headers["Authorization"] || "").replace(/^Bearer /, "");
    const user = token ? `token:${token}` : headers["X-Demo-User"];
    if (path === "/health") return reply(200, { ok: true, waiting: runs.filter((r) => r.status === "awaiting_approval").length });
    if (!user) return reply(401, { error: "name a demo user in X-Demo-User: sam, ana, vic" });
    if (path === "/ask") {
      const message: string = body?.message || "";
      const thread = `t${String(++n).padStart(11, "0")}`;
      if (/refund/i.test(message) && /ORD-1003/.test(message)) {
        return reply(200, {
          output: "I have not done it: 310.00 is above the refunds clerk's limit of 300.00; a person in finance handles it.",
          outcome: "refused", agents: [{ agent: "planner" }, { agent: "refunds" }], thread_id: thread,
        });
      }
      if (/refund/i.test(message)) {
        runs.push({ thread, asked_by: user, message, status: "awaiting_approval", args: { order_id: "ORD-1002", amount: 42.5 } });
        return reply(202, {
          output: "This needs approval from a person before it can go ahead: issue_refund. It is waiting; nothing has been changed.",
          outcome: "awaiting_approval", agents: [{ agent: "planner" }, { agent: "refunds" }], thread_id: thread,
        });
      }
      if (/</.test(message)) {
        return reply(200, { output: "You said <b>bold</b> <script>alert(1)</script>", outcome: "answered", agents: [{ agent: "planner" }], thread_id: thread });
      }
      return reply(200, {
        output: "Order ORD-1001 is shipped with DHL.", outcome: "answered",
        agents: [{ agent: "planner" }, { agent: "orders" }, { agent: "orders" }], thread_id: thread,
      });
    }
    if (path === "/runs") {
      if (user !== "ana") return reply(403, { error: "only an approver sees what waits" });
      return reply(200, {
        waiting: runs.filter((r) => r.status === "awaiting_approval").map((r) => ({
          thread: r.thread, asked_by: r.asked_by, role: "support", message: r.message, waiting_for: [{ name: "issue_refund", args: r.args }],
        })),
      });
    }
    const m = path.match(/^\/runs\/([^/]+)\/(approve|decline)$/);
    if (m) {
      const run = runs.find((r) => r.thread === decodeURIComponent(m[1]));
      if (!run) return reply(404, { error: "no such run" });
      if (user !== "ana") return reply(403, { error: "only an approver may answer a waiting action" });
      if (run.asked_by === user) return reply(403, { error: "nobody approves a request they made: ask another approver" });
      if (run.status !== "awaiting_approval") return reply(409, { error: `the run is ${run.status}, not waiting`, answered_by: "ana" });
      run.status = m[2] === "approve" ? "acted" : "declined";
      return reply(200, m[2] === "approve"
        ? { output: `Refund RF-7001 of 42.50 has been issued for order ${run.args.order_id}.`, outcome: "acted", answered_by: user, agents: [{ agent: "planner" }, { agent: "refunds" }] }
        : { output: `The refund for order ${run.args.order_id} was not issued: a person declined it.`, outcome: "declined", answered_by: user, agents: [{ agent: "planner" }, { agent: "refunds" }] });
    }
    return reply(404, { error: "not found" });
  };
  return { fetchFn, calls, runs, setDown: (v: boolean) => { down = v; } };
}
