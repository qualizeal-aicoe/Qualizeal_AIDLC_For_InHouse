# A full-stack demo, with its tests

The quickest realistic demo of the whole life cycle, from one command: a **backend** (three agents behind an HTTP
interface), a **frontend** (a support console), **test cases** designed from the story and **test scripts** that
automate every one of them, a **CI pipeline** that runs the suite on its own, and a **GitHub Pages** site with the
console and the latest test evidence. It needs no key and no cloud account, and it is the same project every time, so
it is safe to show live.

<!-- video: refund-desk | The Refund Desk, recorded as it ran with Studio 1.9.0: created, tested, its suite run and packaged, its site and console in a browser -->

## What is in it

| Part | Where | What it shows |
|---|---|---|
| Backend | `agent/` | A CrewAI planner that sends each request to an orders clerk or a refunds clerk, each with its own tools and limits in code; an HTTP interface where a refund waits for a person and is answered once; each agent also over A2A |
| Frontend | `web/` | The support console: ask as sam, approve as ana, look up as vic. Served by the backend at `/`; nothing from the desk is put on the page as HTML |
| Chat page | `copilot/` | CopilotKit's chat (Next.js) on the desk's AG-UI endpoint: the agents that worked on each run, what waits, and an approval card for approvers; replies shown as text |
| Test cases | `tests/qz/RD-12.json`, `RD-15.json` | Story RD-12: 5 acceptance criteria, 11 cases designed with boundary, equivalence, state and decision-table techniques; story RD-15, the chat page: 5 criteria, 10 cases; `qz test check` reads READY for both |
| Test scripts | `tests/acceptance/`, `copilot/e2e/` | TypeScript Playwright, one test per case, step names read from the case file, a screenshot or the requests and replies for every step, a recording of every browser test |
| Unit tests and evals | `tests/`, `evals/` | 106 tests; a 32-case gold set checked at the tool, response and outcome levels, 8 of them on which agent did what |
| CI pipeline | `.github/workflows/ci.yml`, `acceptance.yml` | Unit tests, the gold set, the QualiZeal standards, the container, a vulnerability scan; the acceptance suite as a job of its own, on every pull request and by hand |
| GitHub Pages | `.github/workflows/pages.yml`, `web/pages.py` | The console and the packaged suite as they ran on main, published once a person turns Pages on |

## Run it

<div class="steps" markdown="1">

### Create the project

In Claude Code, `/qz-aidlc:qz-build crewai-a2a`, or from the folder you cloned:

```sh
uv run -q --no-project --python ">=3.11,<3.14" python -I -X utf8 plugins/qz-aidlc/scripts/qz.py build new crewai-a2a ../refund-desk --name "Refund Desk"
cd ../refund-desk && uv sync
```

### Run the unit tests and the gold set

```term
$ uv run -m pytest -q tests
98 passed in 33.65s
$ python3 .claude/qz/scripts/qz.py eval run
PASS: 32/32 passed [tool 32/32 · response 30/30 · outcome 32/32] (100.0%, 95% interval 89% to 100%) · p95 4291 ms · mode stub
```

### Read the test cases

```term
$ python3 .claude/qz/scripts/qz.py test check --file tests/qz/RD-12.json
Test design: READY · 11 cases for 5 criteria · draft 0, reviewed 11, approved 0
```

`qz test matrix --file tests/qz/RD-12.json` writes the traceability: each criterion with the cases that cover it. A
person approves them with `qz test approve all-reviewed --by "<name>"`: a good moment to stop and show the gate in a
live demo.

### Run the acceptance suite on its own

```term
$ cd tests/acceptance && npm ci
added 5 packages, and audited 6 packages in 504ms
found 0 vulnerabilities
$ PW_CHANNEL=chrome npx playwright test
Running 11 tests using 1 worker
  ✓   1 [api] › api.spec.ts:14:3 › TC-RD12-07 Refund amounts on each side of the limits (381ms)
  ✓   2 [api] › api.spec.ts:31:3 › TC-RD12-08 Who may see and answer what waits (165ms)
  ✓   3 [api] › api.spec.ts:63:3 › TC-RD12-09 A second answer changes nothing (137ms)
  ✓   4 [api] › api.spec.ts:88:3 › TC-RD12-10 A page on another site gets no cross-origin answer (26ms)
  ✓   5 [console] › console.spec.ts:22:3 › TC-RD12-01 A support agent asks where an order is (1.7s)
  ✓   6 [console] › console.spec.ts:42:3 › TC-RD12-02 A refund waits for a person, and an approver approves it once (2.2s)
  ✓   7 [console] › console.spec.ts:70:3 › TC-RD12-03 A declined refund changes nothing (2.2s)
  ✓   8 [console] › console.spec.ts:92:3 › TC-RD12-04 A refund above the clerk's limit is refused at once (1.8s)
  ✓   9 [console] › console.spec.ts:112:3 › TC-RD12-05 Nobody approves a refund they asked for (2.0s)
  ✓  10 [console] › console.spec.ts:132:3 › TC-RD12-06 A viewer looks orders up but cannot refund or see what waits (2.2s)
  ✓  11 [console] › console.spec.ts:156:3 › TC-RD12-11 An order that does not exist gets a plain answer (1.5s)
  11 passed (17.4s)
```

The suite starts its own desk on the offline stub with a scratch state database, so it changes nothing of yours.
`npm run test:api` or `npm run test:console` runs one half. `PW_CHANNEL=chrome` uses an installed Chrome instead of
downloading a browser; the run above used it.

### Package the run

```term
$ python3 .claude/qz/scripts/qz.py test pack --cases tests/qz --playwright tests/acceptance/reports/playwright.json --out reports/suite --name "RD-12 acceptance"
Test suite PASS: 11/11 cases passed (0 failed, 0 not run) · 5/5 criteria covered and passing · 29/29 steps with evidence
Package: reports/suite/index.html · zip: reports/TestSuite_RD-12_acceptance.zip
```

### The chat page, and its suite

```sh
cd copilot && npm ci                                        # every version pinned; no install script runs
```

```term
$ PW_CHANNEL=chrome npx playwright test
Running 10 tests using 1 worker
  ✓   1 e2e/desk.spec.ts:15:3 › TC-RD15-01 A support agent asks where an order is and sees the agents that answered (1.8s)
  ✓   2 e2e/desk.spec.ts:34:3 › TC-RD15-02 A refund waits for a person, and the person who asked cannot approve it (1.5s)
  ✓   3 e2e/desk.spec.ts:53:3 › TC-RD15-03 An approver asks what waits and approves the refund once (2.8s)
  ✓   4 e2e/desk.spec.ts:86:3 › TC-RD15-04 A declined refund changes nothing (2.7s)
  ✓   5 e2e/desk.spec.ts:106:3 › TC-RD15-05 A second answer from another tab changes nothing (4.0s)
  ✓   6 e2e/desk.spec.ts:131:3 › TC-RD15-07 Only an approver sees what waits (2.8s)
  ✓   7 e2e/desk.spec.ts:146:3 › TC-RD15-08 Markup in a reply is shown as text, and the page fetches nothing from other sites (2.4s)
  ✓   8 e2e/desk.spec.ts:172:3 › TC-RD15-09 An order that does not exist gets a plain answer (1.4s)
  ✓   9 e2e/desk.spec.ts:184:3 › TC-RD15-10 A refund above the clerk's limit is refused and never waits (2.3s)
  ✓  10 e2e/desk.spec.ts:203:3 › TC-RD15-06 Nobody approves a refund they asked for (2.2s)
  10 passed (60.0s)
$ cd .. && python3 .claude/qz/scripts/qz.py test pack --cases tests/qz --playwright tests/acceptance/reports/playwright.json --playwright copilot/reports/playwright.json --out reports/suite --name "Refund Desk acceptance"
Test suite PASS: 21/21 cases passed (0 failed, 0 not run) · 10/10 criteria covered and passing · 49/49 steps with evidence
```

The suite builds the page and starts it, the desk on the offline stub with a scratch state database, and a stand-in
knowledge service that answers with Markdown, a link, an image and HTML, so case 08 can show they stay text. To use the
page yourself: `uv run python -m agent.server` in one terminal, `cd copilot && npm run dev` in another, then
http://localhost:3000. Ask as sam for a refund on ORD-1002, switch to ana and ask what waits.

### Put the site together, and use the console

```sh
uv run python web/pages.py --out _site                     # the site the pages workflow publishes
uv run python -m agent.server                               # then http://127.0.0.1:8080: the console, served by the desk
```

To try the hosted console before Pages is on, serve `_site` and allow it:
`python3 -m http.server 8090 -d _site` and `AGENT_CORS_ORIGINS=http://127.0.0.1:8090 uv run python -m agent.server`.

</div>

!!! success "What you should see"
    <figure class="shot"><img src="../media/refund-desk-suite.jpg" alt="The packaged acceptance suite: 11 of 11 cases passed, 5 of 5 criteria covered and passing, each case with its type, priority, result, evidence and script" loading="lazy" width="1366" height="1424"><figcaption>The packaged suite: each criterion with the cases that cover it, and each case with its result, evidence and script. Each case opens to its steps, a screenshot after every step, the recording and the script that ran it.</figcaption></figure>

!!! success "What the chat page shows an approver"
    <figure class="shot"><img src="../media/refund-desk-copilot-approval.jpg" alt="The CopilotKit page signed in as ana, an approver: the reply says one refund waits, Refund 42.50 on ORD-1002 asked by sam, under it an approval card with Approve and Decline, and beside the chat the run's outcome, listed" loading="lazy" width="1160" height="405"><figcaption>Ana asks what waits. The answer comes from the desk's records, not from a model, and the card goes only to an approver who did not ask: sam cannot approve his own refund, and ana gets no card for one of hers.</figcaption></figure>
    <figure class="shot"><img src="../media/refund-desk-copilot-text.jpg" alt="The CopilotKit page answering how long the refund window is: the stand-in document's bold text, link, image and HTML tag appear as plain characters, with the source named" loading="lazy" width="1160" height="405"><figcaption>A document with Markdown, a link, an image and an HTML tag in it: shown as text, so nothing on the page can be made to load from another site.</figcaption></figure>

## On GitHub
## On GitHub

1. Put the project in a repository: `/qz-aidlc:qz-publish` (a new private repository, an existing one, or the team's).
   The push and the pull request each ask first.
2. On the pull request: `ci` runs the unit tests, the gold set, the standards, the container and the vulnerability
   scan; `acceptance` runs the suite on its own and keeps the packaged suite with the run. Each has a Run workflow
   button.
3. Once, on the repository's website: Settings > Pages > Source: **GitHub Actions**, and Settings > Secrets and
   variables > Actions > Variables: `DEPLOY_PAGES` = `true`.
4. After the merge, `pages` runs the suite on main, packages it, and publishes the site: the console at `/console/`,
   the suite at `/tests/`, Playwright's report at `/report/`.
5. The console on Pages calls the desk on the computer of whoever opens it. Start the desk allowing the site:
   `AGENT_CORS_ORIGINS=https://<owner>.github.io uv run python -m agent.server`. Chrome or Edge may ask whether the
   site may reach your computer's network: allow it for the demo.

## A 15-minute live demo

| Minutes | Who | What |
|---|---|---|
| 2 | Presenter | Create the project with one command; open the console; ask, wait, approve |
| 4 | Developer, in Claude Code | A new story, for example "a refund needs a reason": `/qz-aidlc:qz-deliver RD-13`, built test-first on a branch |
| 4, at the same time | Tester, in a second session | `/qz-aidlc:qz-test RD-13`: the cases designed with techniques, approved, the scripts written against the build |
| 3 | Either | The acceptance suite on its own, then the package: every step's evidence, the recordings |
| 2 | Presenter | The pull request: `ci` and `acceptance` green; after the merge, the Pages site with the new run |

## If something does not work

- **Port 8080 or 8765 is busy**: `DESK_PORT=8766 npx playwright test` for the suite; `--port` for the server.
- **`npx playwright install` cannot download a browser** (a company proxy): `PW_CHANNEL=chrome` (or `msedge`) uses
  the browser already on the laptop.
- **The hosted console says the desk is not answering**: the desk is not running, or was started without
  `AGENT_CORS_ORIGINS` naming the site, or the browser's local-network prompt was declined.
- **A case fails**: its page in the package shows the step, the screenshot and the recording. Triage it as a product
  bug, a page that changed, the environment or a test fault before changing anything.

## What was checked, and what was not

- <span class="pill ok">Run</span> Here, with Studio 1.9.0 on Python 3.13 and Chrome: the 98 unit tests, the 32 gold
  cases, the 11 acceptance cases in a browser and over HTTP, the package (PASS, 29 of 29 steps with evidence), the
  site put together and served, and the console calling the desk across origins. The outputs on this page are
  from the run in the video above, except the gold set, which is not in it.
- <span class="pill ok">Run</span> Here, with Studio 1.11.0: the 106 unit tests, the chat page's type check and its 10
  cases in Chrome, both stories packaged together (21 of 21 cases, 49 of 49 steps with evidence). The chat page's
  outputs and pictures on this page are from that run.
- <span class="pill ok">Run</span> The Studio's CI creates this project on every pull request, runs both suites on
  their own, packages them and builds the site.
- <span class="pill warn">Not yet</span> The project's own workflows on GitHub, and a Pages deployment: they run once
  the project is in a repository and Pages is turned on.
- <span class="pill warn">Not yet</span> The two Claude Code sessions of the 15-minute demo: they are the
  [Deliver](story-to-pr.md) and [Test](test-lifecycle.md) lanes, and need a person signed in to Claude.
- <span class="pill warn">Not run</span> A live model: the agents run on the offline stub. Set `AGENT_MODEL` and a key
  for a live run, and measure it with the live gold set first.
