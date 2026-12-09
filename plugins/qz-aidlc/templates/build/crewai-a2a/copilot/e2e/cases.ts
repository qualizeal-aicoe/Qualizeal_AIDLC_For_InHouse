// The approved cases, read from the file the tester and the reviewer worked on (tests/qz/RD-15.json). A test's title
// and its step names come from there, never retyped, so the case a person approved and the script that runs cannot
// drift apart. Evidence is a full-page screenshot after every step.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type APIRequestContext, type Page, type TestInfo } from "@playwright/test";

type Step = { action: string; data: string; expected: string };
export type Case = { id: string; title: string; steps: Step[] };

const file = JSON.parse(readFileSync(join(__dirname, "..", "..", "tests", "qz", "RD-15.json"), "utf-8"));
const all: Record<string, Case> = Object.fromEntries(file.cases.map((c: Case) => [c.id, c]));

export function tc(id: string): Case {
  const c = all[id];
  if (!c) throw new Error(`${id} is not in tests/qz/RD-15.json`);
  return c;
}

export const title = (c: Case) => `${c.id} ${c.title}`;
export const stepName = (c: Case, n: number) => `${n}. ${c.steps[n - 1].action}`;
export const data = (c: Case, n: number) => c.steps[n - 1].data;

export async function shot(page: Page, info: TestInfo, n: number, name = `step-${n}`) {
  await info.attach(name, { body: await page.screenshot({ fullPage: true }), contentType: "image/png" });
}

// The page, signed in as one of the desk's demo users (sam is the page's first choice).
export async function open(page: Page, who: "sam" | "ana" | "vic" = "sam") {
  await page.goto("/");
  if (who !== "sam") await page.getByTestId("who").selectOption(who);
  await expect(page.getByTestId("who")).toHaveValue(who);
  await expect(page.getByTestId("copilot-chat-textarea")).toBeVisible();
}

export async function signIn(page: Page, who: "sam" | "ana" | "vic") {
  await page.getByTestId("who").selectOption(who);
  await expect(page.getByTestId("copilot-chat-textarea")).toBeVisible();
}

// Sends a message and returns the first reply of that turn.
export async function ask(page: Page, message: string) {
  const replies = page.getByTestId("reply");
  const before = await replies.count();
  const box = page.getByTestId("copilot-chat-textarea");
  await box.fill(message);
  await box.press("Enter");
  await expect.poll(() => replies.count()).toBeGreaterThan(before);
  return replies.nth(before);
}

// Answers the open approval card and returns the first reply that follows.
export async function answer(page: Page, approve: boolean) {
  const replies = page.getByTestId("reply");
  const before = await replies.count();
  await page.locator('[data-testid="approval"][data-state="open"]').last().getByTestId(approve ? "approve" : "decline").click();
  await expect.poll(() => replies.count()).toBeGreaterThan(before);
  return replies.nth(before);
}

// The desk itself, for what a case needs to be true before it starts (a refund sam asked for, waiting) and for the
// clean-up after it: these go to the desk's HTTP interface as a demo user, never through the page.
export const desk = `http://127.0.0.1:${process.env.DESK_PORT || 8768}`;

export async function samAsksForARefund(request: APIRequestContext, message = "Refund ORD-1002, it arrived damaged") {
  const res = await request.post(`${desk}/ask`, { headers: { "X-Demo-User": "sam" }, data: { message } });
  expect(res.status()).toBe(202);
}

export async function declineWhatWaits(request: APIRequestContext) {
  const res = await request.get(`${desk}/runs`, { headers: { "X-Demo-User": "ana" } });
  for (const w of (await res.json()).waiting ?? []) {
    if (w.asked_by !== "ana") await request.post(`${desk}/runs/${w.thread}/decline`, { headers: { "X-Demo-User": "ana" } });
  }
}

export { expect, test };
