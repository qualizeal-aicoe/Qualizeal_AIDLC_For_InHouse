// Story RD-15's suite (tests/qz/RD-15.json): the CopilotKit page in a browser, each test automating one approved case.
// It runs on its own, apart from the desk's unit tests and the RD-12 console suite:
//
//   cd copilot && npm ci && npx playwright install chromium && npx playwright test
//
// It starts everything itself, on the offline stub with a scratch state database, so it needs no key and changes
// nothing of yours: a stand-in knowledge service (e2e/knowledge.mjs), the desk, and the page (built, then started).
// PW_CHANNEL=chrome uses an installed Chrome instead of a downloaded browser.
import { defineConfig } from "@playwright/test";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const page = Number(process.env.PAGE_PORT || 3115);
const desk = Number(process.env.DESK_PORT || 8768);
const knowledge = Number(process.env.KNOWLEDGE_PORT || 8794);
const scratch = mkdtempSync(join(tmpdir(), "desk-copilot-"));
process.env.DESK_PORT = String(desk);

export default defineConfig({
  testDir: "e2e",
  workers: 1,                      // one desk and one state database: the cases run one after another, in file order
  retries: 0,
  timeout: 120_000,
  expect: { timeout: 30_000 },     // a crew run on the stub takes a few seconds
  reporter: [["list"], ["json", { outputFile: "reports/playwright.json" }], ["html", { outputFolder: "reports/html", open: "never" }]],
  use: {
    baseURL: `http://127.0.0.1:${page}`,
    browserName: "chromium",
    channel: process.env.PW_CHANNEL || undefined,
    viewport: { width: 1280, height: 860 },
    video: "on",                   // every test is recorded; actions are slowed a little so a person can follow it
    trace: "retain-on-failure",
    launchOptions: { slowMo: Number(process.env.PW_SLOWMO ?? 200) },
  },
  webServer: [
    {
      command: "node e2e/knowledge.mjs",
      url: `http://127.0.0.1:${knowledge}/health`,
      reuseExistingServer: false,
      env: { KNOWLEDGE_PORT: String(knowledge) },
    },
    {
      command: `uv run python -m agent.server --port ${desk}`,
      cwd: join(__dirname, ".."),
      url: `http://127.0.0.1:${desk}/health`,
      reuseExistingServer: false,
      timeout: 180_000,
      env: {
        AGENT_MODE: "stub", AGENT_IDENTITY: "demo", AGENT_RATE_PER_MINUTE: "600", AGENT_CORS_ORIGINS: "",
        KNOWLEDGE_URL: `http://127.0.0.1:${knowledge}`,
        AGENT_STATE_DB: join(scratch, "state.db"), AGENT_CREW_LOG: join(scratch, "crew.jsonl"), AGENT_AUDIT_LOG: join(scratch, "audit.jsonl"),
      },
    },
    {
      command: `node scripts/next.mjs build && node scripts/next.mjs start --hostname 127.0.0.1 --port ${page}`,
      url: `http://127.0.0.1:${page}/`,
      reuseExistingServer: false,
      timeout: 300_000,
      env: { DESK_URL: `http://127.0.0.1:${desk}`, NEXT_PUBLIC_DESK_IDENTITY: "demo" },
    },
  ],
});
