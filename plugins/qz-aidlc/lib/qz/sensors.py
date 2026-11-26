"""Sensors: deterministic checks on what each stage made, advisory unless a team makes one block at a gate. No model
is called; each says what it found and where.

  trace     every acceptance criterion (tests/qz/<KEY>.json) reaches:
              design    a design record that names it (docs/<KEY>/ or architecture/<KEY>/, a file with "design" in
                        its name or under architecture/)
              code      a commit, or a source file, that names the story key
              test      a test case that traces to it (and whether that case is automated: its script exists and
                        names the case)
              gold      a gold case that names it in "trace" (only where the project has a gold set)
              control   a row of docs/controls.md that names it (only for a criterion about money, people's data,
                        access, approvals or deletion)
            each named as KEY:AC-n (or KEY/AC-n)
  sections  each record has the sections its kind needs (policy/qz-sensors.json; a team adds to them in
            .qz/sensors.json)
  claims    a line under an evidence, results or testing heading that claims a result (a count, a percentage,
            passed, tested, measured) cites its source: a link, or a path in backticks that exists
  lint      the project's own lint and type checks, the ones it already has, run as ship_check runs them

A team makes a sensor block at a gate in .qz/sensors.json: {"block": {"trace": ["design"], "lint": ["merge"]}}. A
blocking sensor that fails stops `qz gate approve` for that gate and says what to fix; the others are advice.

  qz trace [PATH] [--story KEY] [--json] [--gate]        the matrix and its gaps
  qz sensors [PATH] [--only trace,sections,claims,lint] [--json] [--gate GATE]"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from .util import PLUGIN_ROOT, read_json

COLUMNS = ("design", "code", "test", "gold", "control")
# A criterion about money, people's data, access, approval or deletion needs a control that names it.
SENSITIVE = re.compile(r"\b(payments?|pay|paid|card|refunds?|refunded|money|amount|charges?|invoices?|transfers?|"
                       r"personal|pii|e-?mail|address|phone|date of birth|passport|"
                       r"log ?in|password|auth\w*|token|roles?|permissions?|admin|access|"
                       r"approv\w*|approver|consent|delete|deletes|deleted|erase)\b", re.I)
HEAD = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$", re.M)
SKIP = {"node_modules", ".git", ".venv", "venv", "dist", "build", "bin", "obj", "target", ".qz", "__pycache__", ".next", "_site"}
SOURCE = re.compile(r"\.(py|tsx?|jsx?|cs|go|java|kt|swift|m|rb|php|rs|vue|svelte|tf|ya?ml)$")


def _policy(root: Path) -> dict:
    base = json.loads((PLUGIN_ROOT / "policy" / "qz-sensors.json").read_text(encoding="utf-8"))
    team = read_json(Path(root) / ".qz" / "sensors.json", {}) or {}
    secs = {k: {"files": list(v["files"]), "need": list(v["need"])} for k, v in base["sections"].items()}
    for kind, extra in (team.get("sections") or {}).items():
        secs.setdefault(kind, {"files": extra.get("files", []), "need": []})
        secs[kind]["need"] = list(dict.fromkeys(secs[kind].get("need", []) + list(extra.get("need", []))))
    return {**base, "sections": secs, "block": team.get("block") or {}}


def _names(key: str, ac: str, strict: bool = False) -> re.Pattern:
    """KEY:AC-n or KEY/AC-n; inside the story's own records, AC-n alone."""
    full = rf"\b{re.escape(key)}\s*[:/]\s*{re.escape(ac)}\b"
    return re.compile(full if strict else rf"{full}|\b{re.escape(ac)}\b", re.I)


def _texts(root: Path, rels: list[str]) -> dict[str, str]:
    out = {}
    for rel in rels:
        base = root / rel
        for f in ([base] if base.is_file() else sorted(base.rglob("*")) if base.is_dir() else []):
            if f.is_file() and f.suffix.lower() in (".md", ".txt", ".adoc", ".rst", ".json", ".yml", ".yaml") and f.stat().st_size < 2_000_000:
                out[f.relative_to(root).as_posix()] = f.read_text(encoding="utf-8", errors="replace")
    return out


def _commits(root: Path) -> str:
    try:
        r = subprocess.run(["git", "log", "--format=%s%n%b", "-n", "2000"], cwd=root, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=20)
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _sources(root: Path) -> list[Path]:
    out = []
    for p in root.rglob("*"):
        if p.is_file() and SOURCE.search(p.name) and not (set(p.relative_to(root).parts) & SKIP) and p.stat().st_size < 1_000_000:
            out.append(p)
        if len(out) > 4000:
            break
    return out


def _gold(root: Path) -> list[dict]:
    cases = []
    for f in sorted(root.glob("evals/gold*.jsonl")):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("{"):
                try:
                    cases.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return cases


def trace(root: Path, story: str | None = None) -> dict:
    """The matrix: one row per acceptance criterion, a cell per column (ok, gap or n/a), and the gaps named."""
    root = Path(root).resolve()
    stories = []
    for f in sorted((root / "tests" / "qz").glob("*.json")):
        d = read_json(f, {}) or {}
        s = d.get("story") or {}
        if s.get("key") and (not story or s["key"].upper() == story.upper()):
            stories.append((f, d))
    commits = _commits(root)
    sources = None
    gold = _gold(root)
    controls = (root / "docs" / "controls.md").read_text(encoding="utf-8", errors="replace") if (root / "docs" / "controls.md").is_file() else ""
    rows, gaps = [], []
    for f, d in stories:
        key = d["story"]["key"]
        design = {k: v for k, v in _texts(root, [f"docs/{key}", f"architecture/{key}"]).items()
                  if "design" in k.lower() or k.startswith("architecture/")}
        in_code = bool(re.search(rf"\b{re.escape(key)}\b", commits))
        where_code = "a commit names it" if in_code else ""
        if not in_code:
            if sources is None:
                sources = _sources(root)
            hit = next((p for p in sources if re.search(rf"\b{re.escape(key)}\b", p.read_text(encoding="utf-8", errors="ignore"))
                        and not p.is_relative_to(root / "tests" / "qz")), None)
            in_code, where_code = bool(hit), (hit.relative_to(root).as_posix() if hit else "")
        cases = d.get("cases") or []
        for a in d["story"].get("acceptance") or []:
            ac, text = a.get("id"), a.get("text", "")
            if not ac:
                continue
            rx = _names(key, ac)
            row = {"story": key, "ac": ac, "text": text[:160], "cells": {}, "file": f.relative_to(root).as_posix()}
            dz = [k for k, v in design.items() if rx.search(v)]
            row["cells"]["design"] = {"state": "ok", "where": dz[0]} if dz else {"state": "gap", "why": "no design record names it" if design else f"no design record for {key}"}
            row["cells"]["code"] = {"state": "ok", "where": where_code} if in_code else {"state": "gap", "why": f"no commit or source file names {key}"}
            tc = [c for c in cases if ac in (c.get("ac") or [])]
            auto = [c for c in tc if c.get("automation") == "automated" and c.get("script") and (root / c["script"]).is_file()
                    and str(c.get("id")) in (root / c["script"]).read_text(encoding="utf-8", errors="ignore")]
            row["cells"]["test"] = ({"state": "ok", "where": ", ".join(str(c.get("id")) for c in tc[:4]),
                                     "automated": [f"{c['id']} in {c['script']}" for c in auto]} if tc else {"state": "gap", "why": "no test case traces to it"})
            if gold:
                strict = _names(key, ac, strict=True)
                gz = [str(g.get("id")) for g in gold if any(strict.search(str(x)) for x in (g.get("trace") or []))]
                row["cells"]["gold"] = {"state": "ok", "where": ", ".join(gz[:4])} if gz else {"state": "gap", "why": f"no gold case names {key}:{ac} in \"trace\""}
            else:
                row["cells"]["gold"] = {"state": "n/a", "why": "the project has no gold set"}
            if SENSITIVE.search(text):
                named = [ln for ln in controls.splitlines() if ln.strip().startswith("|") and re.search(rf"\b{re.escape(key)}\s*[:/]\s*{re.escape(ac)}\b", ln)]
                row["cells"]["control"] = ({"state": "ok", "where": named[0].split("|")[1].strip()} if named else
                                           {"state": "gap", "why": f"it is about money, data, access or approval, and no row of docs/controls.md names {key}:{ac}"})
            else:
                row["cells"]["control"] = {"state": "n/a", "why": "not about money, data, access or approval"}
            for col, cell in row["cells"].items():
                if cell["state"] == "gap":
                    gaps.append({"story": key, "ac": ac, "column": col, "why": cell["why"]})
            rows.append(row)
    ok = bool(rows) and not gaps
    verdict = (f"{sum(1 for r in rows if all(c['state'] != 'gap' for c in r['cells'].values()))} OF {len(rows)} CRITERIA TRACED"
               if rows else "NO STORY WITH ACCEPTANCE CRITERIA (tests/qz/<KEY>.json)")
    return {"sensor": "trace", "where": str(root), "ok": ok, "verdict": verdict, "rows": rows, "gaps": gaps}


def _records(root: Path) -> dict[str, str]:
    rels = [p.relative_to(root).as_posix() for p in list(root.glob("docs/*")) + list(root.glob("architecture/*")) if p.is_dir()]
    texts = _texts(root, rels + ["pull-request.md", "docs/pull-request.md"])
    return {k: v for k, v in texts.items() if k.endswith(".md") and "/decisions/" not in k}


def sections(root: Path) -> dict:
    root = Path(root).resolve()
    pol = _policy(root)["sections"]
    found, gaps = [], []
    for rel, text in _records(root).items():
        name = rel.rsplit("/", 1)[-1].lower()
        heads = [h.lower() for h in HEAD.findall(text)]
        for kind, spec in pol.items():
            if not any(re.search(p, name) for p in spec["files"]):
                continue
            missing = [need for need in spec["need"] if not any(re.search(need, h) for h in heads)]
            found.append({"file": rel, "kind": kind, "missing": missing})
            gaps += [{"file": rel, "kind": kind, "why": f"no section for {m.replace('|', ' or ')}"} for m in missing]
            break
    ok = not gaps
    return {"sensor": "sections", "where": str(root), "ok": ok, "verdict": f"{len(found) - len({g['file'] for g in gaps})} OF {len(found)} RECORDS COMPLETE" if found else "NO RECORDS YET",
            "records": found, "gaps": gaps}


CLAIM = re.compile(r"\b\d+\s*(?:of|/)\s*\d+\b|\b\d+(?:\.\d+)?\s?%|\b(passed|passes|passing|green|tested|measured|verified|benchmark(?:ed)?|faster|slower)\b", re.I)
EVIDENCE_HEAD = re.compile(r"evidence|result|testing|tested|verification|verified|measure|benchmark|proof", re.I)
SOURCE_REF = re.compile(r"\]\((?P<link>[^)\s]+)\)|`(?P<path>[^`\s]+\.[A-Za-z0-9]{1,8})`|https?://\S+")


def claims(root: Path) -> dict:
    root = Path(root).resolve()
    gaps, seen = [], 0
    for rel, text in _records(root).items():
        under = False
        for n, line in enumerate(text.splitlines(), 1):
            m = HEAD.match(line)
            if m:
                under = bool(EVIDENCE_HEAD.search(m.group(1)))
                continue
            if not under or not line.strip() or not CLAIM.search(line):
                continue
            seen += 1
            refs = list(SOURCE_REF.finditer(line))
            good = False
            for r in refs:
                target = r.group("link") or r.group("path")
                if target is None or target.startswith(("http://", "https://")):
                    good = True
                    break
                tgt = target.split("#", 1)[0]
                if tgt and ((root / tgt).exists() or ((root / rel).parent / tgt).exists()):
                    good = True
                    break
            if not good:
                gaps.append({"file": rel, "line": n, "why": "a result with no source: " + line.strip()[:140]})
    ok = not gaps
    return {"sensor": "claims", "where": str(root), "ok": ok, "verdict": f"{seen - len(gaps)} OF {seen} CLAIMS SOURCED" if seen else "NO CLAIMS",
            "gaps": gaps}


def lint(root: Path) -> dict:
    from . import ship
    root = Path(root).resolve()
    res = [r for r in ship.run(root, only=["lint", "types"])["results"] if r["kind"] in ("lint", "types")]
    gaps = [{"check": f"{r['stack']} {r['kind']}", "dir": r["dir"], "why": r.get("why") or "failed"} for r in res if r["status"] == "failed"]
    notes = [f"{r['stack']} {r['kind']} not run: {r.get('why')}" for r in res if r["status"] == "not run"]
    return {"sensor": "lint", "where": str(root), "ok": not gaps, "verdict": (f"{len(res) - len(gaps) - len(notes)} OF {len(res)} PASSED" if res else "THE PROJECT HAS NO LINT OR TYPE CHECK"),
            "gaps": gaps, "notes": notes}


SENSORS = {"trace": trace, "sections": sections, "claims": claims, "lint": lint}


def run(root: Path, only: list[str] | None = None) -> list[dict]:
    return [SENSORS[n](root) for n in SENSORS if not only or n in only]


def blocking(root: Path, gate: str) -> list[str]:
    """What stops a gate: each sensor the team made blocking there that fails, with what to fix."""
    root = Path(root)
    block = _policy(root)["block"]
    names = [n for n, gates in block.items() if gate in gates and n in SENSORS]
    out = []
    for n in names:
        r = SENSORS[n](root)
        if not r["ok"]:
            first = r["gaps"][:3]
            what = "; ".join(f"{g.get('story', g.get('file', g.get('check', '')))}{(' ' + g['ac']) if g.get('ac') else ''}"
                             f"{(' ' + g['column']) if g.get('column') else ''}: {g['why']}" for g in first) or r["verdict"]
            out.append(f"{n} ({r['verdict']}): {what}" + (f" (and {len(r['gaps']) - 3} more)" if len(r["gaps"]) > 3 else ""))
    return out


def markdown_trace(r: dict) -> str:
    sym = {"ok": "yes", "gap": "GAP", "n/a": "n/a"}
    lines = [f"# Trace: {r['verdict']}", "", r["where"], ""]
    if r["rows"]:
        lines += ["| Story | Criterion | " + " | ".join(c.title() for c in COLUMNS) + " |", "|---|---|" + "---|" * len(COLUMNS)]
        lines += [f"| {x['story']} | {x['ac']} | " + " | ".join(sym[x["cells"][c]["state"]] for c in COLUMNS) + " |" for x in r["rows"]]
    if r["gaps"]:
        lines += ["", "## Gaps", ""] + [f"- {g['story']} {g['ac']}, {g['column']}: {g['why']}" for g in r["gaps"]]
    return "\n".join(lines) + "\n"


def markdown(results: list[dict]) -> str:
    out = []
    for r in results:
        out += [f"## {r['sensor']}: {r['verdict']}", ""]
        for g in r["gaps"][:20]:
            where = g.get("file") or (f"{g['story']} {g['ac']} {g['column']}" if g.get("story") else g.get("check", ""))
            out.append(f"- {where}{(':' + str(g['line'])) if g.get('line') else ''}: {g['why']}")
        out += [f"- {n}" for n in r.get("notes", [])]
        out.append("")
    return "\n".join(out)


def main(argv: list[str], trace_only: bool = False) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="qz trace" if trace_only else "qz sensors", description=__doc__.split("\n\n")[0])
    ap.add_argument("path", nargs="?", default=".")
    ap.add_argument("--json", action="store_true")
    if trace_only:
        ap.add_argument("--story")
        ap.add_argument("--gate", action="store_true", help="exit 1 when a gap is found")
    else:
        ap.add_argument("--only", default="")
        ap.add_argument("--gate", default="", help="exit 2 when a sensor blocking at this gate fails")
    argv = [x for x in argv if x != "run"] if not trace_only else argv
    a = ap.parse_args(argv)
    root = Path(a.path)
    if trace_only:
        r = trace(root, a.story)
        print(json.dumps(r, indent=2) if a.json else markdown_trace(r), end="" if not a.json else "\n")
        return 1 if a.gate and not r["ok"] else 0
    if a.gate:
        stops = blocking(root, a.gate)
        print("\n".join(stops) if stops else f"Nothing blocks the {a.gate} gate.")
        return 2 if stops else 0
    res = run(root, [x for x in a.only.split(",") if x] or None)
    print(json.dumps(res, indent=2) if a.json else markdown(res), end="" if not a.json else "\n")
    return 0
