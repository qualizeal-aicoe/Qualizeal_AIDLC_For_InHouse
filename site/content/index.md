# QualiZeal AI-DLC Studio

How the QualiZeal AI Center of Excellence builds with Claude Code, in one install: tested starters for the stacks our
projects use, lanes that carry a piece of work from a decision to a reviewed pull request, and a harness that keeps
prompts, keys and pricing where they belong. AI-DLC is the AI-Driven Development Life Cycle.

<div class="hero" markdown="1">

**New here?** Paste one line into Claude Code, or into the Claude app with code execution on, and Claude sets the
Studio up for you:

> Set up the QualiZeal AI-DLC Studio from https://github.com/qualizeal-aicoe/Qualizeal_AIDLC_For_InHouse for me.

No GPU, no Docker and no administrator rights. About fifteen minutes, most of it downloads.

<div class="go"><a class="btn primary" href="getting-started/quickstart.html">Quickstart: 15 minutes</a><a class="btn" href="getting-started/learning-path.html">Learn at your own pace</a><a class="btn" href="playbooks/fullstack-demo.html">Watch a full-stack demo</a><a class="btn" href="reference/commands.html">Every command</a></div>

</div>

## AI-DLC in two minutes

<!-- video: aidlc-overview | AI-DLC in two minutes, from QE Conclave 2026: why delivery needs it, agents at every stage with a person deciding at each gate, and how QualiZeal brings it to clients on Claude and on Kiro -->

An animation, drawn to explain the idea. To learn the Studio itself, phase by phase, with something to do in each and a
check that says you are done: [Learn at your own pace](getting-started/learning-path.md).

## Pick your path

<div class="cards">
<a class="card" href="playbooks/agent-from-starter.html"><i>AI engineer</i><b>Build an agent</b><span>Start from a tested starter: LangGraph, OpenAI Agents, Claude Agent SDK, CrewAI with A2A, Strands, .NET or Go, with approvals, limits, traces and a gold set from day one.</span></a>
<a class="card" href="playbooks/knowledge-assistant.html"><i>GenAI engineer</i><b>Answer from documents</b><span>A RAG assistant that cites the section it used, refuses what the asker may not read, and gates every change on golden questions.</span></a>
<a class="card" href="playbooks/story-to-pr.html"><i>Developer</i><b>Deliver a Jira story</b><span>From the story to a reviewed pull request through the AWS AI-DLC stages, with the evidence kept on your computer.</span></a>
<a class="card" href="playbooks/test-lifecycle.html"><i>Tester</i><b>Design and run tests</b><span>Cases designed from the story with named techniques, traced, approved, written back to Jira or Azure DevOps, run with evidence.</span></a>
<a class="card" href="playbooks/architecture.html"><i>Architect</i><b>Decide, then draw</b><span>Requirements with numbers, options scored against a no-agent baseline, spikes, diagrams at three levels, an independent review and a gate.</span></a>
<a class="card" href="playbooks/bid.html"><i>Presales</i><b>Bid and demo</b><span>Proposal decks, RFP answers, a SOW and pricing where rates and margin never reach the client; prospect demos in days.</span></a>
<a class="card" href="playbooks/office.html"><i>Delivery lead</i><b>Plans and status</b><span>Status mail, minutes, workbooks and decks, each shaped for the person who reads it.</span></a>
<a class="card" href="playbooks/live-session.html"><i>Presenter</i><b>Run a live session</b><span>The 75-minute plan: laptops ready five days before, the demo step by step, and the fallback when a laptop will not cooperate.</span></a>
</div>

## What you get

<div class="cards two">
<a class="card" href="reference/starters.html"><b>14 starters</b><span>Each runs on day one and already has what teams skip: a person approves side effects, limits in one file, traces, an offline stub model, a gold set, CI, a container and a runbook.</span></a>
<a class="card" href="reference/lanes.html"><b>16 lanes</b><span>From architecture and specs to delivery, testing, demos, bids and office work. <code>/qz-aidlc:qz</code> picks the lane from what you ask.</span></a>
<a class="card" href="reference/harness.html"><b>A harness around it all</b><span>A guard on every tool call, writes made once, an audit chain, a run ledger, report cards, and decisions the team made that agents respect.</span></a>
<a class="card" href="governance/standards.html"><b>Eight standards, checked</b><span>Six guardrails, the EU AI Act record, open source first, cost levers, the solution shape, go-live readiness, evals at three levels and mapped controls: one scorecard.</span></a>
</div>

## What it will not do

- **Merge.** Agents open pull requests; a person merges. Writes to Jira, Confluence, GitHub and Azure DevOps wait for
  your yes.
- **Hold your keys in a conversation.** Keys go into your system's keychain or an environment variable, never into a
  chat or a file the Studio writes.
- **Show internal rates to a client.** Cost, pay rates and margin stay in `.qz/internal/`, and client documents are
  checked for them before they leave.
- **Claim more than was run.** Every starter says what was checked before you got it, and every release lists what
  was run and what was not. [What was run, and what was not](governance/evidence.md) is in this guide.

## New in 1.14.1

- **A real run to watch.** Four videos follow one run from a Jira epic to a tested pull request, taken from the real
  pages: the chat, Jira, GitHub and the pipeline. [The videos](videos.md).
- **Both RAG kits pass their first CI run on Windows.** The real run found a test that wrote a hidden character in
  Windows' default encoding, and an MCP server that answered in it. [Starters](reference/starters.md).
- **Two checks that could fail by chance no longer do**, and 1.14.0's notes now say what turned out to be true: it is
  the first signed release. [What was run, and what was not](governance/evidence.md).

## In 1.14.0

- **Proof of what was approved.** Each gate approval records a receipt with the SHA-256 of every file it covers,
  committed with the work; `qz attest` says, for each file a commit changed, whether the bytes that landed are bytes a
  person approved. [Workflow profiles, gates and sensors](reference/workflows.md).
- **Signed releases.** Each release carries its zips' SHA-256 list and GitHub's signed build provenance for each zip.
  [The comparison](governance/comparison.md).

## In 1.13.0

- **Stages and gates that fit the work.** Ten workflow profiles, from express to enterprise, picked from the request
  and shown before the first stage; a held gate stops the next stage until a person approves it, and `qz trace`
  follows each acceptance criterion to its design, code, test, gold case and control.
  [Workflow profiles, gates and sensors](reference/workflows.md).
- **Production failures become regression tests.** Each failed or ungrounded run becomes a masked candidate gold case,
  and joins the gold set with a person's yes. [Evals](governance/evals.md).
- **AWS AI-DLC kept current, and compared row by row.** The Deliver lane's engine is pinned to AWS's latest release
  (2.11.5) and checked weekly; 22 capabilities compared, each claim proved, where AWS is ahead said plainly.
  [The comparison](governance/comparison.md).

## In 1.12.0

- **The Studio in Cursor, Codex, GitHub Copilot, opencode and Kiro.** `qz harness install <tool>` puts its rules, a
  command per lane, its agents, the guard as that tool's hooks and its MCP server into a project; `qz harness doctor`
  runs each tool's hook the way the tool will, and a table says what each tool enforces and what is only advice.
  [What each tool can do](reference/other-tools.md).
- **The Studio measured against plain Claude Code.** The same four tasks with and without it, scored by hidden tests
  and planted problems, every number published, the Studio's worse ones first. [The benchmark](governance/with-without.md).

## In 1.11.0

- **A chat page for agents.** The Refund Desk on CopilotKit: the agents that worked on each request, what waits, and
  an approval card that only an approver who did not ask can answer, once; replies shown as text.
  [See it](playbooks/fullstack-demo.md).
- **LlamaIndex, Agno and DSPy, measured first.** LlamaIndex in the hybrid kit as an option (41 of 43, the same as
  the kit's own search); the `agno-py` starter; `qz eval tune`, where DSPy proposes a prompt and the gold set decides.
  [Evals](playbooks/evals.md).

## In 1.10.0

- **Mobile apps, and the agents that build and test them.** `qz build mobile` makes the Refund Desk on a phone in
  React Native, in Kotlin with Java, or in Swift with Objective-C, each with the same story's ten cases and a test for
  every one. `qz-mobile-developer` builds; `qz-mobile-tester` automates the cases; `qz mobile check` keeps keys and
  model SDKs out of the app. [Walk through it](playbooks/mobile.md).

## In 1.9.0

- **A crew of agents other teams' agents can call.** The `crewai-a2a` starter: a CrewAI planner and two workers, each
  with its own tools and limits in code, each served over A2A with a caller token and a separate approver token.
  [Walk through it](playbooks/agent-from-starter.md).
- **n8n and Dify.** Every agent starter has an n8n workflow and a Dify tool that pass on who is asking and never
  approve; the hybrid kit answers as Dify's external knowledge. [How](playbooks/workflow-builders.md).
- **Evals that know who did what.** `agent_sequence`, and the agent on every tool check, so a refund made by the wrong
  agent fails; a config can send only the cases a workflow should carry. [Evals](playbooks/evals.md).
- **A full-stack demo, with its tests.** The Refund Desk from one command: the crew as a backend, a support console,
  a story's 11 test cases with their Playwright scripts that run on their own, CI, and a GitHub Pages site with the
  console and the latest evidence. [Run it](playbooks/fullstack-demo.md).
- **This guide**, with both demos recorded as they ran with 1.9.0. [Videos](videos.md).
- **A learning path.** Six phases from the idea to complex delivery work, each with something to watch, something to
  do and a check that says you are done. [Learn at your own pace](getting-started/learning-path.md).

Everything else is in [Releases and what is next](releases.md).

## About this guide

Pages such as [Every command](reference/commands.md), [Evals as a mandate](governance/evals.md) and
[Go-live readiness](governance/go-live.md) take their text from the Studio's own documents when the guide is built,
so the guide and the repository say the same thing. The build fails on a broken link, a missing video, anything loaded
from another server, or a name from another engagement. The commands and outputs in the playbooks were run with the
release named at the top of each page; the recordings are made from real output, never mock-ups. The two-minute
overview is the one animation, and says so.
