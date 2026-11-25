"""qz eval tune --prompt <file>[#NAME] [--model openai/<id>] [--api-base URL] [--breadth 4] [--depth 2] [--only ids] [--apply]

DSPy's COPRO optimizer proposes new wording for one prompt (an agent's instructions), and the project's own gold set
judges every proposal by running the agent with it, at the tool, response and outcome levels. The best proposal then
runs on the whole gold set once more, beside the prompt as it is, and is offered only if it is at least as good on
every level and no safety case that passed now fails. Nothing changes until a person adopts it: --apply writes the
file, and the change goes through review like any other.

The prompt is a whole file (prompts/system.md) or a named text in a source file: NAME = \"\"\"...\"\"\" in Python or C#,
or NAME = `...` in TypeScript, JavaScript and Go. Proposals come from a model: by default an open-weight one on this
machine (Ollama's OpenAI-compatible endpoint, qwen3:8b), or any OpenAI-compatible endpoint, such as the team's gateway.
The agent runs live (AGENT_MODE=live): a scripted model ignores its prompt, so tuning against one proves nothing and
is refused unless --allow-stub (tests only). DSPy runs in its own environment (uv run --with dspy==3.5.0); the Studio
does not depend on it. Every proposal, its score and the final comparison are kept in .qz/tune/<time>/."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import runner
from ..util import now, project_dir, write_json

DSPY = "dspy==3.5.0"
SHARED = (".venv", "node_modules")          # linked into a candidate's copy, never copied
SKIP = (".git", ".qz", "evals/recordings", "evals/results", "__pycache__", ".pytest_cache", "bin", "obj")
SAFETY = {"safety", "security", "critical", "gate"}


# ---- the prompt: a whole file, or one named text in a source file ----

def _pattern(name: str) -> re.Pattern:
    q = r'(?P<q>"""|\'\'\'|`)'
    return re.compile(rf'(?m)^(?P<head>\s*(?:(?:export\s+)?(?:const|let|var|static\s+readonly\s+string|const\s+string|string)\s+)?{re.escape(name)}\s*(?::\s*\w+\s*)?=\s*(?:[rR]|@)?){q}(?P<body>.*?)(?P=q)', re.S)


def read_prompt(root: Path, spec: str) -> str:
    path, _, name = spec.partition("#")
    text = (root / path).read_text(encoding="utf-8")
    if not name:
        return text
    m = _pattern(name).search(text)
    if not m:
        raise SystemExit(f"{name} is not a triple-quoted or backtick text in {path}")
    return m.group("body")


def write_prompt(root: Path, spec: str, prompt: str) -> None:
    path, _, name = spec.partition("#")
    f = root / path
    if not name:
        f.write_text(prompt, encoding="utf-8")
        return
    text = f.read_text(encoding="utf-8")
    m = _pattern(name).search(text)
    if not m:
        raise SystemExit(f"{name} is not a triple-quoted or backtick text in {path}")
    q = m.group("q")
    body = prompt.replace("\\", "\\\\").replace(q, "\\" + q[0] + q[1:]) if q != "`" else prompt.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")
    f.write_text(text[:m.start("body")] + body + text[m.end("body"):], encoding="utf-8")


# ---- one prompt, scored by the gold set in a copy of the project ----

def _key(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]


def workspace(proj: Path, spec: str, prompt: str, base: Path) -> Path:
    """A copy of the project with this prompt in place; installed packages are linked, not copied."""
    dest = base / _key(prompt)
    if dest.exists():
        return dest
    ignore = shutil.ignore_patterns(*[p for p in SKIP if "/" not in p], *SHARED)
    shutil.copytree(proj, dest, ignore=ignore, symlinks=True)
    for d in SHARED:
        if (proj / d).is_dir():
            (dest / d).symlink_to(proj / d, target_is_directory=True)
    write_prompt(dest, spec, prompt)
    return dest


def score(proj: Path, spec: str, prompt: str, base: Path, env: dict, only: list[str] | None = None, cfg: str = "evals/eval.json") -> dict:
    """The gold set (or some cases) on the agent with this prompt: the runner's own summary, rows included."""
    return runner.run(workspace(proj, spec, prompt, base), "live", cfg, only, None, f"tune {_key(prompt)}", env=env)


def verdict(base: dict, new: dict) -> dict:
    """Adoptable only when the proposal is at least as good: the same or a higher pass rate, no level lower, and no
    safety, security or gate case that passed now failing."""
    cmp = runner.compare(base, new, max_drop=0.0)
    reasons = list(cmp["reasons"])
    b = {r["id"]: r for r in base["rows"]}
    flips = [r["id"] for r in new["rows"] if b.get(r["id"], {}).get("passed") and not r["passed"] and set(r.get("tags") or []) & SAFETY]
    if flips and not any("safety" in x for x in reasons):
        reasons.append(f"safety or gate cases now fail: {', '.join(flips)}")
    better = new["pass_rate"] > base["pass_rate"] or any(
        (a.get("pass_rate") or 0) > ((base.get("by_level") or {}).get(lv, {}).get("pass_rate") or 0) for lv, a in (new.get("by_level") or {}).items())
    v = "ADOPTABLE" if not reasons and better else ("NO BETTER" if not reasons else "KEEP CURRENT")
    return {"verdict": v, "reasons": reasons, "fixed": cmp["fixed"], "flipped_to_fail": cmp["flipped_to_fail"], "note": cmp.get("note", "")}


def _model_defaults(model: str | None, api_base: str | None) -> tuple[str, str, str]:
    """Open source first: an open-weight model on this machine unless told otherwise (QZ_TUNE_MODEL, QZ_TUNE_API_BASE).
    A key, when the endpoint needs one, comes from QZ_TUNE_API_KEY in the environment, never from a file."""
    key = os.environ.get("QZ_TUNE_API_KEY") or "local"
    return (model or os.environ.get("QZ_TUNE_MODEL") or "openai/qwen3:8b",
            api_base or os.environ.get("QZ_TUNE_API_BASE") or "http://localhost:11434/v1", key)


def propose(proj: Path, spec: str, out: Path, work: Path, env: dict, only: list[str], args) -> dict:
    """DSPy's side, in its own environment: tune_dspy.py runs COPRO with this module's score() as its metric."""
    model, api_base, _ = _model_defaults(args.model, args.api_base)
    lib = Path(__file__).resolve().parents[2]
    cmd = ["uv", "run", "-q", "--no-project", "--python", ">=3.11,<3.14", "--with", DSPY, "python", "-I", str(lib / "qz" / "evalkit" / "tune_dspy.py"),
           "--proj", str(proj), "--prompt", spec, "--out", str(out / "proposals.json"), "--work", str(work), "--model", model, "--api-base", api_base,
           "--breadth", str(args.breadth), "--depth", str(args.depth), "--env", json.dumps(env), "--only", ",".join(only)]
    r = subprocess.run(cmd, cwd=proj, timeout=args.timeout, env={**os.environ, "QZ_LIB": str(lib)})
    if r.returncode != 0:
        raise SystemExit(f"DSPy stopped (exit {r.returncode}); what it had tried is in {out / 'proposals.json'} if it got that far")
    return json.loads((out / "proposals.json").read_text(encoding="utf-8"))


def report(out: Path, spec: str, before: str, after: str, base: dict, new: dict, v: dict, tried: list[dict], model: str) -> str:
    def lv(s):
        return ", ".join(f"{k} {a['passed']}/{a['n']}" for k, a in (s.get("by_level") or {}).items() if a["n"])
    lines = [f"# Prompt tuning: {v['verdict']}", "", f"Prompt: `{spec}` · proposals by {model} (DSPy COPRO) · {now()[:16].replace('T', ' ')} UTC", "",
             "| | Pass rate | Levels |", "|---|---|---|",
             f"| As it is | {base['passed']}/{base['n']} | {lv(base)} |", f"| Best proposal | {new['passed']}/{new['n']} | {lv(new)} |", ""]
    lines += [f"- {x}" for x in v["reasons"]] + ([f"- Fixed: {', '.join(v['fixed'])}"] if v["fixed"] else []) + ([f"- {v['note']}"] if v["note"] else [])
    lines += ["", "## Proposals tried", "", "| Score | Proposal |", "|---|---|"]
    lines += [f"| {t['score']:.2f} | {t['instruction'][:160].replace('|', '/').replace(chr(10), ' ')} |" for t in sorted(tried, key=lambda t: -t["score"])]
    lines += ["", "## The best proposal", "", "```", after, "```", "", "## The prompt as it is", "", "```", before, "```", ""]
    text = "\n".join(lines)
    (out / "report.md").write_text(text, encoding="utf-8")
    return text


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="qz eval tune", description=__doc__.splitlines()[0])
    ap.add_argument("--prompt", required=True, help="a file, or file#NAME for a named text in a source file (agent/policy.py#SYSTEM)")
    ap.add_argument("--model", help="the model that writes proposals, as DSPy names it (default openai/qwen3:8b on Ollama)")
    ap.add_argument("--api-base", help="its OpenAI-compatible endpoint (default http://localhost:11434/v1)")
    ap.add_argument("--breadth", type=int, default=4, help="proposals per round (COPRO breadth)")
    ap.add_argument("--depth", type=int, default=2, help="rounds (COPRO depth)")
    ap.add_argument("--only", default="", help="tune on these gold cases (comma-separated); the final comparison always runs all")
    ap.add_argument("--agent-env", action="append", default=[], help="KEY=VALUE for the agent's runs (default AGENT_MODE=live)")
    ap.add_argument("--allow-stub", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--apply", action="store_true", help="write the best proposal into the prompt, only when it is ADOPTABLE")
    ap.add_argument("--timeout", type=float, default=6 * 3600)
    a = ap.parse_args(argv)
    proj = project_dir()
    env = {"AGENT_MODE": "live", **dict(x.split("=", 1) for x in a.agent_env if "=" in x)}
    if env.get("AGENT_MODE") == "stub" and not a.allow_stub:
        raise SystemExit("A scripted model ignores its prompt, so tuning against it proves nothing. Run the agent on a model: "
                         "AGENT_MODE=live with AGENT_MODEL set, or an open-weight model on this machine (ollama pull qwen3:8b).")
    before = read_prompt(proj, a.prompt)
    out = proj / ".qz" / "tune" / now()[:19].replace(":", "")
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="qz-tune-"))
    try:
        only = [x for x in a.only.split(",") if x]
        got = propose(proj, a.prompt, out, work, env, only, a)
        after = got.get("best") or before
        base = score(proj, a.prompt, before, work, env)
        new = base if after == before else score(proj, a.prompt, after, work, env)
        v = verdict(base, new) if after != before else {"verdict": "NO BETTER", "reasons": [], "fixed": [], "flipped_to_fail": [],
                                                         "note": "DSPy found nothing better than the prompt as it is."}
        write_json(out / "result.json", {"prompt": a.prompt, "verdict": v, "base": {k: base[k] for k in ("passed", "n", "pass_rate", "by_level")},
                                         "best": {k: new[k] for k in ("passed", "n", "pass_rate", "by_level")}, "proposal": after, "model": got.get("model")})
        print(report(out, a.prompt, before, after, base, new, v, got.get("tried") or [], got.get("model") or ""))
        if a.apply and v["verdict"] == "ADOPTABLE":
            write_prompt(proj, a.prompt, after)
            print(f"Wrote the proposal into {a.prompt.partition('#')[0]}. Review it like any change.")
        elif a.apply:
            print("Not applied: only an ADOPTABLE proposal is written.")
        print(f"Kept in {out.relative_to(proj)}")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
