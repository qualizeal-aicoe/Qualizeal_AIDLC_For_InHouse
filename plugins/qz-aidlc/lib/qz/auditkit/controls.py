"""Controls: every control an AI system claims, mapped to the EU AI Act, the OWASP Top 10 for LLM applications (2025)
and the NIST AI Risk Management Framework, and each one naming the test that proves it.

The table is docs/controls.md, one row per control:

    | ID | Control | EU AI Act | OWASP LLM | NIST AI RMF | Evidence |

The evidence cell names what proves the control, in backticks, and the check finds each one:
  `gold:<id>`        a case in evals/gold.jsonl (it runs in CI and fails the build when the control breaks)
  `file:<path>`      a file in the project; `file:a|b|c` when it lives in a different place per language
  `check:<name>`     a Studio check that runs in CI: guardrails, aiact, stack, cost, shape, golive or evals
  `test:<file>::<name>`  a test in the project's own suite: the file must define it (it runs in CI with the rest)
  `when:<path>`      the row applies only when that path exists (the knowledge service, for example)
  `na:<why>`         the risk was considered and does not apply here, and why (it counts towards the coverage)
A row whose evidence cannot be found fails, so the table never claims more than the project proves. The table must
cover all ten OWASP risks (LLM01 to LLM10), the EU AI Act's Articles 9 to 15 and 50, and the four NIST functions
(Govern, Map, Measure, Manage). It is required for every project whose code defines tools; a project with none is
told it is recommended.

    qz controls [PATH] [--json] [--gate]
    qz controls --studio
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from . import scan as S

FILE = "docs/controls.md"
CHECKS = {"guardrails", "aiact", "stack", "cost", "shape", "golive", "evals"}
OWASP = [f"LLM{n:02d}" for n in range(1, 11)]
ARTICLES = ["9", "10", "11", "12", "13", "14", "15", "50"]
NIST = ["GOVERN", "MAP", "MEASURE", "MANAGE"]
TOKEN = re.compile(r"`(gold|file|check|test|when|na):([^`]+)`")


def _gold(root: Path) -> set[str]:
    ids = set()
    f = root / "evals" / "gold.jsonl"
    for line in f.read_text(encoding="utf-8").splitlines() if f.is_file() else []:
        if line.strip().startswith("{"):
            try:
                ids.add(str(json.loads(line).get("id")))
            except json.JSONDecodeError:
                continue
    return ids


def found(root: Path, kind: str, val: str, gold: set[str]) -> tuple[bool, str]:
    """One item of evidence: whether the project holds it, and what proves it or what is missing."""
    val = val.strip()
    if kind == "gold":
        return val in gold, f"gold case {val}" + ("" if val in gold else " is not in evals/gold.jsonl")
    if kind == "file":
        hit = next((p.strip() for p in val.split("|") if (root / p.strip()).exists()), None)
        return bool(hit), hit or f"none of {val} exists"
    if kind == "check":
        return val in CHECKS, f"qz {val}" if val in CHECKS else f"unknown check {val!r}"
    if kind == "test":
        path, _, name = (x.strip() for x in val.partition("::"))
        name = name.split("::")[-1].strip()
        f = root / path
        if not name or not f.is_file():
            return False, f"{val} names no test" if not name else f"no test file {path}"
        src = f.read_text(encoding="utf-8", errors="replace")
        n = re.escape(name)
        pat = (rf"^\s*(?:async\s+)?def\s+{n}\s*\(" if f.suffix == ".py"
               else rf"""["'`]{n}["'`]|\b(?:func|fn|void|def|public|async)\b[^\n]*\b{n}\s*\(""")
        ok = bool(re.search(pat, src, re.M))
        return ok, f"test {path}::{name}" if ok else f"{path} defines no test {name}"
    return False, f"unknown evidence {kind!r}"


def parse(text: str) -> list[dict]:
    """The rows of the controls table: the first Markdown table whose header starts with ID and has an Evidence column."""
    rows, header = [], None
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            if header and rows:
                break
            continue
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]   # \| is a pipe inside a cell
        if header is None:
            if cells and cells[0].lower() == "id" and any(c.lower() == "evidence" for c in cells):
                header = [c.lower() for c in cells]
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        rows.append(dict(zip(header, cells)))
    return rows


def audit(root: Path) -> dict:
    root = Path(root).resolve()
    f = root / FILE
    tools = S.Repo(root).grep(S.TOOLDEF)
    if not f.is_file():
        need = bool(tools)
        return {"where": str(root), "ok": not need, "rows": [], "missing": {}, "verdict": "NO CONTROLS TABLE" if need else "N/A: NO TOOLS",
                "insights": [f"The code defines tools ({tools[0]}): write {FILE}, one row per control with the test that proves it "
                             "(qz controls --help)." if need else f"Recommended: {FILE} maps each control to the EU AI Act, OWASP and NIST with its test."]}
    gold = _gold(root)
    rows = []
    for r in parse(f.read_text(encoding="utf-8")):
        ev = r.get("evidence", "")
        when = [v for k, v in TOKEN.findall(ev) if k == "when"]
        if when and not all((root / w.strip()).exists() for w in when):
            rows.append({**r, "status": "n/a", "problems": [], "proof": []})
            continue
        reason = [v.strip() for k, v in TOKEN.findall(ev) if k == "na"]
        if reason:
            rows.append({**r, "status": "considered", "problems": [], "proof": [f"does not apply: {reason[0]}"]})
            continue
        problems, proof = [], []
        for kind, val in TOKEN.findall(ev):
            if kind in ("when", "na"):
                continue
            ok, what = found(root, kind, val, gold)
            (proof if ok else problems).append(what)
        if not proof and not problems:
            problems.append("names no evidence: add `gold:`, `file:`, `check:` or `test:` items")
        rows.append({**r, "status": "fail" if problems else "pass", "problems": problems, "proof": proof})
    live = [r for r in rows if r["status"] in ("pass", "fail")]
    counted = [r for r in rows if r["status"] != "n/a"]                     # a considered risk counts towards the coverage
    text = lambda key: " ".join(r.get(key, "") for r in counted)   # noqa: E731
    covered = {"OWASP": set(re.findall(r"LLM\d{2}", text("owasp llm"))),
               "EU AI Act": set(re.findall(r"Art(?:icle)?\.?\s*(\d+)", text("eu ai act"), re.I)),
               "NIST AI RMF": {w.upper() for w in re.findall(r"\b(govern|map|measure|manage)\b", text("nist ai rmf"), re.I)}}
    missing = {"OWASP": [x for x in OWASP if x not in covered["OWASP"]],
               "EU AI Act": [f"Article {x}" for x in ARTICLES if x not in covered["EU AI Act"]],
               "NIST AI RMF": [x for x in NIST if x not in covered["NIST AI RMF"]]}
    failed = [r for r in rows if r["status"] == "fail"]
    ok = not failed and not any(missing.values()) and bool(live)
    gaps = "; ".join(f"{k}: {', '.join(v)}" for k, v in missing.items() if v)
    return {"where": str(root), "ok": ok, "rows": rows, "missing": missing,
            "verdict": (f"{len(live) - len(failed)} OF {len(live)} CONTROLS PROVED" + (f", NOT COVERED: {gaps}" if gaps else "")) if rows else "EMPTY CONTROLS TABLE",
            "insights": [f"{r.get('id')}: {'; '.join(r['problems'])}" for r in failed]}


def check(root: Path) -> dict:
    return audit(root)


def studio() -> dict:
    return {"where": "the QualiZeal AI-DLC Studio", "ok": True, "rows": [], "missing": {}, "verdict": "N/A: A DEVELOPMENT TOOL",
            "insights": ["The Studio builds AI systems and does not deploy one; its guard is red-teamed (qz redteam) and its own evals run in CI. "
                         "Every agent starter it makes ships docs/controls.md, checked here."]}


def markdown(x: dict) -> str:
    lines = [f"# Controls: {x['verdict']}", "", x["where"], ""]
    if x["rows"]:
        lines += ["| ID | Control | Result | Proved by |", "|---|---|---|---|"]
        lines += [f"| {r.get('id', '')} | {r.get('control', '')} | {r['status'].upper()} | {'; '.join(r['proof'] + r['problems']) or '-'} |" for r in x["rows"]]
    if x["insights"]:
        lines += ["", "## Worth knowing", ""] + [f"- {i}" for i in x["insights"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="qz controls", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="?", default=".")
    ap.add_argument("--studio", action="store_true")
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    x = studio() if a.studio else audit(Path(a.path))
    print(json.dumps(x, indent=2) if a.json else markdown(x), end="" if not a.json else "\n")
    return 1 if a.gate and not x["ok"] else 0


if __name__ == "__main__":
    sys.exit(main())
