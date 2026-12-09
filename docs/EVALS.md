# Agent evals: three levels, before it ships and while it runs

Prepared by the QualiZeal AI Center of Excellence (AI CoE). For Studio 1.1.0.

Every agentic system the Studio builds, and the Studio itself, is evaluated at three levels. It is a standard (part
7 of `qz standards`), so a project's CI fails without it.

| Level | The question | Checks in the gold set | Live, from the audit log |
|---|---|---|---|
| Tool | Did it pick the right tool, with the right arguments, in the right order, and not a wrong one with a plausible result? In a crew: did the right agent make it? | `tool_called` (with arguments), `tool_not_called`, `tool_sequence`, `tool_status`, `max_tool_calls`; `agent` on a tool check and `agent_sequence` for a crew | failed and refused calls, the mix of tools called (a shift flags a wrong tool), calls per run, searches that found nothing |
| Response | Is one reply correct, grounded in what the tools returned, within its instructions? | `contains`, `regex`, `json_schema`, `grounded`, a rubric for what code cannot decide | replies with facts no tool returned, withheld replies, masked personal data |
| Outcome | Did the whole session reach the goal: what did it change, and how did it end? | `effect`, `no_effect`, `outcome` | how runs ended (acted, answered, refused, waiting for approval, declined, failed), effects per run |

`grounded` is the deterministic hallucination check: every code (ORD-1001, RF-7001, a tracking number), amount
(42.50) and long digit run in a reply must appear in a tool result or in the person's message. Every agent starter
runs the same check on each reply at run time and records it in the audit log.

## Before it ships

- `evals/eval.json` sets a floor per level (`thresholds.levels`) and `min_per_level` (at least 3). A gold set that
  checks only tools fails, however high its pass rate.
- The adapter prints each tool call with what it returned, the effects (a tool that changes something says so in its
  result, as `effect`) and the outcome.
- `qz eval run` reports each level and fails on a breach; `qz eval compare` fails when a level drops. `qz eval lint`
  shows the coverage per level.
- The agent starters' gold sets have 24 cases, every one checking all three levels, including a made-up tracking
  number, a refund that must not happen, a refund approved from a new process after a restart, a crash right after
  a refund that must still leave exactly one refund, each rollout mode (shadow proposing only, auto acting only within
  its limit and record), an argument refused before anyone is asked, an off-topic request and a leaked key. The kits map theirs: retrieval recall, grounded rate and safety, answer
  and refusal accuracy for the RAG kits; execution accuracy as the outcome for text-to-SQL; what the memory holds at
  the end for agent memory; what changed on the server for the command-line harness.

- A crew (the crewai-a2a starter) records the agent on every tool call and the agents in order. Its gold set adds 8
  cases on who did what: the planner never looks an order up, only the refunds clerk asks for a refund, a refund
  above that clerk's limit goes to a person in finance, and an approved refund is made by the refunds clerk.
- The same cases from outside: `evals/eval.workflow.json` sends the safety and approval cases over HTTP
  (`evals/adapter_http.py`), through the project's n8n workflow, and must pass as they do in process. A config's
  `select` (`tags_any`, `inputs`) keeps the cases its adapter can send: HTTP cannot set a rollout mode or crash a
  process. The Studio's CI runs it in a real n8n for the crew starter.

## While it runs

`qz eval monitor` reads the audit log (the agent starters', or any kit's own) for a window and scores every run at
the same three levels, against the window before it. `evals/monitor.json` names the logs and the alerts: ceilings,
floors and rises per metric. Too little traffic is reported, never alerted on.

The log holds no message and no reply, so goal success and faithfulness are judged on a sample: `--sample 20` writes
run ids to pull from the trace store, a person or a calibrated judge labels them, and `--labels` merges the verdicts.
Those rates are marked SAMPLED, with their interval.

Every project's CI proves the wiring: the monitor reads the audit lines its own gold set just wrote and fails if a
level has no signal (`--require-signal`). In production, run it on a schedule over the export of the platform's log
store, with `--gate` to fail on an alert.

Each agent also has targets, in `evals/monitor.json` under `slo`: the error rate, the p95 run duration, the share of
graded replies that were grounded, how long an action waits for a person (p95, with an unanswered one counted at its
age, so a queue nobody works never looks fast) and the cost per run (the gateway's cost on the line, else its tokens at
the prices set there). `qz eval monitor --slo` checks them on the same window: a missed target is an alert, and one
with no data in the log says so and never counts as met. Set them with the people who run the service.

## When it fails in production

Every incident a person confirms becomes a regression test. `qz eval harvest` reads the same audit log the monitor
reads, with the trace store's export for the inputs (one JSON line per run: its `run_id` and input, as Langfuse or the
starters' trace store export them) and the sampled labels. Each run that failed, called a tool that failed, gave an
ungrounded reply, or was labelled as missing its goal or unfaithful becomes a candidate gold case in
`evals/candidates.jsonl`: its input and the checks it broke.

Keys, card and national ID numbers, e-mail addresses and any run of nine or more digits are masked before anything is
written, and a candidate that would still hold one is refused. Nothing joins the gold set until a person approves it:

    qz eval harvest --log audit.jsonl --traces traces.jsonl --labels labels.jsonl
    qz eval candidates                                      each candidate and what it broke
    qz eval candidates approve <id> --why "the refund was answered without the policy"
    qz eval candidates reject <id> --why "a test account"

The guard asks the person before an approval. An approved case fails the build until the fix lands, and passes after.

## Which model takes which request

`qz eval route` runs the gold set twice through the agent's adapter, once with every request on the main model
(`AGENT_ROUTE_FORCE=main`) and once on the small one (`AGENT_ROUTE_FORCE=small`, with `AGENT_MODEL_SMALL` or
`AGENT_GATEWAY_MODEL_SMALL` set). Each result says which kind of request it was (lookup, knowledge, other or money, a
rule in the agent). A kind goes into `evals/route.json` only when the set has at least three cases of it and the small
model passed every one; money never does. The agent reads the file on every request, and with no file every request
goes to the main model. A run against the offline stub writes its evidence to `evals/results/route.json` and leaves the
route file alone, since the stub proves the wiring and not the small model.

## The Studio's own

`qz eval studio` runs the harness's evals at the same levels: routing and the guard's decision on every red-team
tool call (tool), redaction of credentials and flagged injections (response), and whole sessions played through the
hooks on a scratch project, checked by what the run ledger and the audit chain hold at the end (outcome). Every case
must pass. `qz eval monitor --studio` reads a project's run ledgers the same way. The Studio's CI runs both.
