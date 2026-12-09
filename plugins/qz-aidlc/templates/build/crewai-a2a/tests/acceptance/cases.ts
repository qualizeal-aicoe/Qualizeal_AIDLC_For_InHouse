// The approved cases, read from the file the tester and the reviewer worked on (tests/qz/RD-12.json). A test's title
// and its step names come from there, never retyped, so the case a person approved and the script that runs cannot
// drift apart. Evidence is attached per step: a full-page screenshot after a page step, the requests and replies after
// an API step (who asked is kept; no token is ever sent by these tests).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, type APIRequestContext, type Page, type TestInfo } from "@playwright/test";

type Step = { action: string; data: string; expected: string };
export type Case = { id: string; title: string; type: string; priority: string; steps: Step[] };

const file = JSON.parse(readFileSync(join(__dirname, "..", "qz", "RD-12.json"), "utf-8"));
const all: Record<string, Case> = Object.fromEntries(file.cases.map((c: Case) => [c.id, c]));

export function tc(id: string): Case {
  const c = all[id];
  if (!c) throw new Error(`${id} is not in tests/qz/RD-12.json`);
  return c;
}

export const title = (c: Case) => `${c.id} ${c.title}`;
export const stepName = (c: Case, n: number) => `${n}. ${c.steps[n - 1].action}`;
export const data = (c: Case, n: number) => c.steps[n - 1].data;

export async function shot(page: Page, info: TestInfo, n: number) {
  await info.attach(`step-${n}`, { body: await page.screenshot({ fullPage: true }), contentType: "image/png" });
}

export type Call = { request: { method: string; path: string; as?: string; headers?: Record<string, string>; body?: unknown };
                     reply: { status: number; headers?: Record<string, string>; body?: unknown }; note?: string };

export async function api(request: APIRequestContext, method: "GET" | "POST" | "OPTIONS", path: string,
                          opts: { as?: string; body?: unknown; headers?: Record<string, string>; note?: string } = {}): Promise<Call> {
  const headers: Record<string, string> = { ...(opts.headers || {}) };
  if (opts.as) headers["X-Demo-User"] = opts.as;
  const res = await request.fetch(path, { method, headers, data: opts.body });
  const text = await res.text();
  let body: unknown = text;
  try { body = text ? JSON.parse(text) : null; } catch { /* not JSON: keep the text */ }
  const keep = ["access-control-allow-origin", "access-control-allow-private-network", "vary", "retry-after"];
  const replyHeaders = Object.fromEntries(Object.entries(res.headers()).filter(([k]) => keep.includes(k)));
  return { request: { method, path, as: opts.as, headers: opts.headers, body: opts.body }, reply: { status: res.status(), headers: replyHeaders, body }, note: opts.note };
}

export async function evidence(info: TestInfo, n: number, calls: Call[]) {
  await info.attach(`step-${n}`, { body: JSON.stringify(calls, null, 1), contentType: "application/json" });
}

export { test };
