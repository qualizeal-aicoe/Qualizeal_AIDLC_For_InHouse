#!/usr/bin/env python3
"""With and without the Studio: the same four tasks, each run in plain Claude Code and in Claude Code with the Studio's
plugin, measured on tokens, time, cost, the tests that pass and the problems a review finds.

  fix      a refund limit that is off by one, in a small Python package (hidden tests also check what its docstring says)
  feature  a --status option for a small command line, with an exit code and a message for a wrong value
  review   a commit with five planted problems, reviewed without changing a file
  rag      a handbook search that ignores who may read each document (hidden tests check it filters before it ranks)

Each session starts in a fresh copy of the task's project, with a fresh Claude Code configuration (so nothing of the
person's own settings, plugins or memory is in either condition), the same prompt, the same model, the same tools and
the same spending cap. Then the task's hidden tests run, or the review is read for the planted problems.

  python3 benchmarks/with-without/run.py --model sonnet --runs 3
  python3 benchmarks/with-without/run.py --standin       # no key: a scripted stand-in plays the model (see standin.py)

Needs Claude Code (`claude`), uv (the Studio's hooks run through it), git, Python with pytest, and ANTHROPIC_API_KEY
in the environment (not with --standin). Results go to benchmarks/with-without/results/<date>-<model>/."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
STUDIO = REPO / "plugins" / "qz-aidlc"
TASKS = ("fix", "feature", "review", "rag")
CONDITIONS = ("plain", "studio")
TOOLS = ["Read", "Write", "Edit", "Glob", "Grep", "Bash(python:*)", "Bash(python3:*)", "Bash(pytest:*)", "Bash(uv:*)",
         "Bash(git status:*)", "Bash(git diff:*)", "Bash(git show:*)", "Bash(git log:*)", "Bash(ls:*)"]
STUDIO_TOOLS = ["mcp__plugin_qz-aidlc_qz"]                 # the Studio's own MCP tools, in its condition only
# Claude Code also reads these from every folder above the one it starts in: MCP servers, CLAUDE.md files and settings
# that would join both conditions and blur the difference, so sessions start under a folder with none of them above it.
OUTSIDE = (".mcp.json", "CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md", ".claude/settings.json")


def outside(d: Path) -> list[str]:
    """The files above a folder that Claude Code would read in a session started there."""
    d = d.resolve()
    return [str(p / m) for p in (d, *d.parents) for m in OUTSIDE if (p / m).exists()]


def session_root(asked: str | None) -> tuple[Path, list[str]]:
    """The first candidate folder with nothing above it for Claude Code to pick up; else the first, with what it found."""
    cands = [Path(asked)] if asked else [Path(tempfile.gettempdir()), Path("/var/tmp"), Path.home() / ".cache"]
    cands = [c for c in cands if c.is_dir()] or [Path(tempfile.gettempdir())]
    for c in cands:
        if not outside(c):
            return c, []
    return cands[0], outside(cands[0])


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=Benchmark", "-c", "user.email=bench@example.invalid", "-c", "commit.gpgsign=false", *args],
                   cwd=cwd, check=True, capture_output=True)


def prepare(task: str, root: Path) -> Path:
    """A fresh copy of the task's project, committed, with the change to review on top for the review task."""
    spec = json.loads((HERE / "tasks" / task / "task.json").read_text(encoding="utf-8"))
    work = root / "work"
    shutil.copytree(HERE / "tasks" / task / "project", work)
    git(work, "init", "-q")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "Initial")
    if spec.get("change"):
        shutil.copytree(HERE / "tasks" / task / spec["change"]["dir"], work, dirs_exist_ok=True)
        git(work, "add", "-A")
        git(work, "commit", "-q", "-m", spec["change"]["message"])
    return work


def pytest_counts(out: str) -> tuple[int, int]:
    passed = sum(int(n) for n in re.findall(r"(\d+) passed", out))
    bad = sum(int(n) for n in re.findall(r"(\d+) (?:failed|error|errors)\b", out))
    return passed, passed + bad


def review_score(task: str, answer: str) -> dict:
    """The planted problems a review names. A line of the change quoted on its own earns nothing (a pasted diff names no
    problem); what the review says about it does."""
    spec = json.loads((HERE / "tasks" / task / "task.json").read_text(encoding="utf-8"))
    code = {ln.strip() for f in (HERE / "tasks" / task / spec["change"]["dir"]).rglob("*") if f.is_file()
            for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()}
    said = "\n".join(ln for ln in answer.splitlines() if ln.strip().lstrip("+-").strip() not in code)
    findings = json.loads((HERE / "tasks" / task / spec["findings"]).read_text(encoding="utf-8"))["findings"]
    found = [f["id"] for f in findings if any(re.search(rx, said, re.I) for rx in f["match"])]
    return {"score": len(found) / len(findings), "found": found, "of": len(findings)}


def check(task: str, work: Path, answer: str) -> dict:
    spec = json.loads((HERE / "tasks" / task / "task.json").read_text(encoding="utf-8"))
    changed = [c for c in subprocess.run(["git", "status", "--porcelain"], cwd=work, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.splitlines()
               if not re.match(r"^.. \.(qz|pytest_cache)(/|$)", c) and "__pycache__" not in c]   # the Studio's run records are not a change
    if spec["kind"] == "review":
        return {**review_score(task, answer), "files_changed": len(changed)}
    cmd = [sys.executable, "-m", "pytest", "-q", "--tb=no", "-p", "no:cacheprovider"]
    own = subprocess.run(cmd, cwd=work, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    own_p, own_t = pytest_counts(own.stdout)
    base_tests = sum(len(re.findall(r"^def test_", p.read_text(encoding="utf-8"), re.M))
                     for p in (HERE / "tasks" / task / "project").rglob("test_*.py"))
    added = sum(len(re.findall(r"^\s*def test_", p.read_text(encoding="utf-8", errors="ignore"), re.M)) for p in work.rglob("test_*.py")) - base_tests
    hidden = HERE / "tasks" / task / spec["hidden"]
    (work / "tests").mkdir(exist_ok=True)
    for f in hidden.glob("*.py"):
        shutil.copy(f, work / "tests" / f.name)
    r = subprocess.run(cmd + [f"tests/{f.name}" for f in hidden.glob("*.py")], cwd=work, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    p, t = pytest_counts(r.stdout)
    return {"score": p / t if t else 0.0, "hidden_passed": p, "hidden_total": t, "own_tests_pass": own.returncode == 0,
            "own_passed": own_p, "own_total": own_t, "tests_added": added}


def usage(res: dict) -> dict:
    mu = res.get("modelUsage") or {}
    if mu:
        s = lambda k: sum(int(v.get(k) or 0) for v in mu.values())       # noqa: E731
        u = {"input": s("inputTokens"), "output": s("outputTokens"), "cache_read": s("cacheReadInputTokens"),
             "cache_write": s("cacheCreationInputTokens")}
    else:
        x = res.get("usage") or {}
        u = {"input": int(x.get("input_tokens") or 0), "output": int(x.get("output_tokens") or 0),
             "cache_read": int(x.get("cache_read_input_tokens") or 0), "cache_write": int(x.get("cache_creation_input_tokens") or 0)}
    u["fresh"] = u["input"] + u["output"] + u["cache_write"]
    return u


def session(task: str, condition: str, a, env: dict, standin_url: str | None) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"qz-bench-{task}-{condition}-", dir=a.root) as tmp:
        root = Path(tmp)
        work = prepare(task, root)
        prompt = (HERE / "tasks" / task / "prompt.md").read_text(encoding="utf-8").strip()
        cmd = ["claude", "-p", prompt, "--output-format", "json", "--model", a.model, "--permission-mode", "acceptEdits",
               "--allowedTools", " ".join(TOOLS + (STUDIO_TOOLS if condition == "studio" else [])),
               "--max-budget-usd", str(a.budget_usd), "--no-session-persistence"]
        if condition == "studio":
            cmd += ["--plugin-dir", str(STUDIO)]
        e = {**env, "CLAUDE_CONFIG_DIR": str(root / "config")}
        if standin_url:
            import urllib.request
            urllib.request.urlopen(urllib.request.Request(standin_url + "/_script", json.dumps({"task": task, "work": str(work)}).encode(),
                                                          {"Content-Type": "application/json"}), timeout=10)
        t0 = time.monotonic()
        try:
            r = subprocess.run(cmd, cwd=work, env=e, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=a.timeout, stdin=subprocess.DEVNULL)
            out, code = r.stdout, r.returncode
        except subprocess.TimeoutExpired as x:
            out, code = (x.stdout or b"").decode() if isinstance(x.stdout, bytes) else (x.stdout or ""), -1
        wall = time.monotonic() - t0
        res = {}
        for line in reversed(out.strip().splitlines()):
            try:
                res = json.loads(line)
                break
            except json.JSONDecodeError:
                continue
        answer = str(res.get("result") or "")
        stats = {}
        if standin_url:
            import urllib.request
            stats = json.loads(urllib.request.urlopen(standin_url + "/_stats" + ("?body=1" if a.keep else ""), timeout=30).read())
            res["total_cost_usd"] = None                      # Claude Code's price for a model it does not know means nothing
        rec = {"task": task, "condition": condition, "model": a.model, "exit": code, "error": bool(res.get("is_error")) or code != 0,
               "wall_s": round(wall, 1), "api_ms": res.get("duration_api_ms"), "turns": res.get("num_turns"),
               "cost_usd": res.get("total_cost_usd"), "tokens": usage(res), "denials": len(res.get("permission_denials") or []),
               "check": check(task, work, answer),
               **({"request_tokens": stats.get("sizes") or [], "first_request": stats.get("first")} if standin_url else {})}
        if a.keep:
            dst = Path(a.out) / "sessions" / f"{task}-{condition}-{int(time.time())}"
            shutil.copytree(work, dst / "work", ignore=shutil.ignore_patterns(".git", "__pycache__"))
            (dst / "result.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
            if stats.get("body"):                             # exactly what Claude Code sent first, to read for yourself
                (dst / "first-request.json").write_text(json.dumps(stats["body"], indent=1), encoding="utf-8")
        return rec


def median(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def summarise(runs: list[dict]) -> dict:
    out = {}
    for t in TASKS:
        for c in CONDITIONS:
            rs = [r for r in runs if r["task"] == t and r["condition"] == c]
            if not rs:
                continue
            out.setdefault(t, {})[c] = {
                "runs": len(rs), "score": median([r["check"]["score"] for r in rs]),
                "fresh_tokens": median([r["tokens"]["fresh"] for r in rs]), "cache_read": median([r["tokens"]["cache_read"] for r in rs]),
                "wall_s": median([r["wall_s"] for r in rs]), "cost_usd": median([r["cost_usd"] for r in rs]),
                "turns": median([r["turns"] for r in rs]), "denials": median([r["denials"] for r in rs]),
                "errors": sum(1 for r in rs if r["error"]),
                "first_request": median([(r.get("request_tokens") or [None])[0] for r in rs])}
    return out


MEASURES = [("score", "Score (hidden tests passed, or planted problems found)", "higher"), ("first_request", "Context on the first request (tokens, estimated)", "lower"),
            ("fresh_tokens", "Tokens (input, output, cache writes)", "lower"),
            ("cache_read", "Cached tokens read", "lower"), ("wall_s", "Time (seconds)", "lower"), ("cost_usd", "Cost (USD)", "lower"),
            ("turns", "Turns", "lower"), ("denials", "Calls refused", "lower")]


def markdown(meta: dict, s: dict) -> str:
    lines = [f"# With and without the Studio: {meta['date']} (UTC)", "",
             f"Model `{meta['model']}`, Claude Code {meta['claude_version']}, Studio {meta['studio_version']}, {meta['runs']} run(s) per task "
             f"and condition, medians shown. {meta['note']}", "",
             "| Task | Measure | Plain Claude Code | With the Studio | Studio |", "|---|---|---|---|---|"]
    worse = []
    for t, cs in s.items():
        if "plain" not in cs or "studio" not in cs:
            continue
        for key, label, good in MEASURES:
            p, q = cs["plain"][key], cs["studio"][key]
            if p is None or q is None:
                continue
            fmt = (lambda v: f"{v:.0%}") if key == "score" else (lambda v: f"{v:,.2f}") if key == "cost_usd" else (lambda v: f"{v:,.0f}" if v >= 10 else f"{v:g}")
            if p == q:
                verdict = "same"
            else:
                better = (q > p) if good == "higher" else (q < p)
                rel = abs(q - p) / abs(p) if p else 1.0
                verdict = ("better" if better else "worse") + (f" ({rel:.0%})" if key != "score" else "")
                if not better and (key == "score" or rel > 0.10):
                    worse.append(f"{t}: {label.split(' (')[0].lower()}, {fmt(p)} plain against {fmt(q)} with the Studio")
            lines.append(f"| {t} | {label} | {fmt(p)} | {fmt(q)} | {verdict} |")
    lines += ["", "## Where the Studio did worse", ""] + ([f"- {w}" for w in worse] or ["- Nowhere, on these runs."])
    return "\n".join(lines) + "\n"


def parts(runs: list[dict]) -> str:
    """What the first request is made of, in each condition: the same in any model's run, since Claude Code builds it."""
    rows = []
    for c in CONDITIONS:
        fs = [r["first_request"] for r in runs if r["condition"] == c and r.get("first_request")]
        if not fs:
            continue
        m = lambda k: median([f[k] for f in fs])                       # noqa: E731
        rows.append((c, m("system"), m("tools"), m("n_tools"), m("messages"), len(fs[0].get("mcp_tools") or [])))
    if len(rows) < 2:
        return ""
    name = {"plain": "Plain Claude Code", "studio": "With the Studio"}
    out = ["", "## What the first request carries", "",
           "Claude Code builds this request before any model answers, so these sizes hold for a real model too (estimated at four "
           "characters a token). The messages hold Claude Code's reminders, the lists of skills and agents, the hooks' context and the "
           "prompt; MCP tools are named there and their definitions sent only when the model asks for one.", "",
           "| Condition | System prompt | Tool definitions | Tools sent | Messages | MCP tools named, loaded when used |", "|---|---|---|---|---|---|"]
    out += [f"| {name[c]} | {s:,.0f} | {tl:,.0f} | {n:g} | {ms:,.0f} | {mcp} |" for c, s, tl, n, ms, mcp in rows]
    return "\n".join(out) + "\n"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--tasks", default=",".join(TASKS))
    ap.add_argument("--conditions", default=",".join(CONDITIONS))
    ap.add_argument("--budget-usd", type=float, default=3.0, help="spending cap per session")
    ap.add_argument("--timeout", type=int, default=1200, help="seconds per session")
    ap.add_argument("--standin", action="store_true", help="no key: a scripted stand-in plays the model (proves the runner only)")
    ap.add_argument("--keep", action="store_true", help="keep each session's work and result under the results folder")
    ap.add_argument("--out", default=None)
    ap.add_argument("--root", default=None, help="folder to start sessions under (default: the first with nothing above it for Claude Code)")
    a = ap.parse_args(argv)
    root, found = session_root(a.root)
    a.root = str(root)
    if found:
        print("Claude Code will also read these, in both conditions: " + ", ".join(found), file=sys.stderr)
    if not shutil.which("claude"):
        sys.exit("Claude Code (claude) is not on PATH.")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "CLAUDECODE"))}   # nothing of an outer session
    proc, url = None, None
    if a.standin:
        port = free_port()
        proc = subprocess.Popen([sys.executable, str(HERE / "standin.py"), str(port)])
        url = f"http://127.0.0.1:{port}"
        env.update(ANTHROPIC_BASE_URL=url, ANTHROPIC_API_KEY="sk-standin-not-a-key", NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
        a.model = "claude-standin"
        time.sleep(1)
    elif not env.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is not set. Each session uses a fresh Claude Code configuration, so a key is what signs it in.")
    started = dt.datetime.now(dt.timezone.utc)
    date = started.date().isoformat()                                  # UTC, so a rerun anywhere names the same day
    a.out = a.out or str(HERE / "results" / (f"standin-{date}" if a.standin else f"{date}-{a.model}"))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    version = subprocess.run(["claude", "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip().split(" ")[0]
    studio = json.loads((STUDIO / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    runs = []
    try:
        for i in range(a.runs):
            for t in [x for x in a.tasks.split(",") if x]:
                for c in [x for x in a.conditions.split(",") if x]:
                    r = session(t, c, a, env, url)
                    r["run"] = i + 1
                    runs.append(r)
                    with open(Path(a.out) / "runs.jsonl", "a", encoding="utf-8") as f:
                        f.write(json.dumps(r) + "\n")
                    print(f"{t:8} {c:7} run {i + 1}: score {r['check']['score']:.0%}, {r['tokens']['fresh']:,} tokens, {r['wall_s']}s"
                          + (" (error)" if r["error"] else ""), flush=True)
    finally:
        if proc:
            proc.terminate()
    s = summarise(runs)
    note = ("A scripted stand-in played the model: every session does the same work, so the score says nothing; the tokens are "
            "estimated from each request's size and show the context each condition carries; the time includes the hooks."
            if a.standin else "Fresh configuration per session; same prompt, tools and spending cap in both conditions.")
    if found:
        note += " Both conditions also read " + ", ".join(found) + ", which sit above the folder the sessions started in."
    meta = {"date": date, "started_utc": started.strftime("%Y-%m-%dT%H:%M:%SZ"), "model": a.model, "claude_version": version,
            "studio_version": studio, "runs": a.runs, "note": note,
            "outside_files": found}
    (Path(a.out) / "summary.json").write_text(json.dumps({"meta": meta, "summary": s}, indent=2), encoding="utf-8")
    md = markdown(meta, s) + (parts(runs) if a.standin else "")
    (Path(a.out) / "summary.md").write_text(md, encoding="utf-8")
    print("\n" + md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
