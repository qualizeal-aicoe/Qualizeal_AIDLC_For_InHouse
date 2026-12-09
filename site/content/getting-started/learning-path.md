# Learn at your own pace

Six phases take you from the idea to the hardest work the Studio does: an agent held to its evals, a story carried to
a reviewed pull request with its tests, an architecture that is checked, a knowledge assistant, a full stack and a
whole solution. Each phase says what you will be able to do, what to watch and read, what to do on your own laptop,
and how you know you are done. If you can already pass a phase's check, skip it.

| Phase | You will | Time |
|---|---|---|
| [1. The idea](#1-the-idea) | Say what AI-DLC changes, and how the Studio is put together | 15 minutes |
| [2. Set up and a first run](#2-set-up-and-a-first-run) | Install the Studio and finish a first piece of work | 30 minutes |
| [3. An agent, held to its evals](#3-an-agent-held-to-its-evals) | Build an agent from a starter, and see its gate stop a change that breaks it | Half a day |
| [4. A story to a pull request](#4-a-story-to-a-pull-request) | Carry a Jira story through the gates to a reviewed pull request, with its tests | A day |
| [5. Complex work](#5-complex-work) | Decide an architecture, then build a knowledge assistant, a full stack or a whole solution | Two to three days |
| [6. Govern, share, go live](#6-govern-share-go-live) | Hold the work to the standards, work as a team, and take a project through go-live | As the project needs |

The times are for an engineer who is new to the Studio. Phase 3 runs on the starter's offline stub model, so its
tests and gold set need no key.

## 1. The idea

**You will** be able to say what AI-DLC, the AI-Driven Development Life Cycle, changes, and how the Studio is put
together.

<!-- video: aidlc-overview | AI-DLC in two minutes, from QE Conclave 2026: why delivery needs it, agents at every stage with a person deciding at each gate, and how QualiZeal brings it to clients on Claude and on Kiro -->

- **Watch** the overview above. It is an animation, drawn to explain the idea; the [recordings](../videos.md) show the
  Studio itself.
- **Read** [How the Studio works](concepts.md): lanes, stages and the conductor; starters and kits; the guard; the
  evidence a run leaves.

!!! success "You are done when"
    You can say in a sentence each what a lane, a stage's gate, the guard and a report card are, and why an agent
    opens a pull request but never merges one.

## 2. Set up and a first run

**You will** have the Studio on your laptop and a first piece of work finished.

- **Do** the [Quickstart](quickstart.md): paste the one-line setup into Claude Code, or clone the repository and run
  the bootstrap; restart Claude Code and run `/qz-aidlc:qz-setup`; then type `/qz-aidlc:qz` and one line about
  something you want built.
- **Read** [Your first day](first-day.md): the shape of a run, when Claude asks for your yes, and three common days.

!!! success "You are done when"
    The doctor's last line reads `Result: ready for a live session`. Your first `/qz-aidlc:qz` printed one routing
    line (the lane, the model and what is in hand) before the answer, and `/qz-aidlc:qz-report` shows the run's
    report card.

## 3. An agent, held to its evals

**You will** build an agent from a tested starter, run its tests and its gold set, answer a refund that waits for a
person, and watch the gate stop a change that breaks a gold case.

- **Watch** [the Refund Desk](../videos.md): the crew starter, from one command to an approved refund.
- **Do** the walkthrough in [An agent from a starter](../playbooks/agent-from-starter.md): `/qz-aidlc:qz-build
  crewai-a2a`; its tests (`uv run -m pytest -q tests`) and its gold set; ask it three things; answer the refund that
  waits, from another process; check the standards.
- **Then** [Evaluate an agent](../playbooks/evals.md): keep a baseline, change what a tool returns, and compare the
  new run with the baseline.

!!! success "You are done when"
    The tests pass, the gold set reads `PASS: 32/32` and the standards read `8 OF 8 STANDARDS MET`. Your change
    flipped a gold case, and `eval [compare, <baseline>, <new>]` failed on it until the code and the case agreed
    again.

## 4. A story to a pull request

**You will** carry a Jira story through the AI-DLC gates to a reviewed pull request, then design, run and package its
tests.

- **Before you start**, go through the checklist in [A Jira story to a pull request](../playbooks/story-to-pr.md):
  the doctor for the lane, the AWS AI-DLC engine, Jira signed in, and a repository you can push a branch to. A small
  story on a practice repository is the right first one.
- **Do** `/qz-aidlc:qz-deliver <story key>`. You approve scope, requirements and design at the gates; the lane builds
  one thin slice at a time behind a failing test, proves the change, and asks before it pushes or opens the pull
  request.
- **Do** [Testing, from story to evidence](../playbooks/test-lifecycle.md) on the same story:
  `/qz-aidlc:qz-test <story key>`. The cases are designed with named techniques, checked, traced and approved, then
  run against the build and packaged with their evidence.
- **Read** [Workflow profiles, gates and sensors](../reference/workflows.md): which stages each kind of work runs and
  how deep, which gates hold, and the receipt each approval leaves.

!!! success "You are done when"
    `docs/<KEY>/` holds the story, the requirements, the design, the test design and `pull-request.md`; `qz standards`
    met all eight; the test design reads `READY` and the suite `PASS` with every criterion covered. `qz attest` says
    each file the commit changed was approved as it landed. Nothing reached Jira or GitHub without your yes, and you
    merged the pull request yourself.

## 5. Complex work

**You will** use the Studio where the work is hardest. Take the parts your project needs, in any order; each playbook
has the commands to type and what you should see.

| The work | Start with | You are done when |
|---|---|---|
| Decide an architecture | [An architecture that is checked](../playbooks/architecture.md): `/qz-aidlc:qz-architect <the problem>` | Every requirement has a number, the options are scored against doing it without an agent, the spikes met the pass marks set before they ran, and the independent review and the gate passed |
| Answer from documents | [A knowledge assistant](../playbooks/knowledge-assistant.md): `/qz-aidlc:qz-rag adapt hybrid ./handbook` | `uv run -m arag eval --gate` and `uv run -m arag compare --gate` pass on your golden questions, and an answer cites the section it used |
| A full stack, with its tests | [A full-stack demo, with its tests](../playbooks/fullstack-demo.md) | The acceptance suite reads `PASS` with every step evidenced, and the site and its console work in a browser |
| A mobile app, with its tests | [A mobile app, with its tests](../playbooks/mobile.md): React Native, Android or iOS over the same desk | Each platform's tests cover story RD-14's ten cases, and the package reads `Test suite PASS: 10/10` |
| Build in front of people | [Build RAG live, story by story](../playbooks/vectorless-live-build.md) | Each stage's own tests pass, and `uv run -m vrag eval --gate` passes on the golden questions |
| A whole solution, on the client's cloud | [A whole solution, and the cloud](../playbooks/solution-and-cloud.md): `qz build solution <agent starter> <folder>` | The solution's workflow passes its evaluation gates, and `qz cloud add <cloud>` writes plans that `tofu test` checks with no cloud account |
| Workflow tools in front of an agent | [n8n and Dify](../playbooks/workflow-builders.md) | The safety and approval cases pass through the workflow as they do when the agent is called directly |

## 6. Govern, share, go live

**You will** hold the work to the QualiZeal standards, work with others on one repository, and take a project through
go-live.

- **Read** [The QualiZeal standards](../governance/standards.md), [Prompts, keys and pricing](../governance/safety.md),
  [Evals as a mandate](../governance/evals.md) and [What was run, and what was not](../governance/evidence.md).
  For "why this, and not plain Claude Code or AWS AI-DLC": [With and without the
  Studio](../governance/with-without.md) and [The Studio and AWS AI-DLC](../governance/comparison.md).
- **Do** [Work as a team](../playbooks/team.md): post to the board with `qz board`, and say "record that as a team
  decision" in any lane.
- **Do** [Go-live readiness](../governance/go-live.md) on your project: `python3 .claude/qz/scripts/qz.py golive`.

!!! success "You are done when"
    `qz standards` meets all eight; a team decision is recorded, and a change against it waits for a person; the
    go-live table names who signs each of the nine gates, and `qz golive --gate` refuses the release until each one
    is signed.

## Alongside: bids, demos and delivery

For the work around a project rather than in it: [A prospect demo](../playbooks/prospect-demo.md),
[A proposal and its pricing](../playbooks/bid.md), [Decks, plans and status](../playbooks/office.md) and
[Run a live session](../playbooks/live-session.md). When a client's team works in Cursor, Codex, GitHub Copilot,
opencode or Kiro: [The Studio in other tools](../reference/other-tools.md).

## When you are stuck

[When something goes wrong](../reference/troubleshooting.md) has the common causes and their fixes,
[Questions people ask](../reference/faq.md) the questions that come up in sessions, and the
[Glossary](../reference/glossary.md) every term. When the doctor will not pass, send its `doctor-report.json` to the
AI Center of Excellence.
