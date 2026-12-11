<section class="xhero">
<div class="xhero-copy">
<h1 id="top">Claude does the work.<br>You make the decisions.</h1>
<p class="lead">The QualiZeal AI-DLC Studio takes a piece of work from a Jira story to a tested pull request, inside Claude. Agents work at every stage. A person decides at every gate. AI-DLC is the AI-Driven Development Life Cycle.</p>
<div class="go"><a class="btn primary" href="#setup">Set it up in three steps</a><a class="btn" href="#watch">Watch a real run</a><a class="btn" href="#download">Download</a></div>
<p class="fine">No GPU, no Docker, no administrator rights. About fifteen minutes, most of it downloads.</p>
</div>
<div class="run" data-run data-label="A real run, 10 December 2026">
<p class="run-name">A real run, 10 December 2026: a Jira epic to a tested pull request. You are the person at the gates.</p>
<ol class="run-steps">
<li data-kind="agent" data-facts="1 message|9 stories read from Jira"><b>The ask</b> <span>One message asks for the handbook chatbot, from its Jira epic to a tested pull request. Claude reads the epic and its stories from Jira.</span></li>
<li data-kind="agent" data-facts="5 reviewers|43 findings|39 fixed|2 declined"><b>Design</b> <span>Claude writes the design. Five reviewers that never saw the chat read it and raise 43 findings. 39 are fixed and 2 are declined.</span></li>
<li data-kind="gate" data-do="Approve the design"><b>Gate 1: the design</b> <span>Two findings are left for a person, and so is the design itself. Claude has stopped. Nothing goes on until you answer.</span></li>
<li data-kind="agent" data-facts="8 stages|40 of 40 golden questions|0 safety violations"><b>Build</b> <span>Eight stages, each written to its tests. The golden questions run on every change: 40 of 40 pass, with no safety violation.</span></li>
<li data-kind="agent" data-facts="7 cases designed|2 gaps found|9 cases"><b>Test design</b> <span>Seven acceptance cases are designed from the stories. The review finds two gaps, so two more cases are written.</span></li>
<li data-kind="gate" data-do="Approve the test cases"><b>Gate 2: the test cases</b> <span>These nine cases will be automated and run on the real chat page. Are they the right cases?</span></li>
<li data-kind="agent" data-facts="9 of 9 cases pass|20 of 20 steps with evidence"><b>Test run</b> <span>Playwright runs all nine on the real chat page. Every case passes, and every step keeps its evidence.</span></li>
<li data-kind="gate" data-do="Post the results to Jira"><b>Gate 3: the record</b> <span>Nothing is written to Jira until a person agrees. A comment is ready for each story.</span></li>
<li data-kind="agent" data-facts="1 pull request|5 checks green|85 tests passed, 1 skipped"><b>Pull request</b> <span>Claude opens one pull request. Five checks run on GitHub, on Linux and on Windows, and all are green.</span></li>
<li data-kind="gate" data-do="Merge it yourself"><b>The merge</b> <span>Agents open pull requests. A person merges them. This one is ready.</span></li>
</ol>
<p class="run-end">Four decisions were yours. Everything else was Claude's, and all of it is on record.</p>
</div>
</section>

<nav class="tabs" aria-label="On this page"><a href="#understand">Understand</a><a href="#setup">Set up</a><a href="#use">Use</a><a href="#watch">Watch</a><a href="#a-real-run-step-by-step">A real run</a><a href="#download">Download</a><button type="button" data-ask="">Ask the assistant</button></nav>

## Understand it in ninety seconds {#understand}

Press **Play**. The picture builds one step at a time, with the line that explains it underneath.

<!-- include: site/content/getting-started/classes.md#Lesson 1: what AI-DLC is -->

<div class="cards trio">
<a class="card" href="getting-started/classes.html#lesson-2-how-it-works"><i>Lesson 2</i><b>How it works</b><span>One message, a lane, stages, gates, a guard, and a record of all of it.</span></a>
<a class="card" href="getting-started/classes.html#lesson-3-why-it-matters"><i>Lesson 3</i><b>Why it matters</b><span>The step between trying AI and running delivery on it.</span></a>
<a class="card" href="#watch"><i>Video · 1:57</i><b>AI-DLC in two minutes</b><span>The overview from QE Conclave 2026, with narration.</span></a>
</div>

## Set it up in three steps {#setup}

You need a laptop (Windows 10 or 11, macOS, or Linux), a network that reaches github.com, and the Claude account you
use for work.

<div class="steps" markdown="1">

### Put the Studio into Claude

Pick the way that suits you. All three end in the same place.

=== "Let Claude do it"

    The shortest way. Paste this one line into Claude Code, or into the Claude app with code execution on:

    ```text
    Set up the QualiZeal AI-DLC Studio from https://github.com/qualizeal-aicoe/Qualizeal_AIDLC_For_InHouse for me.
    ```

    Claude installs what is missing into your user folder, runs the check, and asks what you want to build first.
    It leaves you only what only you can do: restarting Claude Code once.

=== "In the Claude app"

    1. Open **Customize**, then **Plugins**, then **Add marketplace**.
    2. Enter `qualizeal-aicoe/Qualizeal_AIDLC_For_InHouse` and add it.
    3. Install **qz-aidlc**, then **qz-console**. They load in every new chat on your account, phone included.

    No marketplace on your plan? Take the two zips from [Download](#download) and use **Customize**, **Plugins**,
    **Add**, **Upload plugin** instead.

=== "On a laptop, by hand"

    Open a terminal and run three lines. On Windows, in PowerShell:

    ```powershell
    git clone https://github.com/qualizeal-aicoe/Qualizeal_AIDLC_For_InHouse.git
    cd Qualizeal_AIDLC_For_InHouse
    setup\bootstrap.cmd
    ```

    On macOS or Linux the last line is `sh setup/bootstrap.sh`. The bootstrap installs Claude Code, uv and Python
    when they are missing, adds the Studio, and runs the check. [Each line explained](getting-started/quickstart.md).

### Check that it is ready

The Studio has a doctor. It checks everything a run needs and prints one line for each.

!!! success "What you should see"
    The last line reads `Result: ready for a live session`. If a line says FAIL, the fix is printed right under it:
    do the fix and run the check again. [When something goes wrong](reference/troubleshooting.md).

<figure class="shot" markdown="1">
![The check run in a terminal: one line for each thing it checks, then the result](media/setup-2-check.jpg)
<figcaption>A real check of 1.15.0, run on a cloud machine. Line 1 is the QualiZeal account check: a personal account
fails here. The two warnings are that machine's own (its network proxy and a small disk); any warning on yours comes
with its fix.</figcaption>
</figure>

!!! warning "QualiZeal accounts only"
    The Studio works with your QualiZeal accounts and nothing else. If Claude or git is signed in with a personal
    address, such as Gmail, setup stops at its first step and the check fails, with the fix printed underneath.

Then start Claude Code again and type this once. It asks which plan you are on and creates your projects folder.

```text
/qz-setup
```

### Start your first piece of work

Type `/qz` and say what you want in one line. It picks the right way of working and starts.

```text
/qz a refund assistant for our support team that waits for a person before it pays
```

!!! success "What you should see"
    One line says which lane and agent fit and what is in hand. Then the work starts. Each time Claude reaches a
    gate it stops and asks; answer in a word. Your results are filed in the project folder as they are made.

</div>

<p class="after"><button type="button" class="btn" data-ask="Something went wrong during setup">Stuck? Ask the assistant</button><a class="btn" href="getting-started/install.html">Install, in depth</a></p>

## What to use, and when {#use}

Not sure which command? Use `/qz` and describe the job. For the common jobs, this is what to type and what
comes back.

| When you want to | Type this in Claude | What comes back |
|---|---|---|
| Start, without choosing a command | `/qz` and one line about the job | The lane it picked, then the first stage |
| Take a Jira story to a pull request | `/qz-deliver AICOE-118` | A design to approve, tested code, a pull request. [Playbook](playbooks/story-to-pr.md) |
| Design and run tests for a story | `/qz-test RD-12` | Cases to approve, Playwright scripts, evidence for every step. [Playbook](playbooks/test-lifecycle.md) |
| Build an agent from a tested starter | `/qz-build langgraph` | A project that runs on day one, with approvals, limits and tests. [Playbook](playbooks/agent-from-starter.md) |
| Answer questions from documents | `/qz-rag adapt hybrid ./handbook` | An assistant that cites its source and refuses what it must. [Playbook](playbooks/knowledge-assistant.md) |
| Decide an architecture | `/qz-architect` and the problem | Requirements with numbers, scored options, diagrams, a review. [Playbook](playbooks/architecture.md) |
| Prepare a proposal or answer an RFP | `/qz-bid` and the prospect | A deck, answers, a statement of work, pricing kept internal. [Playbook](playbooks/bid.md) |
| Make a SOW from the RFP response and the deck | `/qz-sow`, or "make a SOW" in the Claude app | Every input checked first, everything missing asked in one message, then one checked build and a [legal screen](playbooks/legal.md). [Playbook](playbooks/sow.md) |
| Make a pitch, status or architecture deck | `/qz-office` and what you need | A deck on the QualiZeal template, in Claude Code or the Claude app. [Playbook](playbooks/office.md) |
| Write a status mail or minutes | `/qz-office` and what you need | A draft shaped for its reader, saved, never sent. [Playbook](playbooks/office.md) |
| Start each working day with a plan (optional) | `/qz-day on` | At 10:00, 11:00 or your own time: meetings and what is waiting on you, from your QualiZeal mail and Teams. Read-only; `off` stops it. [Playbook](playbooks/your-day.md) |
| See what a run did | `/qz-report` | The report card: stages, approvals, tokens, what was skipped |
| See every command | `/qz-help` | The full list. [Every command](reference/commands.md) |

**A normal day, in order**

1. **Start.** Type `/qz` and the job in one line.
2. **Answer.** Claude asks what it cannot know. Answer in a word or a sentence.
3. **Decide at each gate.** Claude stops and shows what it has. Approve it, or say what to change.
4. **Read the report.** `/qz-report` shows what ran, what waited and what was skipped.
5. **Merge.** Claude opens the pull request. You read it and merge it yourself.

## Watch {#watch}

One real run in four parts, narrated, then how the Studio releases itself. Every video has captions.

<!-- gallery
aidlc-overview | AI-DLC in two minutes | The idea, as an animation, from QE Conclave 2026
class-what-is-aidlc | Lesson 1 · What AI-DLC is | Agents do the work of each stage; a person decides at each gate
class-how-it-works | Lesson 2 · How it works | One message, a lane, stages, gates, a guard and a record
class-why-it-matters | Lesson 3 · Why it matters | The step between trying AI and running delivery on it
real-run-design | 1 · From a Jira story to an approved design | The whole job in one message, five reviewers, 43 findings, the first gate
real-run-build | 2 · The build, the gate and the pull request | Eight stages, 40 of 40 golden questions, a Windows failure found and fixed
real-run-tests | 3 · Test cases to Playwright evidence | Seven cases, two gaps, the second gate, nine cases run on the real page
real-run-record | 4 · The record in Jira, GitHub and CI | Nothing posted until a person agrees, and the merge left to a person
studio-release | How the Studio releases itself | A release's checks, its signed zips, and a failure traced to its cause
sow-in-one-ask | A SOW in one ask | Two files in, one message of questions, a checked SOW and its legal screen
-->

The four parts are made from pictures of the real pages of that run: the chat in Claude, Jira and GitHub. What each
one shows, and how they were made, is on [the videos page](videos.md).

## A real run, step by step

The same run in six pictures, taken from the real pages. The coral outline and the number show where to look.

<div class="shots" data-shots>
<figure class="shot"><img src="media/run-1-ask.jpg" alt="The chat in Claude, with the first message outlined" width="1500" height="816" loading="lazy"><figcaption><b>1 · Say the whole job in one message.</b> No commands to learn first. The message names the Jira epic and what done looks like.</figcaption></figure>
<figure class="shot"><img src="media/run-2-story.jpg" alt="A Jira story, with its acceptance criteria outlined" width="1500" height="788" loading="lazy"><figcaption><b>2 · Claude reads the story from Jira.</b> It works from the acceptance criteria that are already there, so nothing is typed twice.</figcaption></figure>
<figure class="shot"><img src="media/run-3-gate.jpg" alt="A question card in the chat, outlined" width="1500" height="816" loading="lazy"><figcaption><b>3 · At a gate, Claude asks and a person answers.</b> The card shows what was done and what is being decided. The answer is recorded word for word.</figcaption></figure>
<figure class="shot"><img src="media/run-4-tests.jpg" alt="The second question card, about the test cases, outlined" width="1500" height="816" loading="lazy"><figcaption><b>4 · A second gate, for the test cases.</b> The cases are approved before any script is written, so the tests check what the story asked for.</figcaption></figure>
<figure class="shot"><img src="media/run-5-checks.jpg" alt="GitHub, with five green checks outlined" width="1500" height="788" loading="lazy"><figcaption><b>5 · Five checks on every push, all green.</b> The same tests run on GitHub, on Linux and on Windows, with the evidence kept as a build artifact.</figcaption></figure>
<figure class="shot"><img src="media/run-6-merge.jpg" alt="The pull request on GitHub, with the merge box outlined" width="1500" height="788" loading="lazy"><figcaption><b>6 · All checks passed, and the merge is left to a person.</b> Claude opens the pull request and stops there.</figcaption></figure>
</div>

The numbers of that run, each from its own record: 43 review findings, of which 39 were fixed, 2 declined and 2
decided by a person; 40 of 40 golden questions with no safety violation; 85 tests passed and 1 skipped on GitHub; 9 of
9 acceptance cases, with 20 of 20 steps evidenced. People's names and photos are blurred in the pictures.

## Download {#download}

Everything is in two zips, version {{version}}. You do not need to look through GitHub for them.

<div class="get">
<a class="btn primary" href="release:aidlc">Download the Studio (zip)</a>
<a class="btn" href="release:console">Download the console (zip)</a>
<a class="btn" href="release:source">The whole repository (zip)</a>
</div>

- **The Studio** is the plugin: 16 lanes, 14 starters, the agents, the guard and the doctor.
- **The console** draws a run beside the chat: its lane, its stage, its gates and its token use.
- **To use them in the Claude app:** Customize, Plugins, Add, Upload plugin. Upload the Studio first, then the console.
- **On a laptop with Claude Code** you do not need the zips: [step 1](#setup) fetches everything.

Each release is signed. [The SHA-256 list](release:sums) lets you check a zip you downloaded, and
[the release's own page](release:page) has the build provenance.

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
<a class="card" href="reference/lanes.html"><b>16 lanes</b><span>From architecture and specs to delivery, testing, demos, bids and office work. <code>/qz</code> picks the lane from what you ask.</span></a>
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

## New in 1.17.0

- **The assistant answers like a mentor.** Ask it what you would ask a colleague: what the phases are, what to do
  first, how a tester writes cases before the build, how to link Azure DevOps, what an error means. Each answer is
  short, says what to type and links the pages behind it; "tell me more" opens them.
- **Anything it cannot answer goes to Claude.** It says so, and a button copies the question as
  `/qz-help ask`, which answers from the Studio's own files and this guide.
- **Lessons with a voice.** The three lessons now speak as their pictures build, and each is a narrated video; so
  is the SOW workflow, run for real on a sample. [AI-DLC in three lessons](getting-started/classes.md).
- **AI as the next project, in every SOW.** One sentence at the end of Out of Scope, sized to the client's budget
  and requirements; the team can reword it or turn it off.
- **1.16.0 brought a SOW in one ask and a legal screen.** [A SOW in one ask](playbooks/sow.md) and
  [the legal screen](playbooks/legal.md).

Every earlier release is in [Releases and what is next](releases.md).

## About this guide

One page to understand the Studio, set it up, use it and download it; the rest of the guide goes deeper. Pages such
as [Every command](reference/commands.md), [Evals as a mandate](governance/evals.md) and
[Go-live readiness](governance/go-live.md) take their text from the Studio's own documents when the guide is built,
so the guide and the repository say the same thing. The build fails on a broken link, a missing video, anything loaded
from another server, or a name from another engagement. The recordings are made from real output, never mock-ups;
the two-minute overview and the three lessons are drawn to explain the idea, and say so.

The assistant at the bottom right answers from this guide alone. It is a search, not an AI model: it finds the part of
the guide that answers a question and shows it, and says so when the guide has no answer. Measured on thirty questions
it had never seen, written after it was finished: it showed a right part of the guide for 23, and declined 15 of 16
questions about other things. So read what it shows, and use the search at the top when it misses.
