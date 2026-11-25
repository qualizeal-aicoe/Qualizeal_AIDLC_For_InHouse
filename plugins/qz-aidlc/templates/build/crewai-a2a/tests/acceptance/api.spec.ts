// RD-12 over HTTP: the desk's interface (agent/server.py) as the console and other callers use it. One test per case;
// one step per case step, named from the case file; the requests and replies of every step attached as evidence.
import { expect, type APIRequestContext } from "@playwright/test";
import { api, data, evidence, stepName, tc, test, title, type Call } from "./cases";

async function waitingRefund(request: APIRequestContext, message: string): Promise<{ thread: string; call: Call }> {
  const call = await api(request, "POST", "/ask", { as: "sam", body: { message }, note: "a refund to answer" });
  expect(call.reply.status).toBe(202);
  return { thread: (call.reply.body as { thread_id: string }).thread_id, call };
}

{
  const c = tc("TC-RD12-07");
  test(title(c), async ({ request }, info) => {
    const expected: Array<[number, string]> = [[200, "declined"], [202, "awaiting_approval"], [202, "awaiting_approval"], [202, "awaiting_approval"], [200, "answered"]];
    for (let n = 1; n <= 5; n++) {
      await test.step(stepName(c, n), async () => {
        const call = await api(request, "POST", "/ask", { as: "sam", body: { message: data(c, n) } });
        await evidence(info, n, [call]);
        const body = call.reply.body as { outcome: string; output: string };
        expect([call.reply.status, body.outcome]).toEqual(expected[n - 1]);
        if (n === 1) expect(body.output).toContain("refused before anything ran");
        if (n === 5) expect(body.output).toContain("limit of 300.00");
      });
    }
  });
}

{
  const c = tc("TC-RD12-08");
  test(title(c), async ({ request }, info) => {
    const { thread } = await waitingRefund(request, "Refund 11.00 on ORD-1001, the box was dented");
    await test.step(stepName(c, 1), async () => {
      const call = await api(request, "GET", "/runs");
      await evidence(info, 1, [call]);
      expect(call.reply.status).toBe(401);
    });
    await test.step(stepName(c, 2), async () => {
      const calls = [await api(request, "GET", "/runs", { as: "vic" }), await api(request, "GET", "/runs", { as: "sam" })];
      await evidence(info, 2, calls);
      expect(calls.map((x) => x.reply.status)).toEqual([403, 403]);
    });
    await test.step(stepName(c, 3), async () => {
      const call = await api(request, "GET", "/runs", { as: "ana" });
      await evidence(info, 3, [call]);
      expect(call.reply.status).toBe(200);
      const mine = (call.reply.body as { waiting: Array<{ thread: string; asked_by: string; waiting_for: Array<{ name: string; args: { order_id: string; amount: number } }> }> })
        .waiting.find((w) => w.thread === thread);
      expect(mine?.asked_by).toBe("sam");
      expect(mine?.waiting_for[0]).toMatchObject({ name: "issue_refund", args: { order_id: "ORD-1001", amount: 11 } });
    });
    await test.step(stepName(c, 4), async () => {
      const calls = [await api(request, "POST", `/runs/${thread}/approve`, { as: "vic" }), await api(request, "GET", `/runs/${thread}`, { as: "ana" })];
      await evidence(info, 4, calls);
      expect(calls[0].reply.status).toBe(403);
      expect((calls[1].reply.body as { status: string }).status).toBe("awaiting_approval");
    });
  });
}

{
  const c = tc("TC-RD12-09");
  test(title(c), async ({ request }, info) => {
    const { thread } = await waitingRefund(request, "Refund 10.00 on ORD-1001, a part was missing");
    await test.step(stepName(c, 1), async () => {
      const call = await api(request, "POST", `/runs/${thread}/approve`, { as: "ana" });
      await evidence(info, 1, [call]);
      const body = call.reply.body as { outcome: string; output: string };
      expect([call.reply.status, body.outcome]).toEqual([200, "acted"]);
      expect(body.output).toMatch(/^Refund RF-\d+ of 10\.00 has been issued for order ORD-1001\.$/);
    });
    await test.step(stepName(c, 2), async () => {
      const call = await api(request, "POST", `/runs/${thread}/approve`, { as: "ana" });
      await evidence(info, 2, [call]);
      expect(call.reply.status).toBe(409);
      expect((call.reply.body as { answered_by: string }).answered_by).toBe("ana");
    });
    await test.step(stepName(c, 3), async () => {
      const call = await api(request, "GET", `/runs/${thread}`, { as: "ana" });
      await evidence(info, 3, [call]);
      expect((call.reply.body as { status: string }).status).toBe("done");
    });
  });
}

{
  const c = tc("TC-RD12-10");
  test(title(c), async ({ request }, info) => {
    const elsewhere = { Origin: "https://other.example" };
    await test.step(stepName(c, 1), async () => {
      const call = await api(request, "OPTIONS", "/ask", { headers: { ...elsewhere, "Access-Control-Request-Method": "POST" } });
      await evidence(info, 1, [call]);
      expect(call.reply.status).toBe(403);
      expect(call.reply.headers?.["access-control-allow-origin"]).toBeUndefined();
    });
    await test.step(stepName(c, 2), async () => {
      const call = await api(request, "GET", "/health", { headers: elsewhere });
      await evidence(info, 2, [call]);
      expect(call.reply.status).toBe(200);
      expect(call.reply.headers?.["access-control-allow-origin"]).toBeUndefined();
    });
  });
}
