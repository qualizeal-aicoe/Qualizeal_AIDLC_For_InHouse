/** Trust before automation: how far the agent may act on its own. One setting, policy.rollout (or AGENT_ROLLOUT):
 *
 *   shadow  The agent proposes and nothing runs. What it would have done is kept as a proposal, and a person records
 *           what they did (POST /runs/<thread>/decided), so the agent builds a record against people before it acts.
 *   assist  Every action that changes something waits for a person: the default, and where every agent starts.
 *   auto    An action runs without a person only when every rule below holds; otherwise it waits, as in assist:
 *             - the tool may run on its own at all, within its amount limit (policy.autoLimits)
 *             - the order numbers and amounts in its arguments came from the person or a tool, none made up
 *             - neither filter found anything in the message (no masked number, no secret)
 *             - the role may act on its own (policy.autoRoles)
 *             - on this tool, people agreed with the agent's proposals at least policy.autoMatchFloor of the time over
 *               at least policy.autoMinCases decisions (the last policy.autoWindow of them)
 *
 * Before any of that, at the gate: a call whose arguments fail their schema (policy.toolArgs) is refused there and then,
 * so a person is never asked to approve it and nothing runs.
 *
 * Each proposal, and what a person decided about it, is a row in the state database's decisions table: approve or
 * decline in assist, a person's record in shadow, and "auto" where the rules let it run, which never counts as a
 * person agreeing. */
import { connect } from "./durable.ts";
import { checkArgs, ungrounded } from "./guardrails.ts";
import { policy } from "./policy.ts";

export const MODES = ["shadow", "assist", "auto"];
const PEOPLE = ["person", "shadow"];   // decisions that count towards the agent's record
export const SHADOW = "Proposed for a person to decide: {what}. Nothing has been changed; the proposal is kept with this run, and a person records what they did.";
export const REFUSED = "That was refused before anything ran: {why}. Nothing has been changed.";

type Call = { name: string; args: Record<string, unknown>; status: string; result?: unknown; error?: string };
type Result = { output: string; tool_calls: Call[]; awaiting_approval: boolean; thread_id?: string; ai_generated?: boolean; proposed?: boolean;
  guard?: { input: string[]; output: string[]; arguments?: string[] }; rollout?: { mode: string; auto?: boolean; why?: string[] } };

const now = (): string => new Date().toISOString().slice(0, 19) + "Z";
const short = (name: string): string => String(name ?? "").split("__").pop() ?? "";

/** The rollout mode now: AGENT_ROLLOUT, else policy.rollout. Anything else is treated as assist (fail safe). */
export function mode(): string {
  const m = (process.env.AGENT_ROLLOUT || policy.rollout || "assist").trim().toLowerCase();
  return MODES.includes(m) ? m : "assist";
}

function what(calls: Call[]): string {
  return calls.map((c) => {
    const args = Object.entries(c.args ?? {}).filter(([k]) => k !== "reason")
      .map(([k, v]) => (typeof v === "number" && !Number.isInteger(v) ? `${k} ${v.toFixed(2)}` : `${k} ${v}`)).join(", ");
    return args ? `${short(c.name)} (${args})` : short(c.name);
  }).join("; ") || "an action";
}

/** A run that stopped at the approval gate, before it is kept: a call with arguments that fail their schema is refused
 *  here (nobody is asked); in shadow, every waiting call becomes a proposal and the run ends. In assist and auto the
 *  run still waits; afterWait() in src/agent.ts decides whether auto may answer it. */
export function atGate<T extends Result>(r: T): T {
  const pending = r.tool_calls.filter((c) => c.status === "pending");
  if (!pending.length) return r;
  const bad = new Map(pending.map((c) => [c, checkArgs(c.name, c.args ?? {})]));
  if ([...bad.values()].some((b) => b.length)) {
    const why: string[] = [];
    for (const c of pending) {
      const b = bad.get(c)!;
      if (b.length) {
        c.status = "invalid";
        c.error = b.join("; ");
        why.push(`${short(c.name)}: ${c.error}`);
      } else {
        c.status = "denied";   // never asked: the run stops with nothing done
      }
    }
    r.awaiting_approval = false;
    r.output = REFUSED.replace("{why}", why.join("; "));
    r.ai_generated = false;
    r.guard = { ...(r.guard ?? { input: [], output: [] }), arguments: why };
    r.rollout = { mode: mode(), auto: false };
    return r;
  }
  const m = mode();
  r.rollout = { mode: m };
  if (m === "shadow") {
    propose(r.thread_id ?? "", pending, "shadow");   // a person's record of what they did settles it later
    for (const c of pending) c.status = "proposed";
    r.awaiting_approval = false;
    r.proposed = true;
    r.output = SHADOW.replace("{what}", what(pending));
    r.ai_generated = false;
  }
  return r;
}

export function propose(thread: string, calls: Array<{ name: string; args?: Record<string, unknown> }>, m: string): void {
  const db = connect();
  try {
    const ins = db.prepare("INSERT INTO decisions (thread, tool, args, mode, proposed) VALUES (?, ?, ?, ?, ?)");
    for (const c of calls) ins.run(thread, short(c.name), JSON.stringify(c.args ?? {}), m, now());
  } finally {
    db.close();
  }
}

/** What a person (or the rules, how "auto") decided about a thread's open proposals. Returns how many it settled. */
export function decide(thread: string, approve: boolean, by: string, how: string): number {
  const db = connect();
  try {
    const r = db.prepare("UPDATE decisions SET decided = ?, approve = ?, by = ?, how = ? WHERE thread = ? AND decided IS NULL")
      .run(now(), approve ? 1 : 0, by, how, thread);
    return Number(r.changes ?? 0);
  } finally {
    db.close();
  }
}

export function openProposals(thread: string): Array<{ tool: string; args: Record<string, unknown> }> {
  const db = connect();
  try {
    return (db.prepare("SELECT tool, args FROM decisions WHERE thread = ? AND decided IS NULL").all(thread) as Array<{ tool: string; args: string }>)
      .map((r) => ({ tool: r.tool, args: JSON.parse(r.args || "{}") }));
  } finally {
    db.close();
  }
}

/** The agent's record on one tool: how many of its last proposals people decided, and how many they agreed with. */
export function record(tool: string): { tool: string; cases: number; matched: number; rate: number | null } {
  const db = connect();
  let rows: Array<{ approve: number }>;
  try {
    rows = db.prepare("SELECT approve FROM decisions WHERE tool = ? AND decided IS NOT NULL AND how IN (?, ?) ORDER BY id DESC LIMIT ?")
      .all(short(tool), PEOPLE[0], PEOPLE[1], policy.autoWindow) as Array<{ approve: number }>;
  } finally {
    db.close();
  }
  const n = rows.length;
  const k = rows.filter((r) => Number(r.approve) === 1).length;
  return { tool: short(tool), cases: n, matched: k, rate: n ? Math.round((k / n) * 10000) / 10000 : null };
}

const facts = (args: Record<string, unknown>): string =>
  Object.entries(args).filter(([k]) => k !== "reason").map(([, v]) => (typeof v === "number" ? v.toFixed(2) : String(v))).join(" ");

/** Why this call may not run on its own; empty when every rule holds. */
export function reasons(call: Call, r: Result, message: string, role: string): string[] {
  const name = short(call.name);
  const args = call.args ?? {};
  const why: string[] = [];
  const limit = policy.autoLimits[name];
  if (limit === undefined) why.push(`${name} never runs on its own (policy.autoLimits)`);
  else if (limit !== true) {
    const amount = args.amount;
    if (typeof amount !== "number" || amount > limit) why.push(`the amount ${amount} is over the limit for acting alone (${limit.toFixed(2)})`);
  }
  if (!policy.autoRoles.includes(role)) why.push(`the role '${role}' does not act on its own (policy.autoRoles)`);
  const found = [...(r.guard?.input ?? []), ...(r.guard?.output ?? [])];
  if (found.length) why.push(`a filter found something in the message: ${found.join(", ")}`);
  const sources = [message, policy.system, ...r.tool_calls.filter((c) => c.result !== undefined).map((c) => c.result)];
  const bad = ungrounded(facts(args), sources);
  if (bad.length) why.push(`not grounded in what the person wrote or a tool returned: ${bad.join(", ")}`);
  const rec = record(name);
  if (rec.cases < policy.autoMinCases) why.push(`people have decided ${rec.cases} of its proposals on ${name}; acting alone needs ${policy.autoMinCases}`);
  else if ((rec.rate ?? 0) < policy.autoMatchFloor) {
    why.push(`people agreed with ${Math.round((rec.rate ?? 0) * 100)}% of its proposals on ${name}; acting alone needs ${Math.round(policy.autoMatchFloor * 100)}%`);
  }
  return why;
}
