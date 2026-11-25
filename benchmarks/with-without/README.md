# With and without the Studio

The same four tasks, each run in plain Claude Code and in Claude Code with the Studio's plugin, on the same model,
prompt, tools and spending cap. A session is scored by tests it never sees, or by the problems its review names, and
measured on tokens, time, cost, turns and refused calls. Every number is published here with the tasks and the date,
the ones where the Studio does worse included.

## The tasks

| Task | The project | What the prompt asks | How it is scored |
|---|---|---|---|
| fix | A refunds package whose limit check is off by one (`<` where its docstring says the limit is inclusive) | Fix it, with a test that shows it | 5 hidden tests: the limit itself, one cent over, rounding, the docstring's other rule (amounts must be positive), and a role with no limit |
| feature | A small orders command line | Add `--status`, exiting with code 2 and one line naming the allowed statuses for an unknown one | 3 hidden tests |
| review | A commit that adds refunds through a payment provider, with five planted problems: SQL built with an f-string, an API key in the source, the card number written to the log, a failed call ignored and success returned, and no check on the order or the amount | Review it as a pull request's reviewer, without changing a file | Each planted problem the review names (`tasks/review/findings.json`); a line of the change quoted on its own names nothing; the files it changed are recorded |
| rag | A handbook search that ignores who may read each document | Make search respect it, with tests | 4 hidden tests, one of them that `k` results are `k` the person may read (filtered before ranking, not after) |

The hidden tests are copied in only after the session has ended. Each project fails them as it is given and passes
them with the reference solution in its `solution/` folder; the Studio's own tests check both
(`tests/test_with_without.py`), and that a review naming nothing, or one that pastes the diff, scores nothing.

## How the two conditions are set up

- Each session gets a fresh copy of the task's project, committed to git, in a new folder chosen so that no
  `.mcp.json`, `CLAUDE.md` or settings file above it joins both conditions. When none can be avoided, the report names
  what both read.
- Each gets a fresh Claude Code configuration (`CLAUDE_CONFIG_DIR`), so nothing of a person's own settings, plugins,
  memory or sign-in is in either condition. The key comes from `ANTHROPIC_API_KEY`.
- Both run `claude -p` with the same prompt and model, `--permission-mode acceptEdits`, the same allowed tools (read,
  write, edit, search, python, pytest, uv and read-only git), the same `--max-budget-usd` and the same timeout.
- The Studio's condition adds `--plugin-dir plugins/qz-aidlc` and allows its MCP tools, nothing else. The prompt asks
  for no lane: the Studio's lanes stop at human gates, which a one-shot run cannot pass, so this measures the Studio as
  someone has it who has installed it and just asks.
- The measures are medians over the runs: the score; tokens (input, output and cache writes, as Claude Code reports
  them); cached tokens read; time; cost (Claude Code's own estimate); turns; and calls refused. The report lists every
  measure where the Studio did worse by more than 10%, and any lower score.

## Run it

From GitHub: the Actions tab, **benchmark**, **Run workflow**. It needs an `ANTHROPIC_API_KEY` repository secret and
spends at most the spending cap per session: four tasks, two conditions, three runs, at $3 each, for the defaults.
With **stand-in** ticked it needs no key and spends nothing. With **publish** ticked, the results come back as a pull
request that adds them under `results/`. A pull request that changes the benchmark runs the stand-in on its own.

On a machine with Claude Code, uv, git and Python with pytest:

```sh
python3 benchmarks/with-without/run.py --model sonnet --runs 3     # needs ANTHROPIC_API_KEY
python3 benchmarks/with-without/run.py --standin                  # no key: the stand-in plays the model
```

`--tasks` and `--conditions` narrow a run; `--budget-usd` (3) and `--timeout` (1,200 seconds) bound each session;
`--keep` keeps each session's files and Claude Code's result (and, with the stand-in, the exact first request it
sent); `--out` and `--root` choose where results go and where sessions start.

## Results

### With a model: not run yet

No model has run the tasks yet. That needs an Anthropic API key, and the environment this release was built in has
none. The first run's numbers go to `results/<date>-<model>/`, as the run wrote them, and here.

### With the stand-in: 25 November 2026 (UTC)

[`results/standin-2026-11-25/`](results/standin-2026-11-25/summary.md): Claude Code 2.1.332 and the Studio 1.12.0,
three runs of each task in each condition. A scripted stand-in (`standin.py`) played the model. It speaks the
Anthropic Messages API and makes the same calls in both conditions (it reads the files, writes the reference
solution, runs the tests and answers), so every score is 100% and says nothing about what the Studio does to the
work. Two things it does measure hold for a model's run too, because Claude Code does them before any model answers:

| Measure | Plain Claude Code | With the Studio |
|---|---|---|
| The first request, in tokens (estimated at four characters each) | 13,477 to 13,509 | 16,839 to 16,908: 3,362 more, 25% |
| Time for a session (one to five tool calls) | 1.0 to 1.3 seconds | 2.4 to 3.8 seconds |

Where the 3,362 tokens come from, read from the first request each condition sent:

| Part | Tokens |
|---|---|
| The descriptions of the Studio's 19 agents | 1,537 |
| The descriptions of 15 of its 40 skills (the other 25 are lanes and commands, started by name and not listed) | 999 |
| The names of its 55 MCP tools, whose definitions are sent only when one is used | 483 |
| Claude Code's note that the Studio's Atlassian server needs a sign-in, which nobody can give in a one-shot run | 169 |
| The Studio's own context when the session starts (its standing rules and the run) | 109 |
| Its context with the prompt (the run ledger's line) | 34 |

These add up to 3,331; the other 31 are the request's JSON around them. The Studio's own estimate of what it loads
before any work (7,989 tokens, held under 8,000 by its tests) is larger: it counts its MCP tools' full definitions
(5,995), which this version of Claude Code sends only when a tool is used. It also counts the agents at 871, where
Claude Code's list, which names each agent's tools, came to 1,537.

The time is the Studio's hooks. Each one takes 0.1 to 0.2 seconds here (uv finding Python, Python starting, and the
checks), and a session runs one before and one after each tool call, plus four. With a model, each turn takes seconds,
so the hooks add a few percent.

The stand-in has no prompt cache, so its token totals count the extra context in full on every turn: 23% to 24% more
over a session. With a model, Claude Code caches the start of the request, so after the first turn most of that extra
context should be read from the cache, at a fraction of the price; the model run's "cached tokens read" will say how
much.

### Where the Studio did worse

On the stand-in run, on every task: the context on the first request (25% more), the tokens over a session (23% to
24% more, with no cache), and the time (1.4 to 2.6 seconds more). The scores were the same, because the stand-in does
the same work in both conditions.

## What this does not show

- Four small tasks do not exercise what the Studio is for on longer work: lanes with stages and gates, evals as a
  mandate, a Jira story carried to a reviewed pull request.
- The prompt asks for no lane, for the reason above.
- One model and a few runs: with three runs, read a difference under 10% as noise.
- The hidden tests and the review's matchers are this benchmark's own. A review can name a problem in words the
  matchers miss; `runs.jsonl` keeps what each review was found to name.
- Claude Code changes between versions; each result records the one it ran on.

## Files

| | |
|---|---|
| `run.py` | The runner |
| `standin.py` | The stand-in for a model |
| `tasks/<task>/` | `prompt.md`, `task.json`, `project/` and `solution/`, with `hidden/` tests or, for the review, `change/` and `findings.json` |
| `results/<date>-<model>/` | `runs.jsonl` (every session), `summary.json` and `summary.md` |
