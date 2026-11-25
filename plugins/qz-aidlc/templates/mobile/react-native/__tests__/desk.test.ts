/* The client against the desk's contract. Each test's name starts with its case id in tests/qz/RD-14.json. */
import { DeskClient, DeskError, chain, describe as label } from "../src/desk";
import { fakeDesk } from "./fakeDesk";

const URL = "http://desk.test";

test("TC-RD14-04 A second answer to the same refund changes nothing", async () => {
  const desk = fakeDesk();
  await new DeskClient(URL, { demoUser: "sam" }, desk.fetchFn).ask("Refund ORD-1002, it arrived damaged");
  const ana = new DeskClient(URL, { demoUser: "ana" }, desk.fetchFn);
  const [w] = await ana.waiting();
  expect(label(w)).toBe("Refund 42.50 on ORD-1002 · asked by sam");
  expect((await ana.answer(w.thread, true)).outcome).toBe("acted");
  // 1. Answer the same run again
  await expect(ana.answer(w.thread, true)).rejects.toEqual(new DeskError("the run is acted, not waiting", 409));
  expect(desk.runs.filter((r) => r.status === "acted")).toHaveLength(1);
  expect(await ana.waiting()).toEqual([]);
});

test("TC-RD14-08 The identity provider's token wins over a demo user", async () => {
  const desk = fakeDesk();
  // 1. Ask with a token available
  const signedIn = new DeskClient(URL, { demoUser: "sam", token: async () => "id-token-for-sam" }, desk.fetchFn);
  expect((await signedIn.ask("Where is my order ORD-1001?")).outcome).toBe("answered");
  expect(desk.calls[0].headers).toMatchObject({ Authorization: "Bearer id-token-for-sam" });
  expect(desk.calls[0].headers["X-Demo-User"]).toBeUndefined();
  // 2. Ask in a release build with no token
  const release = new DeskClient(URL, { token: async () => null }, desk.fetchFn);
  const r = await release.ask("Where is my order ORD-1001?");
  expect(desk.calls[1].headers["Authorization"]).toBeUndefined();
  expect(desk.calls[1].headers["X-Demo-User"]).toBeUndefined();
  expect(r).toEqual({ outcome: "error", error: "name a demo user in X-Demo-User: sam, ana, vic" });
});

test("TC-RD14-09 A refund above the clerk's limit is refused and never waits", async () => {
  const desk = fakeDesk();
  // 1. Ask for a refund above the limit as sam
  const r = await new DeskClient(URL, { demoUser: "sam" }, desk.fetchFn).ask("Refund ORD-1003 please, I was charged twice");
  expect(r.outcome).toBe("refused");
  expect(r.output).toContain("above the refunds clerk's limit of 300.00");
  // 2. Look at what waits as ana
  expect(await new DeskClient(URL, { demoUser: "ana" }, desk.fetchFn).waiting()).toEqual([]);
});

test("the agents are shown once each, in order", () => {
  expect(chain([{ agent: "planner" }, { agent: "orders" }, { agent: "orders" }])).toBe("planner → orders");
  expect(chain(undefined)).toBe("");
});
