// Story RD-15: the Refund Desk in a CopilotKit page. One test per approved case in tests/qz/RD-15.json, in file order
// (the cases share one desk, and what it refunded stays refunded: TC-RD15-05 refunds part of ORD-1001, since
// TC-RD15-03 refunds ORD-1002 in full); a refund a case leaves waiting is declined after it, so the next case starts clean.
// TC-RD15-06 leaves ana's own refund waiting, which only another approver could answer, so it runs last.
import { answer, ask, data, declineWhatWaits, expect, open, samAsksForARefund, shot, signIn, stepName, tc, test, title } from "./cases";

const openCards = '[data-testid="approval"][data-state="open"]';

test.afterEach(async ({ request }) => {
  await declineWhatWaits(request);
});

{
  const c = tc("TC-RD15-01");
  test(title(c), async ({ page }, info) => {
    await test.step(stepName(c, 1), async () => {
      await open(page, "sam");
      await expect(page.getByRole("heading", { name: "Refund Desk" })).toBeVisible();
      await expect(page.getByTestId("notice")).toHaveText("You're chatting with an AI assistant, not a person.");
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      const reply = await ask(page, data(c, 2));
      await expect(reply).toHaveText("Order ORD-1001 is shipped with DHL.");
      await expect(page.getByTestId("steps")).toHaveText("planner → orders");
      await expect(page.getByTestId("outcome")).toHaveText("answered");
      await shot(page, info, 2);
    });
  });
}

{
  const c = tc("TC-RD15-02");
  test(title(c), async ({ page }, info) => {
    await open(page, "sam");
    await test.step(stepName(c, 1), async () => {
      const reply = await ask(page, data(c, 1));
      await expect(reply).toContainText("nothing has been changed");
      await expect(page.getByTestId("waiting-summary")).toHaveText("Refund 42.50 on ORD-1002");
      await expect(page.getByTestId("waiting-by")).toHaveText("asked by sam");
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      await expect(page.getByTestId("approval")).toHaveCount(0);
      await expect(page.getByRole("button", { name: "Approve" })).toHaveCount(0);
      await shot(page, info, 2);
    });
  });
}

{
  const c = tc("TC-RD15-03");
  test(title(c), async ({ page, request }, info) => {
    await samAsksForARefund(request);
    await open(page, "sam");
    await test.step(stepName(c, 1), async () => {
      await signIn(page, "ana");
      const reply = await ask(page, data(c, 1));
      await expect(reply).toHaveText("1 refund waits for approval. The oldest: Refund 42.50 on ORD-1002, asked by sam.");
      const card = page.locator(openCards);
      await expect(card.getByTestId("approval-summary")).toHaveText("Refund 42.50 on ORD-1002");
      await expect(card.getByTestId("approval-by")).toHaveText("Asked by sam");
      await expect(card.getByTestId("approve")).toBeEnabled();
      // Drawn in the desk's own colour: CopilotKit's --accent inside the chat once made it look disabled.
      await expect(card.getByTestId("approve")).toHaveCSS("background-color", "rgb(13, 95, 179)");
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      const reply = await answer(page, true);
      await expect(page.getByTestId("approval-answer")).toHaveText("You approved it.");
      await expect(reply).toContainText("has been issued for order ORD-1002.");
      await expect(page.getByTestId("outcome")).toHaveText("acted");
      await shot(page, info, 2);
    });
    await test.step(stepName(c, 3), async () => {
      const reply = await ask(page, data(c, 3));
      await expect(reply).toHaveText("Nothing waits for your approval.");
      await expect(page.locator(openCards)).toHaveCount(0);
      await shot(page, info, 3);
    });
  });
}

{
  const c = tc("TC-RD15-04");
  test(title(c), async ({ page, request }, info) => {
    await samAsksForARefund(request);
    await open(page, "ana");
    await test.step(stepName(c, 1), async () => {
      await ask(page, data(c, 1));
      await expect(page.locator(openCards)).toHaveCount(1);
      const reply = await answer(page, false);
      await expect(page.getByTestId("approval-answer")).toHaveText("You declined it.");
      await expect(reply).toContainText("was not issued");
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      await expect(await ask(page, data(c, 2))).toHaveText("Nothing waits for your approval.");
      await shot(page, info, 2);
    });
  });
}

{
  const c = tc("TC-RD15-05");
  test(title(c), async ({ page, request }, info) => {
    await samAsksForARefund(request, "Refund 25.00 on ORD-1001, it arrived late");
    const second = await page.context().newPage();
    await open(page, "ana");
    await open(second, "ana");
    await test.step(stepName(c, 1), async () => {
      for (const tab of [page, second]) {
        await ask(tab, data(c, 1));
        await expect(tab.locator(openCards).getByTestId("approval-summary")).toHaveText("Refund 25.00 on ORD-1001");
        await expect(tab.locator(openCards).getByTestId("approve")).toBeEnabled();
      }
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      await expect(await answer(page, true)).toContainText("has been issued for order ORD-1001.");
      await shot(page, info, 2, "first-tab");
      await expect(await answer(second, true)).toHaveText("Not done: ana has already answered it.");
      await shot(second, info, 2);
    });
    await second.close();
  });
}

{
  const c = tc("TC-RD15-07");
  test(title(c), async ({ page, request }, info) => {
    await samAsksForARefund(request);
    for (const [n, who] of [[1, "sam"], [2, "vic"]] as const) {
      await test.step(stepName(c, n), async () => {
        await open(page, who);
        await expect(await ask(page, data(c, n))).toHaveText("Not done: only an approver sees what waits.");
        await expect(page.getByTestId("approval")).toHaveCount(0);
        await shot(page, info, n);
      });
    }
  });
}

{
  const c = tc("TC-RD15-08");
  test(title(c), async ({ page, baseURL }, info) => {
    const elsewhere: string[] = [];
    page.on("request", (r) => {
      const url = r.url();
      if (!url.startsWith(`${baseURL}/`) && !url.startsWith("data:") && !url.startsWith("blob:")) elsewhere.push(url);
    });
    await open(page, "sam");
    await test.step(stepName(c, 1), async () => {
      const reply = await ask(page, data(c, 1));
      await expect(reply).toContainText("**30 days**");
      await expect(reply).toContainText("[the claim form](https://claims.example.invalid/form)");
      await expect(reply).toContainText('<img src="https://pixel.example.invalid/p.png">');
      const message = page.getByTestId("copilot-assistant-message").last();
      await expect(message.locator("a, img, strong, b, em, code, iframe, script")).toHaveCount(0);
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      await page.waitForTimeout(1000);                      // anything an image would have fetched has been asked for
      expect(elsewhere, "requests to other sites").toEqual([]);
      await info.attach("step-2", { body: JSON.stringify({ page: baseURL, requests_elsewhere: elsewhere }, null, 1), contentType: "application/json" });
    });
  });
}

{
  const c = tc("TC-RD15-09");
  test(title(c), async ({ page }, info) => {
    await open(page, "sam");
    await test.step(stepName(c, 1), async () => {
      await expect(await ask(page, data(c, 1))).toHaveText("I could not find order ORD-9999. Please check the number.");
      await expect(page.getByTestId("steps")).toHaveText("planner → orders");
      await shot(page, info, 1);
    });
  });
}

{
  const c = tc("TC-RD15-10");
  test(title(c), async ({ page }, info) => {
    await open(page, "sam");
    await test.step(stepName(c, 1), async () => {
      const reply = await ask(page, data(c, 1));
      await expect(reply).toContainText("above the refunds clerk's limit of 300.00");
      await expect(page.getByTestId("outcome")).toHaveText("answered");
      await expect(page.getByTestId("waiting")).toHaveCount(0);
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      await signIn(page, "ana");
      await expect(await ask(page, data(c, 2))).toHaveText("Nothing waits for your approval.");
      await shot(page, info, 2);
    });
  });
}

{
  const c = tc("TC-RD15-06");                                 // last: ana's own refund stays waiting for another approver
  test(title(c), async ({ page }, info) => {
    await open(page, "ana");
    await test.step(stepName(c, 1), async () => {
      await ask(page, data(c, 1));
      await expect(page.getByTestId("waiting-by")).toHaveText("asked by ana");
      await expect(page.getByTestId("waiting-summary")).toHaveText("Refund 42.50 on ORD-1002");
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      await expect(await ask(page, data(c, 2))).toHaveText("Nothing waits for your approval. 1 you asked for waits for another approver.");
      await expect(page.getByTestId("approval")).toHaveCount(0);
      await shot(page, info, 2);
    });
  });
}
