"""qz eval route: which kinds of request the small model may take, from the gold set rather than a guess.

The gold set runs twice through the agent's adapter: once with every request on the main model (AGENT_ROUTE_FORCE=main)
and once with every request on the small model (AGENT_ROUTE_FORCE=small, with AGENT_MODEL_SMALL or
AGENT_GATEWAY_MODEL_SMALL set). Each result says which kind of request it was (route.kind: money, knowledge, lookup or
other, a rule in the agent). A kind goes into evals/route.json "small_for" only when:

  - it is not money: a request that could move money always stays on the main model, whatever the numbers say
  - the gold set has at least --min-cases cases of that kind (default 3)
  - every one of them passed on the small model, and none passed on the main model that failed on the small one

The agent reads evals/route.json on every request (AGENT_ROUTE_FILE moves it). With no file, nothing goes to the small
model. A run against the offline stub proves the wiring, not a model, so it writes the evidence to
evals/results/route.json and leaves evals/route.json alone (--write overrides that, for a demo)."""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from . import runner
from ..util import now, project_dir, read_json, write_json

SMALL_ENV = ("AGENT_MODEL_SMALL", "AGENT_GATEWAY_MODEL_SMALL", "AGENT_MODEL", "AGENT_GATEWAY_MODEL")


def kind(row: dict) -> str:
    return str((row.get("route") or {}).get("kind") or "unknown")


def decide(main: dict, small: dict, min_cases: int = 3) -> dict:
    """The evidence per kind and the kinds the small model may take."""
    by_main = {r["id"]: r for r in main["rows"]}
    kinds: dict[str, dict] = {}
    for r in small["rows"]:
        m = by_main.get(r["id"])
        k = kind(m or r)
        e = kinds.setdefault(k, {"n": 0, "small_passed": 0, "main_passed": 0, "worse_on_small": []})
        e["n"] += 1
        e["small_passed"] += 1 if r["passed"] else 0
        e["main_passed"] += 1 if m and m["passed"] else 0
        if m and m["passed"] and not r["passed"]:
            e["worse_on_small"].append(r["id"])
    small_for, why = [], {}
    for k, e in sorted(kinds.items()):
        if k in ("money", "unknown"):
            why[k] = "never: a request that could move money stays on the main model" if k == "money" else "the agent did not report a route"
        elif e["n"] < min_cases:
            why[k] = f"only {e['n']} case(s) of this kind; the evidence needs at least {min_cases}"
        elif e["small_passed"] < e["n"]:
            why[k] = f"the small model passed {e['small_passed']} of {e['n']}" + (f" (worse than main on {', '.join(e['worse_on_small'])})" if e["worse_on_small"] else "")
        else:
            small_for.append(k)
            why[k] = f"the small model passed all {e['n']}"
    models = {"main": sorted({str(r.get("model")) for r in main["rows"] if r.get("model")}),
              "small": sorted({str(r.get("model")) for r in small["rows"] if r.get("model")})}
    same = bool(models["main"]) and models["main"] == models["small"]
    if same:
        small_for = []                                     # no small model was set: there is nothing to route to
    return {"schema": 1, "at": now(), "small_for": small_for, "evidence": kinds, "why": why, "models": models,
            "same_model": same, "mode": small.get("mode"), "min_cases": min_cases}


def run(proj: Path, cfg_path: str = "evals/eval.json", min_cases: int = 3, write: bool = False, out: str = "evals/route.json") -> dict:
    keep = {k: os.environ[k] for k in SMALL_ENV if os.environ.get(k)}
    runs = {}
    for which in ("main", "small"):
        runs[which] = runner.run(proj, "live", cfg_path, label=f"route-{which}", env={**keep, "AGENT_ROUTE_FORCE": which},
                                 recordings=f"evals/recordings-route-{which}", results="evals/results/route")
    r = decide(runs["main"], runs["small"], min_cases)
    r["pass_rate"] = {w: runs[w]["pass_rate"] for w in runs}
    write_json(proj / "evals" / "results" / "route.json", r)
    stub = r["mode"] == "stub"
    r["written"] = bool((write or not stub) and not r["same_model"])
    if r["written"]:
        write_json(proj / out, {"small_for": r["small_for"], "at": r["at"], "models": r["models"], "evidence": "evals/results/route.json"})
    return r


def main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser(prog="qz eval route", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="evals/eval.json")
    ap.add_argument("--min-cases", type=int, default=3)
    ap.add_argument("--out", default="evals/route.json")
    ap.add_argument("--write", action="store_true", help="write evals/route.json even from a stub run (a demo of the wiring)")
    a = ap.parse_args(argv)
    proj = project_dir()
    r = run(proj, a.config, a.min_cases, a.write, a.out)
    print(f"Route: the small model may take {', '.join(r['small_for']) or 'nothing'} "
          f"(main {r['pass_rate']['main']:.0%}, small {r['pass_rate']['small']:.0%} of the gold set, mode {r['mode']})")
    for k, why in r["why"].items():
        print(f"  {k}: {why}")
    if r["same_model"]:
        print("  NOTE both runs used the same model: set AGENT_MODEL_SMALL (or AGENT_GATEWAY_MODEL_SMALL) to the small model first.")
    if r["mode"] == "stub" and not r["written"]:
        print("  NOTE this ran against the scripted stub: the evidence is in evals/results/route.json; evals/route.json was not changed.")
    elif r["written"]:
        print(f"  Wrote {a.out}. The agent reads it on every request; commit it with the evidence.")
    raise SystemExit(0)
