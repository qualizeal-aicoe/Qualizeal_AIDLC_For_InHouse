# A Jira story to a pull request

The Deliver lane takes a Jira story to a reviewed pull request through the AWS AI-DLC workflow, with QualiZeal's
conventions on top. Reading needs no approval; every write waits for your yes; agents never merge. Everything the
lane produces (the story as read, the design, the test evidence, the code-impact report, the pull request text) is
kept in the project folder on your computer.

## Before you start

- [ ] The doctor passes: `/qz-aidlc:qz-setup doctor`. It names what is missing for this lane.
- [ ] The AWS AI-DLC engine is installed. The doctor shows `AWS AI-DLC engine (aidlc) for the Deliver lane`; when it
      says not installed, `/qz-aidlc:qz-setup engine` installs it.
- [ ] Jira is reachable: in Claude Code, `/mcp` and sign in to Atlassian once.
- [ ] You know the target repository, and you can push a branch to it.

## Run it

```text
/qz-aidlc:qz-deliver NW-214
```

<div class="steps" markdown="1">

### Intake

The lane reads the story with the Atlassian connector: summary, description, acceptance criteria, links and comments.
If a key fact is missing (acceptance criteria, the target repository, the environments) it asks before planning. It
finds or creates the project, starts a run with the story key, and files `story.md` so the work reproduces offline.

### The code and what the team already decided

The repository is cloned into the project's `code` folder and `code_graph` builds its graph. The Knowledge Fabric is
searched for the client's standards, API rules and earlier decisions; `code_explore` explains how the affected area
works today, before any file is read in full.

### The AI-DLC gates

`/aidlc` runs with the story as the intent. You approve scope, requirements and design at the AI-DLC gates; each
approved document is filed under `docs/<KEY>/` and `architecture/<KEY>/`.

### Build, test first

One thin slice at a time behind a failing test, on a branch named `<KEY>-<short-slug>` (never master). Before a
function others call is changed, `code_graph [impact, <name>]` lists its callers, and they are read. Commits read
`<type>: <KEY> <description>`; the guard returns a misfit with the fix. Two fix attempts per failing check, then the
lane stops and shows you; a check that cannot run is reported as UNVERIFIED, with why. When the story changes a
screen, a UI scenario is added for each acceptance criterion a user can see, run in a browser, and the page reviewed.

### Prove the change

`code_graph [pr, …]` writes `code-impact.md`: the changed symbols with risk, callers and tests, and the merge danger.
A changed symbol with no test gets one, or a sentence saying why not. `decisions [check]` holds the branch against
the team's decisions. `qz standards` must meet all eight. Then a review, must-fix first.

### Seal, then the merge request

Each approved artefact is sealed. The pull request's title is the squash commit; `ship_check` suggests its type,
which decides the release. Its body says what changed, why, how it was tested, the code impact and where the
evidence is. **Pushing and opening it each wait for your yes** on the exact repository, branch and text. Jira moves
and comments ask first.

### You merge

A person squash-merges. Semantic-release tags the release: dev0 deploys on its own, qa0 and prod0 go through change
requests, and prod0 also needs `qz golive --gate`, the nine go-live gates each signed by a named person.

</div>

!!! success "What you should see"
    In the project folder: `docs/NW-214/` with the story, requirements, design, test design and `pull-request.md`;
    `architecture/NW-214/`; the test evidence; `code-impact.md`; the report card. Every one is a click from the
    project's `index.html`. On GitHub: one branch, small commits that each name the story, and one pull request that
    you have not merged yet.

!!! warning "If it stops"
    - **"stack unconfirmed" or no engine**: the doctor says what to install; `/qz-aidlc:qz-setup engine`.
    - **A commit refused**: the message names the convention and the fix, for example a missing story key.
    - **A decision conflict**: the commit waits, quoting who decided and why. Change the code, or, if the team
      agrees, put `Overrides <id>: <why>` in the commit message so the change goes through on record.
    - **A check that cannot run** (no database, no network to a service): the lane says UNVERIFIED and why. It never
      reports a test as passed that did not run.
    - **The session ran long**: start a new session in the same folder and type the same command. The hand-off note
      carries the lane, the stage and what waits.

## Tips

- Read `code-impact.md` before saying yes to the pull request: it is the one-page answer to "what can this break".
- Answer approvals in a word. A paragraph of reasoning is re-read on every later turn.
- The same story's test cases can be designed in parallel by a tester: [Testing, from story to evidence](test-lifecycle.md).
