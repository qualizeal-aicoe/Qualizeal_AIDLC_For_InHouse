# Evals as a mandate

Every agentic system built with the Studio is evaluated before it ships and while it runs, and so is the Studio
itself. This page is the standard; [Evaluate an agent](../playbooks/evals.md) is how to do it, step by step.

## On a real project

The gold set of the [Refund Desk](../playbooks/fullstack-demo.md), as its CI runs it on every pull request:

```term
$ python3 .claude/qz/scripts/qz.py eval run
PASS: 32/32 passed [tool 32/32 · response 30/30 · outcome 32/32] (100.0%, 95% interval 89% to 100%) · p95 4291 ms · mode stub
  NOTE This ran against the scripted stub: it proves the wiring and the checks, not a model. n is small: the 95% interval is wide, so treat the rate as a signal, not a measurement.
```

The note is printed on purpose: a pass on the stub proves the wiring and the checks. A live model is measured with
the live gold set before anyone quotes a number for it.

<!-- include: docs/EVALS.md -->
