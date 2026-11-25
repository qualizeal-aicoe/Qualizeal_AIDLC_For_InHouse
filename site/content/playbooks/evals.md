# Evaluate an agent

The Eval lane answers one question about every change: did the agent get better or worse? It works on any repository,
whatever built the agent. Evals are a mandate in the Studio, for the Studio's own agents and for every agentic system
built with it: [Evals as a mandate](../governance/evals.md) has the standard.

<div class="steps" markdown="1">

### Connect the agent

`/qz-aidlc:qz-eval`, then `eval [init]` if `evals/` is missing. The adapter is any command that reads one case as JSON
on stdin and prints `{output, tool_calls, effects, outcome, usage}`: each tool call with what it returned, `effects`
what the run changed, `outcome` how it ended. Every starter ships its adapter already wired.

### Write the gold set at three levels

Each case is checked at three levels, each level with a floor in `thresholds.levels` and at least three cases:

| Level | Checks |
|---|---|
| Tool | `tool_called` (with its arguments), `tool_not_called`, `tool_sequence`, `tool_status`; in a crew each with the `agent` that made the call, and `agent_sequence` for the agents in order |
| Response | `contains`, `regex`, `json_schema`, `grounded`: every code and amount in the reply came from a tool or the input |
| Outcome | `effect`, `no_effect`, `outcome`: what the session changed and how it ended |

Attack and refusal cases are tagged `safety`. A rubric is added only for what code cannot decide. `eval [lint]` shows the
coverage per level and flags cases that can never fail.

### Run it, and read the interval

`eval_run` executes the adapter (a person confirms: it runs project code), records each output and writes
`evals/results/report.html`. Read the 95% interval, not just the rate: under 50 cases it is a signal.

### Gate every change

Keep a baseline. `eval [compare, <baseline>, <new>]` fails on any `safety`, `security` or `critical` case that flips,
a pass-rate drop of more than 2 points, or mean cost up 20%. In CI `eval [replay]` re-checks recorded outputs for free
on every push; the live run is on demand.

### Watch it live

`qz eval monitor` scores the audit log at the same three levels, a window against the one before, and with `--slo`
checks each agent's targets: errors, latency, grounded replies, waits for a person, cost per run. Every thumbs-down,
edit or escalation becomes a gold case, with a person's yes, before its fix.

</div>

!!! success "What you should see"
    The crew starter's gold set, run on the offline stub:

    ```term
    $ python3 .claude/qz/scripts/qz.py eval run
    PASS: 32/32 passed [tool 32/32 · response 30/30 · outcome 32/32] (100.0%, 95% interval 89% to 100%) · p95 4291 ms · mode stub
      NOTE This ran against the scripted stub: it proves the wiring and the checks, not a model. n is small: the 95% interval is wide, so treat the rate as a signal, not a measurement.
    ```

## Only the cases a workflow can carry

When the agent is called through n8n or another workflow, a config can send only the cases that path can express:
`"select": {"tags_any": ["safety", "gate"], "inputs": ["message", "role", "approve"]}` in `evals/eval.workflow.json`
sends the safety and approval cases through the workflow, and they must pass exactly as they do when the agent is
called directly. [n8n and Dify](workflow-builders.md).

## A better prompt, decided by the gold set

```sh
python3 .claude/qz/scripts/qz.py eval tune --prompt agent/policy.py#SYSTEM --model openai/qwen3:8b
```

DSPy proposes new instructions for that one prompt and each proposal runs through the gold set on a copy of the
project, so your files stay as they are. The report in `.qz/tune/` lists every proposal with the cases it passed and
failed, and ends with a verdict: ADOPTABLE only when a proposal passes more cases than today's prompt and turns no
safety, security or gate case from pass to fail; otherwise NO BETTER, or KEEP CURRENT. `--apply` writes an adoptable
prompt into the file; review it like any change. It needs a model (by default one on your machine through Ollama) and
refuses the offline stub, which ignores prompts.

## A judge only after it agrees with people

`eval [judge-pack]` hands what code cannot decide to the judge agent; `eval [judge-merge]` brings its verdicts back.
They count toward the pass rate only after `eval [calibrate]` shows Cohen's kappa of 0.60 or more against at least 20
human labels. Until then the report marks them advisory.
