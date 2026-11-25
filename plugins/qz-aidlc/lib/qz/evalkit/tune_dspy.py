"""DSPy's side of `qz eval tune`, run in its own environment (uv run --with dspy==3.5.0): COPRO proposes instructions
with a model, and each proposal is scored by running the project's agent with it on the gold cases (tune.score), so
the metric is the project's own checks at the tool, response and outcome levels, never a model's opinion.

The module below holds the prompt as its predictor's instructions and does not call that predictor: forward() runs
the real agent with whatever instructions COPRO has set. Results are kept per proposal and case, so a proposal COPRO
tries twice is run once. Writes proposals.json: every proposal tried with its score, and the best."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ.get("QZ_LIB") or str(Path(__file__).resolve().parents[2]))

import dspy  # noqa: E402

from qz.evalkit import runner, tune  # noqa: E402


class Prompted(dspy.Module):
    """A prompt as a DSPy program: its instructions are the prompt; running it runs the agent on one gold case."""

    def __init__(self, prompt: str, judge):
        super().__init__()
        self.step = dspy.Predict(dspy.Signature("case_id -> passed", prompt))
        self._judge = judge

    def forward(self, case_id: str):
        ok, why = self._judge(self.step.signature.instructions, case_id)
        return dspy.Prediction(passed=ok, why=why)


def make_judge(proj: Path, spec: str, work: Path, env: dict, cfg: str = "evals/eval.json"):
    seen: dict[tuple[str, str], tuple[bool, str]] = {}
    tried: dict[str, list[bool]] = {}

    def judge(prompt: str, case_id: str) -> tuple[bool, str]:
        k = (tune._key(prompt), case_id)
        if k not in seen:
            s = tune.score(proj, spec, prompt, work, env, [case_id], cfg)
            row = s["rows"][0] if s["rows"] else {"passed": False, "fails": [{"detail": "the case did not run"}]}
            seen[k] = (bool(row["passed"]), "; ".join(f.get("detail", "") for f in row.get("fails") or [])[:300])
            tried.setdefault(prompt, []).append(seen[k][0])
        return seen[k]

    return judge, tried


def metric(example, pred, trace=None) -> float:
    return 1.0 if pred.passed else 0.0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for opt in ("--proj", "--prompt", "--out", "--work", "--model", "--api-base", "--env", "--only"):
        ap.add_argument(opt, default="")
    ap.add_argument("--breadth", type=int, default=4)
    ap.add_argument("--depth", type=int, default=2)
    ap.add_argument("--dummy", default="", help=argparse.SUPPRESS)          # tests: proposals from a file, no model
    a = ap.parse_args(argv)
    proj, work, out = Path(a.proj), Path(a.work), Path(a.out)
    env = json.loads(a.env or "{}")
    cfg, cases = runner.load(proj)
    ids = [x for x in a.only.split(",") if x] or [c["id"] for c in cases if runner.selected(cfg, c)]
    if a.dummy:
        from dspy.utils import DummyLM
        lm = DummyLM(json.loads(Path(a.dummy).read_text(encoding="utf-8")))
    else:
        lm = dspy.LM(a.model, api_base=a.api_base, api_key=os.environ.get("QZ_TUNE_API_KEY") or "local",
                     temperature=1.0, max_tokens=1200, cache=False)
    dspy.configure(lm=lm)
    prompt = tune.read_prompt(proj, a.prompt)
    judge, tried = make_judge(proj, a.prompt, work, env)
    trainset = [dspy.Example(case_id=i).with_inputs("case_id") for i in ids]
    opt = dspy.COPRO(prompt_model=lm, metric=metric, breadth=max(2, a.breadth), depth=max(1, a.depth), init_temperature=1.0)
    best = opt.compile(Prompted(prompt, judge), trainset=trainset, eval_kwargs={"num_threads": 1, "display_progress": False})
    found = best.step.signature.instructions
    rows = [{"instruction": p, "score": round(sum(r) / len(r), 4), "cases": len(r)} for p, r in tried.items() if r]
    out.write_text(json.dumps({"model": a.model if not a.dummy else "DummyLM (tests)", "cases": ids, "tried": rows, "best": found}, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
