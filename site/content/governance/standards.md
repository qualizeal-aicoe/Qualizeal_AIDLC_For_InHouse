# The QualiZeal standards

Eight standards apply to everything the Studio builds and to the Studio itself. They are checks, not guidance: each
one reads the project's files and names the file and line that proves it, and a project that misses one fails its CI.

<!-- include: README.md#The QualiZeal standards -->

## The scorecard on a real project

This is `qz standards` on the [Refund Desk](../playbooks/fullstack-demo.md), right after it was created:

```term
$ python3 .claude/qz/scripts/qz.py standards
# QualiZeal standards: 8 OF 8 STANDARDS MET
```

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

Below the summary, each standard has its own section with the evidence. Three of the six guardrails:

| # | Gate | Result | Why | Evidence |
|---|---|---|---|---|
| 1 | Input filter | PASS | injection and personal data are both screened | agent/a2a.py:10; agent/app.py:25; agent/guardrails.py:7 |
| 4 | Human approval | PASS | an approval gate stops risky actions | agent/policy.py:16; agent/rollout.py:179; agent/tools.py:101 |
| 5 | Step limits | PASS | steps and tokens or time are capped | agent/app.py:75; agent/policy.py:12; agent/app.py:43; agent/context.py:6 |

!!! note "What MET does not mean"
    "Go-live readiness: MET" means the nine controls are built in, not that the system may go live. "1 PERSON
    STEP" under the EU AI Act is the risk class, which stays a draft until a person confirms it. Both are on
    [Go-live readiness](go-live.md).

## Where the standards are enforced

| Where | How |
|---|---|
| Every starter's CI | The `standards` step fails the build when one is not met (12 of the 14 starters; the two RAG kits gate on their golden questions) |
| A pull request on GitHub | The scorecard is written to the run's summary, on the pull request's checks page |
| The Deliver lane | Runs the scorecard before a change is called done, including on the two RAG kits, whose own CI does not |
| The Studio itself | `tests/test_standards.py` creates every starter and checks all eight on each |

Related: [Evals as a mandate](evals.md), [Prompts, keys and pricing](safety.md), [The harness](../reference/harness.md).
