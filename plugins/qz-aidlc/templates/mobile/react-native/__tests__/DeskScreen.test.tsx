/* The screen against the fake desk, the way a person uses it. Each test's name starts with its case id in
   tests/qz/RD-14.json, and each step is the step in the case file. */
import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import DeskScreen, { NOTICE } from "../src/DeskScreen";
import { DeskClient } from "../src/desk";
import { fakeDesk } from "./fakeDesk";

async function open(desk = fakeDesk()) {
  await render(<DeskScreen makeClient={(who) => new DeskClient("http://desk.test", { demoUser: who }, desk.fetchFn)} />);
  return desk;
}

async function ask(text: string) {
  await fireEvent.changeText(screen.getByTestId("message"), text);
  await fireEvent.press(screen.getByTestId("ask"));
}

test("TC-RD14-01 A support agent asks where an order is", async () => {
  await open();
  // 1. Open the app as sam (support)
  expect(screen.getByText("Refund Desk")).toBeTruthy();
  expect(screen.getByTestId("notice")).toHaveTextContent(NOTICE);
  // 2. Ask where an order is
  await ask("Where is my order ORD-1001?");
  expect(await screen.findByTestId("reply")).toHaveTextContent("Order ORD-1001 is shipped with DHL.");
  expect(screen.getByTestId("outcome")).toHaveTextContent("answered");
  expect(screen.getByTestId("agents")).toHaveTextContent("planner → orders");
});

test("TC-RD14-02 A refund waits for a person and changes nothing", async () => {
  const desk = await open();
  // 1. Ask for a refund as sam
  await ask("Refund ORD-1002, it arrived damaged");
  expect(await screen.findByTestId("outcome")).toHaveTextContent("awaiting approval");
  expect(screen.getByTestId("reply")).toHaveTextContent(/nothing has been changed/);
  expect(desk.runs.map((r) => r.status)).toEqual(["awaiting_approval"]);
});

test("TC-RD14-03 An approver sees what waits and approves it once", async () => {
  await open();
  await ask("Refund ORD-1002, it arrived damaged");
  await screen.findByTestId("result");
  // 1. Switch to ana (approver)
  await fireEvent.press(screen.getByTestId("who-ana"));
  expect(await screen.findByTestId("waiting-item")).toHaveTextContent(/Refund 42\.50 on ORD-1002 · asked by sam/);
  // 2. Approve it
  await fireEvent.press(screen.getByTestId("approve"));
  await waitFor(() => expect(screen.queryByTestId("waiting-item")).toBeNull());
  expect(screen.getAllByTestId("reply")[0]).toHaveTextContent("Refund RF-7001 of 42.50 has been issued for order ORD-1002.");
  expect(screen.getAllByTestId("outcome")[0]).toHaveTextContent("acted");
  expect(screen.getByText("approved by ana")).toBeTruthy();
  expect(screen.getByTestId("wait-note")).toHaveTextContent("Nothing waits for a person.");
});

test("TC-RD14-05 Someone who is not an approver sees no waiting list", async () => {
  const desk = await open();
  // 1. Open the app as sam (support)
  expect(await screen.findByTestId("wait-note")).toHaveTextContent(/^Only an approver sees what waits\./);
  expect(screen.queryByTestId("waiting-item")).toBeNull();
  await fireEvent.press(screen.getByTestId("who-vic"));
  expect(screen.getByTestId("wait-note")).toHaveTextContent(/^Only an approver sees what waits\./);
  expect(desk.calls.filter((c) => c.path === "/runs")).toEqual([]);
});

test("TC-RD14-06 The desk does not answer", async () => {
  await open(fakeDesk({ down: true }));
  // 1. Ask where an order is
  await ask("Where is my order ORD-1001?");
  expect(await screen.findByTestId("offline")).toHaveTextContent(/The desk is not answering\./);
  expect(screen.getByTestId("message").props.value).toBe("Where is my order ORD-1001?");
  expect(screen.queryByTestId("result")).toBeNull();
});

test("TC-RD14-07 A reply with markup is shown as text", async () => {
  await open();
  // 1. Ask anything
  await ask("Show me <b>bold</b>");
  expect(await screen.findByTestId("reply")).toHaveTextContent("You said <b>bold</b> <script>alert(1)</script>");
  expect(screen.getByTestId("notice")).toHaveTextContent(NOTICE);
});

test("TC-RD14-10 When the desk is back, the kept message is answered", async () => {
  const desk = fakeDesk({ down: true });
  await open(desk);
  await ask("Where is my order ORD-1001?");
  await screen.findByTestId("offline");
  // 1. Start the desk again and press Ask
  desk.setDown(false);
  await fireEvent.press(screen.getByTestId("ask"));
  expect(await screen.findByTestId("reply")).toHaveTextContent("Order ORD-1001 is shipped with DHL.");
  expect(screen.getByTestId("message").props.value).toBe("");
  expect(screen.queryByTestId("offline")).toBeNull();
});
