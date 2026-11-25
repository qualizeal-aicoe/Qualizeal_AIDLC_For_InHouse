// The acceptance suite for story RD-12 (tests/qz/RD-12.json): the console in a browser and the HTTP interface, each
// test automating one approved case. It runs on its own, apart from the unit tests:
//
//   cd tests/acceptance && npm ci && npx playwright install chromium && npx playwright test
//
// It starts the desk itself on the offline stub, with a scratch state database, so it needs no key and changes nothing
// of yours. PW_CHANNEL=chrome uses an installed Chrome instead of a downloaded browser.
import { defineConfig } from "@playwright/test";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const port = Number(process.env.DESK_PORT || 8765);
const scratch = mkdtempSync(join(tmpdir(), "desk-acceptance-"));

export default defineConfig({
  testDir: ".",
  workers: 1,                      // one desk and one state database: the cases run one after another
  retries: 0,
  timeout: 90_000,
  expect: { timeout: 30_000 },     // a crew run on the stub takes a few seconds
  reporter: [["list"], ["json", { outputFile: "reports/playwright.json" }], ["html", { outputFolder: "reports/html", open: "never" }]],
  use: { baseURL: `http://127.0.0.1:${port}`, trace: "retain-on-failure" },
  projects: [
    { name: "api", testMatch: /api\.spec\.ts$/ },
    { name: "console", testMatch: /console\.spec\.ts$/,
      // Every test is recorded; actions are slowed a little (PW_SLOWMO, in milliseconds) so a person can follow the recording.
      use: { browserName: "chromium", channel: process.env.PW_CHANNEL || undefined, viewport: { width: 1280, height: 800 }, video: "on",
             launchOptions: { slowMo: Number(process.env.PW_SLOWMO ?? 250) } } },
  ],
  webServer: {
    command: `uv run python -m agent.server --port ${port}`,
    cwd: join(__dirname, "..", ".."),
    url: `http://127.0.0.1:${port}/health`,
    reuseExistingServer: false,
    timeout: 180_000,
    env: {
      AGENT_MODE: "stub", AGENT_IDENTITY: "demo", AGENT_RATE_PER_MINUTE: "600", AGENT_CORS_ORIGINS: "",
      AGENT_STATE_DB: join(scratch, "state.db"), AGENT_CREW_LOG: join(scratch, "crew.jsonl"), AGENT_AUDIT_LOG: join(scratch, "audit.jsonl"),
    },
  },
});
