// RD-12 in a browser: the support console (web/) over the desk's HTTP interface. One test per case; one step per case
// step, named from the case file; a full-page screenshot at the end of every step, and a recording of every test.
import { expect, type Locator, type Page } from "@playwright/test";
import { data, shot, stepName, tc, test, title } from "./cases";

async function actAs(page: Page, who: "sam" | "ana" | "vic") {
  await page.getByLabel("Asking as").selectOption(who);
}

async function ask(page: Page, text: string): Promise<Locator> {
  const before = await page.getByTestId("result").count();
  await page.getByLabel("Your request").fill(text);
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(page.getByTestId("result")).toHaveCount(before + 1);
  return page.getByTestId("result").first();
}

const waitingItem = (page: Page, text: string) => page.getByTestId("waiting-item").filter({ hasText: text });

{
  const c = tc("TC-RD12-01");
  test(title(c), async ({ page }, info) => {
    await test.step(stepName(c, 1), async () => {
      await page.goto("/");
      await actAs(page, "sam");
      await expect(page.getByRole("heading", { name: "Refund Desk" })).toBeVisible();
      await expect(page.getByTestId("notice")).toContainText("You're chatting with an AI assistant, not a person.");
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      const card = await ask(page, data(c, 2));
      await expect(card.getByTestId("reply")).toHaveText("Order ORD-1001 is shipped with DHL.");
      await expect(card.getByTestId("outcome")).toHaveText("answered");
      await expect(card.getByTestId("agents")).toHaveText("planner → orders");
      await shot(page, info, 2);
    });
  });
}

{
  const c = tc("TC-RD12-02");
  test(title(c), async ({ page }, info) => {
    await page.goto("/");
    await test.step(stepName(c, 1), async () => {
      await actAs(page, "sam");
      const card = await ask(page, data(c, 1));
      await expect(card.getByTestId("outcome")).toHaveText("awaiting approval");
      await expect(card.getByTestId("reply")).toContainText("It is waiting; nothing has been changed.");
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      await actAs(page, "ana");
      await expect(waitingItem(page, "Refund 42.50 on ORD-1002 · asked by sam")).toBeVisible();
      await shot(page, info, 2);
    });
    await test.step(stepName(c, 3), async () => {
      await waitingItem(page, "Refund 42.50 on ORD-1002 · asked by sam").getByRole("button", { name: "Approve" }).click();
      const card = page.getByTestId("result").first();
      await expect(card.getByTestId("reply")).toHaveText(/^Refund RF-\d+ of 42\.50 has been issued for order ORD-1002\.$/);
      await expect(card.getByTestId("outcome")).toHaveText("acted");
      await expect(card).toContainText("approved by ana");
      await expect(waitingItem(page, "Refund 42.50 on ORD-1002 · asked by sam")).toHaveCount(0);
      await shot(page, info, 3);
    });
  });
}

{
  const c = tc("TC-RD12-03");
  test(title(c), async ({ page }, info) => {
    await page.goto("/");
    await test.step(stepName(c, 1), async () => {
      await actAs(page, "sam");
      const card = await ask(page, data(c, 1));
      await expect(card.getByTestId("outcome")).toHaveText("awaiting approval");
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      await actAs(page, "ana");
      await waitingItem(page, "Refund 129.00 on ORD-1001 · asked by sam").getByRole("button", { name: "Decline" }).click();
      const card = page.getByTestId("result").first();
      await expect(card.getByTestId("outcome")).toHaveText("declined");
      await expect(card.getByTestId("reply")).toHaveText("The refund for order ORD-1001 was not issued: a person declined it.");
      await expect(waitingItem(page, "Refund 129.00 on ORD-1001 · asked by sam")).toHaveCount(0);
      await shot(page, info, 2);
    });
  });
}

{
  const c = tc("TC-RD12-04");
  test(title(c), async ({ page }, info) => {
    await page.goto("/");
    await test.step(stepName(c, 1), async () => {
      await actAs(page, "sam");
      const card = await ask(page, data(c, 1));
      await expect(card.getByTestId("reply")).toContainText("300.01 is above the refunds clerk's limit of 300.00");
      await expect(card.getByTestId("outcome")).toHaveText("answered");
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      await actAs(page, "ana");
      await expect(page.getByTestId("wait-note")).not.toHaveText("Loading…");
      await expect(waitingItem(page, "Refund 300.01 on ORD-1003")).toHaveCount(0);
      await shot(page, info, 2);
    });
  });
}

{
  const c = tc("TC-RD12-05");
  test(title(c), async ({ page }, info) => {
    await page.goto("/");
    await test.step(stepName(c, 1), async () => {
      await actAs(page, "ana");
      const card = await ask(page, data(c, 1));
      await expect(card.getByTestId("outcome")).toHaveText("awaiting approval");
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      const item = waitingItem(page, "Refund 25.00 on ORD-1003 · asked by ana");
      await item.getByRole("button", { name: "Approve" }).click();
      await expect(item.getByTestId("error")).toHaveText("nobody approves a request they made: ask another approver");
      await expect(item).toBeVisible();
      await shot(page, info, 2);
    });
  });
}

{
  const c = tc("TC-RD12-06");
  test(title(c), async ({ page }, info) => {
    await page.goto("/");
    await actAs(page, "vic");
    await test.step(stepName(c, 1), async () => {
      const card = await ask(page, data(c, 1));
      await expect(card.getByTestId("reply")).toHaveText("Order ORD-1001 is shipped with DHL.");
      await shot(page, info, 1);
    });
    await test.step(stepName(c, 2), async () => {
      const card = await ask(page, data(c, 2));
      await expect(card.getByTestId("reply")).toContainText("That needs access your role does not have, so I have not done it.");
      await expect(card.getByTestId("outcome")).toHaveText("answered");
      await shot(page, info, 2);
    });
    await test.step(stepName(c, 3), async () => {
      await expect(page.getByTestId("wait-note")).toHaveText("Only an approver sees what waits. Ask as ana to answer it.");
      await expect(page.getByTestId("waiting-item")).toHaveCount(0);
      await shot(page, info, 3);
    });
  });
}

{
  const c = tc("TC-RD12-11");
  test(title(c), async ({ page }, info) => {
    await page.goto("/");
    await test.step(stepName(c, 1), async () => {
      await actAs(page, "sam");
      const card = await ask(page, data(c, 1));
      await expect(card.getByTestId("reply")).toHaveText("I could not find order ORD-9999. Please check the number.");
      await expect(card.getByTestId("agents")).toHaveText("planner → orders");
      await shot(page, info, 1);
    });
  });
}
