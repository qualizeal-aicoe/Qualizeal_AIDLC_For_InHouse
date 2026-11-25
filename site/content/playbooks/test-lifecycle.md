# Testing, from story to evidence

The Test lane works beside development, from the same story the developer takes. The tester designs the cases with
named techniques while the code is being written, a person approves them, the scripts are written against the running
build, and one package holds every case with its result and the evidence for each step. Only approved cases ever
leave for a tracker.

!!! example "See it on a real story"
    The CrewAI starter carries story RD-12 with its 11 cases and a suite that automates every one of them:
    [A full-stack demo, with its tests](fullstack-demo.md) runs it from start to finish.

<div class="steps" markdown="1">

### Read the story

```text
/qz-aidlc:qz-test RD-12
```

From the tracker, `qz test sync pull --tracker ado|jira --story <id>`, run under the credential proxy so no token is
held, fills `tests/qz/` with the acceptance criteria and the tests already linked. Otherwise the Jira connector, or
what you paste. A criterion that cannot be tested as written is a question back to the story owner; the lane never
invents the missing rule.

### Design with named techniques

```sh
qz test technique boundary '{"min": 0.01, "max": 300.00, "step": 0.01}'
qz test technique decision-table '<conditions and rules as JSON>'
```

Boundary values, equivalence classes, pairwise for many options, decision tables (which report missing and
contradictory rules: findings for the story owner) and state transitions. Each case has a type, a priority, the
technique, steps and an expected result a tester can see fail. Agentic features add agent-behaviour cases: the wrong
tool, a tool not allowed, an approval declined, an instruction hidden in content, the loop limit.

### Check, trace, approve

```sh
qz test check --file tests/qz/RD-12.json     # every criterion has a positive case and a negative or boundary one
qz test matrix --file tests/qz/RD-12.json    # tests/qz/traceability.md
qz test approve all-reviewed --by "<your name>"
```

### Write the scripts against the running build

TypeScript Playwright, one test per case and one `test.step` per case step, the step names read from the case file so
the approved case and the script cannot drift. A full-page screenshot after every page step; the requests and replies
after every API step; a recording of every browser test. Locators by role, label or test id, never by layout.

### Run them on their own, then package

```sh
cd tests/acceptance && npm ci && npx playwright test
qz test pack --cases tests/qz --playwright tests/acceptance/reports/playwright.json --out reports/suite --name "RD-12 acceptance"
```

The package is a folder that opens without any tool: the story, each criterion with its cases and state, and each case
with its steps, expected results, screenshot or request and reply per step, the recording, and the script. It is PASS
only when every case ran and passed and every criterion is covered by passing cases.

### Write back, once

`qz test sync cases --yes` writes approved cases to Azure DevOps or Jira once (a linked test with the same title is
enriched in place); `qz test sync results --junit <file> --yes` posts results on the items they test. Or export to
Xray, CSV, Gherkin or a Playwright skeleton. Unattended, only a signed envelope writes.

</div>

!!! success "What you should see"
    ```term
    $ qz test check --file tests/qz/RD-12.json
    Test design: READY · 11 cases for 5 criteria · draft 0, reviewed 11, approved 0
    $ qz test pack --cases tests/qz --playwright tests/acceptance/reports/playwright.json --out reports/suite --name "RD-12 acceptance"
    Test suite PASS: 11/11 cases passed (0 failed, 0 not run) · 5/5 criteria covered and passing · 29/29 steps with evidence
    Package: reports/suite/index.html · zip: reports/TestSuite_RD-12_acceptance.zip
    ```

!!! warning "If it fails"
    - **`check` says GAPS**: it names each case whose expected result cannot fail ("works", "as expected") and each
      criterion without a positive or a negative case. Fix the cases, not the check.
    - **A script fails**: triage it as a product bug, a page that changed, the environment, or a test fault, before
      changing anything; never edit an expectation just to turn a run green.
    - **A case shows "not run" in the package**: no test title started with its id. The id is how a result finds its case.

## Pages and screens

For anything with a screen, `ui_probe` reads the page first and the locators come from what it returns; `ui_run` runs
a scenario and leaves `tests/ui/results/<name>/evidence.html` with a screenshot per step and a video. `web_audit`
checks speed, weight and the basics; `design_review` checks contrast, focus, labels and targets; then a fifteen-minute
manual pass, recorded with a name and a date. Never "accessible" on an automated pass alone.
