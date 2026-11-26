"""The comparison with AWS AI-DLC (docs/COMPARISON.md): each capability, where the Studio and AWS AI-DLC stand, which
is ahead and what proves it, checked so the page never claims more than the tests and AWS's own documents show.

The page holds one table, one row per capability:

    | ID | Capability | QualiZeal AI-DLC Studio | AWS AI-DLC <release> | Ahead | Evidence |

Ahead is Studio, AWS or Even. The Evidence cell names, in backticks:
  `test:<file>::<name>`, `gold:<id>`, `file:<path>`, `check:<name>`
                         the Studio's side, found the way the controls table finds them (qz controls --help)
  `aws:<path>#<words>`   AWS's side in AWS's words: the words are in that file of AWS's repository at the pinned release
  `aws-none:<term>`      AWS's README and docs at the pinned release never use the term
A row needs the Studio's evidence unless AWS is ahead, and AWS's evidence always; a row where AWS is ahead quotes AWS.
The AWS column names the release the Studio pins (policy/qz-aidlc-pin.json), so an upgrade of the pin reopens the
page, and a sentence "Of N capabilities, the Studio is ahead on A, AWS on B, and they are even on C" must match the
rows. AWS's side is read from a checkout of awslabs/aidlc-workflows at that release (--aws DIR; CI clones it, and
nothing in it is run); without one it is not checked and --gate fails. The README must link to the page.

    qz comparison [ROOT] [--aws DIR] [--json] [--gate]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from .. import aidlc_engine
from . import controls as C

FILE = "docs/COMPARISON.md"
AHEAD = {"studio": "Studio", "aws": "AWS", "even": "Even"}
TOKEN = re.compile(r"`(test|gold|file|check|aws|aws-none):([^`]+)`")
STUDIO = {"test", "gold", "file", "check"}
TALLY = re.compile(r"Of (\d+) capabilities, the Studio is ahead on (\d+), AWS on (\d+), and they are even on (\d+)")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def aws_release(aws: Path) -> str | None:
    """The release a checkout of AWS's repository is at: the first release its CHANGELOG names."""
    f = Path(aws) / "CHANGELOG.md"
    m = re.search(r"^## \[(\d+\.\d+\.\d+)\]", f.read_text(encoding="utf-8", errors="replace"), re.M) if f.is_file() else None
    return m.group(1) if m else None


class _Aws:
    """AWS's repository at one release, read as data: never run."""

    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self._docs: str | None = None

    def says(self, val: str) -> tuple[bool, str]:
        path, _, words = (x.strip() for x in val.partition("#"))
        f = (self.root / path).resolve()
        if not words or not path:
            return False, f"aws:{val} needs a path and AWS's words (aws:<path>#<words>)"
        if self.root not in f.parents or not f.is_file():
            return False, f"AWS's repository has no {path}"
        ok = _norm(words) in _norm(f.read_text(encoding="utf-8", errors="replace"))
        return ok, f"AWS {path}: \"{words}\"" if ok else f"AWS's {path} does not say \"{words}\""

    def never(self, term: str) -> tuple[bool, str]:
        if self._docs is None:
            files = [self.root / "README.md", *sorted((self.root / "docs").rglob("*.md"))]
            self._docs = "\n".join(_norm(f.read_text(encoding="utf-8", errors="replace")) for f in files if f.is_file())
        hit = _norm(term) in self._docs
        return not hit, f"AWS's docs never say \"{term.strip()}\"" if not hit else f"AWS's docs do say \"{term.strip()}\""


def audit(root: Path, aws: Path | None = None) -> dict:
    root = Path(root).resolve()
    pin = aidlc_engine.pin().get("version")
    f = root / FILE
    if not f.is_file():
        return {"where": str(root), "ok": False, "pin": pin, "aws_checked": False, "rows": [], "tally": {},
                "verdict": "NO COMPARISON PAGE", "insights": [f"Write {FILE} (qz comparison --help); it lives in the Studio's repository."]}
    text = f.read_text(encoding="utf-8")
    rows_in = C.parse(text)
    insights: list[str] = []
    col = next((k for r in rows_in[:1] for k in r if k.startswith("aws ai-dlc")), "")
    named = col[len("aws ai-dlc"):].strip()
    if named != pin:
        insights.append(f"The AWS column names {named or 'no release'}, but the Studio pins {pin}: read the release's notes "
                        "(qz aidlc engine check), review each row, then name the pinned release in the column.")
    checkout = _Aws(aws) if aws else None
    at = aws_release(aws) if aws else None
    if aws and at != pin:
        insights.append(f"The checkout of AWS's repository is at {at or 'no release'}, not the pinned {pin}: check out v{pin}.")
        checkout = None
    gold, seen, rows = C._gold(root), set(), []
    for r in rows_in:
        rid = r.get("id", "").strip()
        ahead = AHEAD.get(r.get("ahead", "").strip().lower())
        tokens = [(k, v.strip()) for k, v in TOKEN.findall(r.get("evidence", ""))]
        problems, proof, unchecked = [], [], []
        if not rid or rid in seen:
            problems.append("needs an ID of its own")
        seen.add(rid)
        if not ahead:
            problems.append(f"Ahead must be Studio, AWS or Even, not {r.get('ahead', '')!r}")
        studio = [(k, v) for k, v in tokens if k in STUDIO]
        theirs = [(k, v) for k, v in tokens if k not in STUDIO]
        if not studio and ahead != "AWS":
            problems.append("names no proof of the Studio's side: add `test:`, `gold:`, `file:` or `check:` items")
        if not theirs:
            problems.append("names no proof of AWS's side: add `aws:<path>#<words>` or `aws-none:<term>`")
        if ahead == "AWS" and not any(k == "aws" for k, _ in theirs):
            problems.append("says AWS is ahead without AWS's own words: add `aws:<path>#<words>`")
        for k, v in studio:
            ok, what = C.found(root, k, v, gold)
            (proof if ok else problems).append(what)
        for k, v in theirs:
            if checkout is None:
                unchecked.append(f"{k}:{v}")
                continue
            ok, what = checkout.says(v) if k == "aws" else checkout.never(v)
            (proof if ok else problems).append(what)
        status = "fail" if problems else "unchecked" if unchecked else "pass"
        rows.append({**r, "ahead": ahead or r.get("ahead", ""), "status": status, "proof": proof, "problems": problems, "unchecked": unchecked})
    tally = {k: sum(1 for r in rows if r["ahead"] == k) for k in ("Studio", "AWS", "Even")}
    counts = [len(rows), tally["Studio"], tally["AWS"], tally["Even"]]
    readme = root / "README.md"
    rtext = readme.read_text(encoding="utf-8") if readme.is_file() else ""
    for where, body in ((FILE, text), ("README.md", rtext)):
        said = TALLY.search(re.sub(r"\s+", " ", body))
        if said and [int(x) for x in said.groups()] != counts:
            insights.append(f"{where} says \"{said.group(0)}\", but the rows make {len(rows)}: Studio {tally['Studio']}, "
                            f"AWS {tally['AWS']}, even {tally['Even']}.")
        elif not said and where == FILE:
            insights.append("Say the count in one sentence: \"Of N capabilities, the Studio is ahead on A, AWS on B, and they are even on C\".")
    if readme.is_file() and FILE not in rtext:
        insights.append(f"The README does not link to {FILE}.")
    failed = [r for r in rows if r["status"] == "fail"]
    insights += [f"{r.get('id') or '(no ID)'}: {'; '.join(r['problems'])}" for r in failed]
    aws_checked = checkout is not None
    if not aws_checked:
        insights.append(f"AWS's side was not checked: pass --aws with a checkout of awslabs/aidlc-workflows at v{pin} (nothing in it is run).")
    ok = bool(rows) and aws_checked and not insights
    proved = sum(1 for r in rows if r["status"] == "pass")
    verdict = (f"{proved} OF {len(rows)} ROWS PROVED (STUDIO AHEAD {tally['Studio']}, AWS AHEAD {tally['AWS']}, EVEN {tally['Even']})"
               + ("" if aws_checked else ", AWS'S SIDE NOT CHECKED")) if rows else "EMPTY COMPARISON TABLE"
    return {"where": str(root), "ok": ok, "pin": pin, "aws_release": at, "aws_checked": aws_checked, "rows": rows,
            "tally": tally, "verdict": verdict, "insights": insights}


def markdown(x: dict) -> str:
    lines = [f"# Comparison with AWS AI-DLC {x.get('pin') or ''}: {x['verdict']}", "", x["where"], ""]
    if x["rows"]:
        lines += ["| ID | Capability | Ahead | Result | Proved by |", "|---|---|---|---|---|"]
        lines += [f"| {r.get('id', '')} | {r.get('capability', '')} | {r['ahead']} | {r['status'].upper()} | "
                  f"{'; '.join(r['problems'] + r['proof'] + [f'not checked: {u}' for u in r['unchecked']]) or '-'} |" for r in x["rows"]]
    if x["insights"]:
        lines += ["", "## Worth knowing", ""] + [f"- {i}" for i in x["insights"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="qz comparison", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--aws", help="a checkout of awslabs/aidlc-workflows at the pinned release (read, never run)")
    ap.add_argument("--gate", action="store_true", help="exit 1 unless every row is proved on both sides")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    x = audit(Path(a.root), Path(a.aws) if a.aws else None)
    print(json.dumps(x, indent=2) if a.json else markdown(x), end="\n" if a.json else "")
    return 1 if a.gate and not x["ok"] else 0


if __name__ == "__main__":
    sys.exit(main())
