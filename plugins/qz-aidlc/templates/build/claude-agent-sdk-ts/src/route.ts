/** Model routing, a cost lever chosen by evidence. A request goes to the small model only for a kind of request that
 *  `qz eval route` showed the small model passes on the gold set (evals/route.json, "small_for"), and only when a small
 *  model is set. A request that could move money (HARD in src/policy.ts) always goes to the main model. With no route
 *  file, every request does, so nothing moves to a cheaper model on a guess.
 *
 *  The kind of a request is a rule, not a model call: money, knowledge (how things are done here), lookup (an order
 *  number) or other. AGENT_ROUTE_FORCE=small or main sends every request to one model: that is how `qz eval route` runs
 *  the gold set on each. */
import { readFileSync, statSync } from "node:fs";
import { HARD } from "./policy.ts";

const ORDER = /\bORD-\d+\b/i;
const KNOWLEDGE = /\b(polic(?:y|ies)|handbook|procedures?|warranty|return window|refund window|limits?|how long|how many days|eligible|allowed to)\b/i;
let cache: { key: string; data: { small_for?: string[] } } | null = null;

export function kind(message: string): string {
  const text = message ?? "";
  if (HARD.test(text)) return "money";
  if (KNOWLEDGE.test(text) && !ORDER.test(text)) return "knowledge";
  return ORDER.test(text) ? "lookup" : "other";
}

/** evals/route.json (AGENT_ROUTE_FILE), read again only when it changes; {} when there is none. */
export function routeFile(): { small_for?: string[] } {
  const p = process.env.AGENT_ROUTE_FILE || "evals/route.json";
  let key: string;
  try {
    key = `${p}:${statSync(p).mtimeMs}`;
  } catch {
    return {};
  }
  if (cache?.key !== key) {
    let data: { small_for?: string[] } = {};
    try {
      const x = JSON.parse(readFileSync(p, "utf8"));
      data = x && typeof x === "object" && !Array.isArray(x) ? x : {};
    } catch {
      data = {};
    }
    cache = { key, data };
  }
  return cache.data;
}

export function smallOk(k: string): boolean {
  const forced = (process.env.AGENT_ROUTE_FORCE ?? "").trim().toLowerCase();
  if (forced === "small" || forced === "main") return forced === "small";
  return k !== "money" && (routeFile().small_for ?? []).includes(k);
}

export function choose(message: string, main: string, small: string): string {
  return small && small !== main && smallOk(kind(message)) ? small : main;
}

export function info(message: string): { kind: string; model: "small" | "main" } {
  const k = kind(message);
  return { kind: k, model: smallOk(k) ? "small" : "main" };
}
