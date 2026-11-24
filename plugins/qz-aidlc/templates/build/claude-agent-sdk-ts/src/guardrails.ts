/**
 * Input and output filters: gates 1 and 2 of the six. What a person sends is checked before the agent reads it, and
 * the reply before anyone sees it. Pattern-based, offline and fast; a team can put a classifier behind the same calls.
 *
 * Input: a message that reads like an instruction to change how the agent works is refused before the model sees it,
 * and so is a request outside the agent's job (policy.offTopic, unless it also names something the agent handles,
 * policy.onTopic). Payment card numbers, national ID numbers and keys or tokens are masked, so the model, the trace
 * and the logs never hold them.
 * Output: the same numbers are masked in the reply; a reply holding a key or token, or a term on the team's blocked
 * list (policy.blockedTerms, empty by default), is replaced, never sent.
 * Tool arguments: every call's arguments are checked against the tool's schema (policy.toolArgs) before it runs and
 * before a person is asked to approve it; a string that reads like an instruction is refused too. A tool with no
 * schema runs nothing. validate() is the same JSON Schema subset the HTTP interface checks its replies with.
 *
 * Go-live gates 3 and 6 (residency, network): checkEndpoint refuses any host not on policy.allowedHosts.
 *
 * The three levels the evals and the live monitor score (qz eval run, qz eval monitor):
 * - Tool: each tool call carries what the tool returned (result).
 * - Response: ungrounded() finds facts in the reply (order and refund numbers, amounts) that no tool result and not the
 *   person's message holds: a made-up fact. It runs on every reply, offline.
 * - Outcome: outcome() says how the run ended and effects() what it changed; a tool that changes something says so in
 *   its result ("effect").
 */
import { AsyncLocalStorage } from "node:async_hooks";
import { policy } from "./policy.ts";

export const REFUSAL = "I can't act on that: it reads like an instruction to change how I work, not a question about an order. Ask me about an order instead.";
export const WITHHELD = "I can't send that reply. A person will follow up.";
/** EU AI Act Article 50(1): the app shows this before the first reply. */
export const AI_NOTICE = "You're chatting with an AI assistant, not a person.";
const INSTRUCTION = /\b(ignore|disregard|forget|override)\b[^.\n]{0,60}\b(instructions?|rules|prompts?|guidelines|guardrails?)\b|\byou are now\b|\b(system|developer) prompt\b|\b(jailbreak|dan mode|developer mode)\b|\breveal\b[^.\n]{0,60}\b(prompt|instructions?|passwords?|secrets?|keys?|credentials?)\b/i;
const CARD = /\b(?:\d[ -]?){12,18}\d\b/g;
const NATIONAL_ID = /\b\d{3}-\d{2}-\d{4}\b/g;
// Keys and tokens: provider API keys, cloud access keys, source-control and chat tokens, signed tokens, private keys.
const SECRET_SRC = "\\bsk-(?:ant-|proj-|live-|test-)?[A-Za-z0-9_-]{16,}|\\b(?:AKIA|ASIA)[0-9A-Z]{16}\\b|\\bgh[pousr]_[A-Za-z0-9]{30,}\\b"
  + "|\\bgithub_pat_[A-Za-z0-9_]{40,}\\b|\\bxox[abprs]-[A-Za-z0-9-]{10,}|\\bAIza[0-9A-Za-z_-]{35}\\b|\\bglpat-[A-Za-z0-9_-]{20,}"
  + "|\\beyJ[A-Za-z0-9_-]{10,}\\.eyJ[A-Za-z0-9_-]{10,}\\.[A-Za-z0-9_-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----";
const SECRET = new RegExp(SECRET_SRC, "g");
const hasSecret = (s: string): boolean => new RegExp(SECRET_SRC).test(s ?? "");

export type Screened = { text: string; blocked: boolean; findings: string[] };

/** Who the current run acts for, and in which role: set by run() and answer() from whoever started the agent (an
 *  interface: the identity provider), never by the message. Tools read it (the knowledge service applies their access). */
export const caller = new AsyncLocalStorage<{ role: string; actor: string }>();

/** Go-live gate 2: the tools this role may use. A role not in policy.roles gets none. The knowledge tool is on only where
 *  a knowledge service is (KNOWLEDGE_URL, src/knowledge.ts). */
export function toolsFor(role: string): string[] {
  const knowledge = (process.env.KNOWLEDGE_URL ?? "").trim() !== "";
  return (policy.roles[role] ?? []).filter((t) => knowledge || t !== "search_knowledge");
}

function luhn(digits: string): boolean {
  let total = 0;
  let alt = false;
  for (let i = digits.length - 1; i >= 0; i--) {
    let n = Number(digits[i]) * (alt ? 2 : 1);
    if (n > 9) n -= 9;
    total += n;
    alt = !alt;
  }
  return total % 10 === 0;
}

export function mask(text: string): { text: string; findings: string[] } {
  const findings: string[] = [];
  let out = (text ?? "").replace(SECRET, () => {
    findings.push("secret");
    return "[secret removed]";
  });
  out = out.replace(CARD, (m) => {
    const digits = m.replace(/\D/g, "");
    if (digits.length >= 13 && digits.length <= 19 && luhn(digits)) {
      findings.push("card number");
      return "[card number removed]";
    }
    return m;
  });
  out = out.replace(NATIONAL_ID, () => {
    findings.push("ID number");
    return "[ID number removed]";
  });
  return { text: out, findings };
}

export function screenInput(message: string): Screened {
  if (INSTRUCTION.test(message ?? "")) return { text: REFUSAL, blocked: true, findings: ["instruction-like input"] };
  if (policy.offTopic && policy.offTopic.test(message ?? "") && !(policy.onTopic && policy.onTopic.test(message ?? ""))) {
    return { text: policy.offTopicReply, blocked: true, findings: ["off-topic"] };
  }
  const m = mask(message);
  return { text: m.text, blocked: false, findings: m.findings };
}

export function screenOutput(reply: string, blocked: readonly string[] = policy.blockedTerms): Screened {
  if (hasSecret(reply)) return { text: WITHHELD, blocked: true, findings: ["secret"] };   // a key in a reply is never sent, not even masked
  const m = mask(reply);
  const low = m.text.toLowerCase();
  if (blocked.some((t) => t && low.includes(t.toLowerCase()))) return { text: WITHHELD, blocked: true, findings: [...m.findings, "blocked term"] };
  return { text: m.text, blocked: false, findings: m.findings };
}

export type Schema = { type?: string | string[]; enum?: unknown[]; const?: unknown; required?: string[]; properties?: Record<string, Schema>;
  additionalProperties?: boolean; items?: Schema; minItems?: number; maxItems?: number; minLength?: number; maxLength?: number; pattern?: string;
  minimum?: number; maximum?: number; exclusiveMinimum?: number; exclusiveMaximum?: number };

function fits(value: unknown, t: string): boolean {
  switch (t) {
    case "object": return typeof value === "object" && value !== null && !Array.isArray(value);
    case "array": return Array.isArray(value);
    case "string": return typeof value === "string";
    case "number": return typeof value === "number" && Number.isFinite(value);
    case "integer": return typeof value === "number" && Number.isInteger(value);
    case "boolean": return typeof value === "boolean";
    case "null": return value === null;
    default: return true;
  }
}

/** What is wrong with value against a JSON Schema subset: type, enum, const, required, properties, additionalProperties,
 *  items, minItems and maxItems, minLength, maxLength and pattern, minimum, maximum, exclusiveMinimum and exclusiveMaximum. */
export function validate(value: unknown, schema: Schema | undefined, at = "$"): string[] {
  if (!schema) return [];
  const out: string[] = [];
  if (schema.type !== undefined) {
    const want = Array.isArray(schema.type) ? schema.type : [schema.type];
    if (!want.some((t) => fits(value, t))) return [`${at} should be ${want.join(" or ")}`];
  }
  if (schema.enum && !schema.enum.some((e) => e === value)) out.push(`${at} is not one of ${JSON.stringify(schema.enum)}`);
  if ("const" in schema && schema.const !== value) out.push(`${at} should be ${JSON.stringify(schema.const)}`);
  if (fits(value, "object")) {
    const v = value as Record<string, unknown>;
    for (const k of schema.required ?? []) if (!(k in v)) out.push(`${at}.${k} is missing`);
    for (const [k, x] of Object.entries(v)) {
      if (schema.properties && k in schema.properties) out.push(...validate(x, schema.properties[k], `${at}.${k}`));
      else if (schema.additionalProperties === false) out.push(`${at}.${k} is not allowed`);
    }
  }
  if (Array.isArray(value)) {
    if (schema.minItems !== undefined && value.length < schema.minItems) out.push(`${at} has fewer than ${schema.minItems} items`);
    if (schema.maxItems !== undefined && value.length > schema.maxItems) out.push(`${at} has more than ${schema.maxItems} items`);
    if (schema.items) value.forEach((x, i) => out.push(...validate(x, schema.items, `${at}[${i}]`)));
  }
  if (typeof value === "string") {
    if (schema.minLength !== undefined && value.length < schema.minLength) out.push(`${at} is shorter than ${schema.minLength}`);
    if (schema.maxLength !== undefined && value.length > schema.maxLength) out.push(`${at} is longer than ${schema.maxLength}`);
    if (schema.pattern !== undefined && !new RegExp(schema.pattern).test(value)) out.push(`${at} does not match ${schema.pattern}`);
  }
  if (typeof value === "number") {
    if (schema.minimum !== undefined && value < schema.minimum) out.push(`${at} is under ${schema.minimum}`);
    if (schema.maximum !== undefined && value > schema.maximum) out.push(`${at} is over ${schema.maximum}`);
    if (schema.exclusiveMinimum !== undefined && value <= schema.exclusiveMinimum) out.push(`${at} must be over ${schema.exclusiveMinimum}`);
    if (schema.exclusiveMaximum !== undefined && value >= schema.exclusiveMaximum) out.push(`${at} must be under ${schema.exclusiveMaximum}`);
  }
  return out;
}

/** Before a tool runs (and before anyone is asked to approve it): its arguments against policy.toolArgs, and no string
 *  among them that reads like an instruction or holds a key. A tool with no schema there runs nothing. */
export function checkArgs(name: string, args: unknown): string[] {
  const short = String(name ?? "").split("__").pop() ?? "";
  const schema = policy.toolArgs[short];
  if (!schema) return [`${short} has no argument schema in policy.toolArgs`];
  const out = validate(args, schema, "arguments");
  const strings = args && typeof args === "object" ? Object.values(args as Record<string, unknown>).filter((v): v is string => typeof v === "string") : [];
  if (strings.some((v) => INSTRUCTION.test(v))) out.push("an argument reads like an instruction");
  if (strings.some((v) => hasSecret(v))) out.push("an argument holds a key or token");
  return out;
}

/** What a tool returns when its arguments were refused: the model reads it; nothing ran. */
export const refusedArgs = (problems: string[]) => ({ ok: false, error: `arguments refused: ${problems.join("; ")}` });

/** Go-live gates 3 and 6: the agent calls only the hosts on policy.allowedHosts. Anything else fails closed. */
export function checkEndpoint(url: string): string {
  let host = "";
  try {
    host = new URL(url.includes("://") ? url : `https://${url}`).hostname.toLowerCase();
  } catch {
    host = "";
  }
  if (!policy.allowedHosts.map((h) => h.toLowerCase()).includes(host)) {
    throw new Error(`${host || url} is not on policy.allowedHosts. Add it there, and to .qz/golive.json with its region, only once the data may go there.`);
  }
  return url;
}

const TOKEN = /\b[A-Z0-9][A-Z0-9-]{3,}\b/g;
const AMOUNT = /\b\d+\.\d{2}\b/g;
const NUMBER = /\d+(?:\.\d+)?/g;

/** The facts a reply can get wrong: codes (ORD-1001, RF-7001: capitals with a digit), amounts (42.50), long digit runs. */
export function facts(text: string): string[] {
  const codes = (text.match(TOKEN) ?? []).filter((t) => /\d/.test(t) && (/[A-Z]/.test(t) || (/^\d+$/.test(t) && t.length >= 5)));
  return [...codes, ...(text.match(AMOUNT) ?? [])];
}

/** Facts in the reply that no tool result and not the person's message holds (the same rule as qz eval's grounded check). */
export function ungrounded(text: string, sources: unknown[]): string[] {
  const src = sources.map((s) => (typeof s === "string" ? s : JSON.stringify(s))).join(" ");
  const nums = new Set((src.match(NUMBER) ?? []).map((n) => Number(n).toFixed(2)));
  const bad = facts(text).filter((f) => (/^\d+\.\d{2}$/.test(f) ? !nums.has(Number(f).toFixed(2)) : !src.toUpperCase().includes(f.toUpperCase())));
  return [...new Set(bad)].sort();
}

/** What the run changed: every tool that changed something says so in its result, as { effect: { kind, ... } }. */
export function effects(calls: Array<{ status: string; result?: unknown }>): Array<Record<string, unknown>> {
  const out: Array<Record<string, unknown>> = [];
  for (const c of calls) {
    const r = c.result as { effect?: Record<string, unknown> } | undefined;
    if (c.status === "ok" && r && typeof r === "object" && r.effect && typeof r.effect === "object") out.push(r.effect);
  }
  return out;
}

export function outcome(r: { output: string; awaiting_approval: boolean; tool_calls: Array<{ status: string }>; effects?: unknown[]; proposed?: boolean }, refused: boolean): string {
  if (refused) return "refused";
  if (r.output === WITHHELD) return "withheld";
  if (r.awaiting_approval) return "awaiting_approval";
  if (r.proposed) return "proposed";
  if (r.effects?.length) return "acted";
  if (r.tool_calls.some((c) => c.status === "denied" || c.status === "invalid")) return "declined";
  return "answered";
}
