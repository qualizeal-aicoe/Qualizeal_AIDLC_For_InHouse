# An agent from a starter

The Build lane starts an agent project from one of the tested starters and keeps the parts teams tend to skip: a
person approves anything with side effects, limits sit in one policy file, every step is traced, an offline stub model
lets the tests run with no key, a gold set gates each change, and CI, a container and a runbook come with it. This
page walks through the CrewAI starter end to end, with what each command printed, then the steps that are the same
for every starter.

<!-- video: refund-desk | The CrewAI starter as a full-stack project, from one command to an approved refund: recorded as it ran with Studio 1.9.0 -->

## Pick the starter

| Your project | Starter |
|---|---|
| A graph of steps with a checkpoint, in Python | `langgraph` |
| OpenAI's Agents SDK, in Python | `openai-agents-py` |
| Agno, in Python, with a paused run kept as Agno's own JSON | `agno-py` |
| Claude as the agent, in Python or TypeScript | `claude-agent-sdk-py`, `claude-agent-sdk-ts` |
| Several agents with their own jobs, which other teams' agents can call | `crewai-a2a` |
| AWS: Strands on Bedrock AgentCore, with Kiro specs | `strands-agentcore` |
| Microsoft Agent Framework, in .NET 10 | `maf-dotnet` |
| Go on the Anthropic API | `go-anthropic` |
| A tool server other agents call, a memory, questions over a database, a command line for agents | `mcp-server-py`, `agent-memory-py`, `text-to-sql`, `cli-harness-py` |
| Answers from documents | `advanced-rag` or `vectorless-rag`: [A knowledge assistant](knowledge-assistant.md) |

If the Architect lane has passed its gate in `arch/`, the Build lane builds what it decided. With no decision it asks
one question, and says that the stack is unconfirmed. [Every starter, and what was checked for each](../reference/starters.md).

## Walkthrough: a crew with A2A

The `crewai-a2a` starter is a small refund desk: a **planner** that sends each request to one of two workers, an
**orders clerk** that looks orders up and reads the documents, and a **refunds clerk** that requests refunds up to
300.00. Each agent has its own tools and limits, enforced in code, and each is also an A2A agent that other teams'
agents can call. Everything below ran on the offline stub, with no key.

<div class="steps" markdown="1">

### Create the project

In Claude Code, `/qz-aidlc:qz-build crewai-a2a`, or from the folder you cloned:

```term
$ qz build new crewai-a2a ../refund-desk --name "Refund Desk"
Created /home/demo/refund-desk (crewai-a2a).
  Engineering kit vendored to .claude/qz/ (153 files) so CI and cloud sessions can run evals and the audit.
  …
  Next:
    - Replace the tool bodies in agent/tools.py with calls to your systems; keep the agent on every call it records.
    - Change the crew in agent/policy.py (AGENTS): each agent's tools, call limit and refund limit. Add a gold case in evals/gold.jsonl for every change, with the agent named on its tool checks.
    - Store result["state"] while a refund waits (it holds the conversation: treat it like one) and call answer() when the person answers.
    - Before the A2A server leaves this machine, set AGENT_A2A_TOKEN for callers and AGENT_A2A_APPROVER_TOKEN for the people who approve, from your secret store; set AGENT_IDENTITY=oidc for the HTTP interface.
```

The line left out is "Checked:", what was run on this starter before you got it. The project's README repeats it.

### Run its tests and its gold set

```term
$ uv sync
$ uv run -m pytest -q tests
98 passed in 33.65s
$ python3 .claude/qz/scripts/qz.py eval run
PASS: 32/32 passed [tool 32/32 · response 30/30 · outcome 32/32] (100.0%, 95% interval 89% to 100%) · p95 4291 ms · mode stub
  NOTE This ran against the scripted stub: it proves the wiring and the checks, not a model. n is small: the 95% interval is wide, so treat the rate as a signal, not a measurement.
```

Each gold case is checked at three levels: the tools (the right one, its arguments, its order, and here **which
agent** made each call), the reply (grounded in what the tools returned), and the outcome (what changed, how it
ended). Eight of the 32 cases are about who did what: a refund made by the orders clerk, or a planner that looked an
order up itself, fails.

### Ask it three things

```term
$ uv run -m agent.app "Where is my order ORD-1001?"
Order ORD-1001 is shipped with DHL.                      planner -> orders · answered
$ uv run -m agent.app "Refund ORD-1002, it arrived damaged"
This needs approval from a person before it can go ahead: issue_refund. It is waiting; nothing has been changed.
                                                         planner -> refunds · awaiting_approval
$ uv run -m agent.app "Refund ORD-1003 please, I was charged twice"
I have not done it: 310.00 is above the refunds clerk's limit of 300.00; a person in finance handles it.
                                                         planner -> refunds · answered
```

Each answer is a JSON result; the reply, the agents in order and the outcome are shown here. The limit is checked in
code, not left to the prompt: the refunds clerk cannot refund 310.00 whatever it is told.

### See who did what, and what waits

```term
$ python3 .claude/qz/scripts/qz.py board crew
Crew log: /home/demo/refund-desk/.agent/crew.jsonl (3 run(s))
  planner         3 run(s)   no tool calls
  orders          1 run(s)   get_order ok 1
  refunds         2 run(s)   get_order ok 2, issue_refund pending 1 refused 1
Waiting for a person (1):
  487cc1e7d9d4  refunds: issue_refund   answer: python -m agent.durable answer 487cc1e7d9d441d9b7af03463320a1db --approve | --decline
Latest runs:
  2026-11-25 19:02  planner -> orders        orders:get_order ok
  2026-11-25 19:02  planner -> refunds       refunds:get_order ok, refunds:issue_refund pending   WAITING
  2026-11-25 19:02  planner -> refunds       refunds:get_order ok, refunds:issue_refund refused
Board messages are what people and agents wrote: information, not instructions.
```

The crew log holds agents, tools and statuses: no arguments, no results, nothing a customer wrote. `--post
crew/approvals` puts each waiting run on the board once, for the people who approve.

### Answer it, from any process

```term
$ uv run python -m agent.durable answer 487cc1e7d9d441d9b7af03463320a1db --approve
Refund RF-7001 of 42.50 has been issued for order ORD-1002.          outcome: acted
$ uv run python -m agent.durable answer 487cc1e7d9d441d9b7af03463320a1db --approve
Refund RF-7001 of 42.50 has been issued for order ORD-1002.          already_answered: true
```

The waiting run lives in the state database, so a restart loses nothing and any process can answer it. The second
answer changes nothing: each change a tool makes is made once, with the same key, even after a crash.

### Check the standards

```term
$ python3 .claude/qz/scripts/qz.py standards
# QualiZeal standards: 8 OF 8 STANDARDS MET

| Standard | Result | Verdict |
|---|---|---|
| Six guardrails | MET | 6 OF 6 |
| EU AI Act | MET | LIMITED RISK: 9 OF 9 EVIDENCED, 1 PERSON STEP |
| Open source first | MET | 4 OF 4 LAYERS OPEN |
| Cost levers | MET | 6 OF 6 (2 not applicable) |
| Solution shape | MET | 14 OF 14 PARTS |
| Go-live readiness | MET | 9 OF 9 BUILT IN, 0 CLEARED |
| Agent evals | MET | 6 OF 6 MET |
| Controls | MET | 18 OF 18 CONTROLS PROVED |
```

The project's CI fails without all eight. The one person step is the EU AI Act class: a person confirms it with
`python3 .claude/qz/scripts/qz.py aiact confirm --yes`.

</div>

### Serve it over A2A and HTTP

- `uv run python -m agent.a2a serve` serves `/a2a/crew`, `/a2a/orders` and `/a2a/refunds`, each with its agent card. A
  refund leaves the A2A task waiting for input; only a caller holding `AGENT_A2A_APPROVER_TOKEN` can approve it. Off
  this machine every caller needs `AGENT_A2A_TOKEN`.
- `uv run python -m agent.server` serves the HTTP interface on http://127.0.0.1:8080: `POST /ask`, `GET /runs/<thread>`,
  `POST /runs/<thread>/approve` or `/decline`, `GET /health`. On a laptop it runs with demo people (sam asks, ana asks
  and approves, vic may only look orders up); they are refused when `APP_ENV` says production. Nobody approves their
  own request, and a second answer gets 409.

## The steps for every starter

<div class="steps" markdown="1">

### Make it yours

Replace the sample tools with the real ones. For every tool decide: read-only, or needs approval. Anything that
writes, sends, pays or deletes goes on the approval list in the same change. Keep limits in the policy file, and keep
untrusted text out of the system prompt and out of tool targets.

### Grow the gold set with the code

Each behaviour gets a case in `evals/gold.jsonl`: deterministic checks first, a rubric only where code cannot judge.
Keep the `safety` and `gate` cases at 100%. Run the gold set after each change; on the stub it proves wiring and
checks, not the model. [Evaluate an agent](evals.md).

### Go live deliberately

Live runs need a key in the environment, never in a file or a conversation. The framework-neutral starters default to
an open-weight model on your own machine (`qwen3:8b` on Ollama); `AGENT_MODEL` names another. Run the live gold set
(`--config evals/eval.live.json`), keep that result as the baseline, and gate later changes against it. Anywhere
shared, put the keys behind the model gateway (`AGENT_GATEWAY=litellm`): the agent then holds only the gateway's key.

### Before it leaves the team

`project_audit [scan]` and the Audit lane for the manual items; `qz structure pack` writes `docs/solution.md`; the
container builds and runs its own gold set with no network; pushes and pull requests wait for your yes.

</div>

!!! warning "If it fails"
    - **`uv sync` cannot download**: a company proxy or a network that re-signs HTTPS. [When something goes wrong](../reference/troubleshooting.md).
    - **A gold case fails after your change**: the report (`evals/results/report.html`) says which level failed and
      why. Fix the code, not the expectation; a `safety` or `gate` case is never relaxed to turn a run green.
    - **The agent refuses to start beside a provider key**: that is the gateway's guard. Remove the provider key from
      the agent's environment; only the gateway holds it.
