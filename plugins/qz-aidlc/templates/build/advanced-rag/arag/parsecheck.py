"""How well pages with no text layer are read, measured before it is trusted: the sample scan in evals/parse/ (or
your own: --pdf and --truth) through the engine in [ocr], or the one --engine names.

It counts the errors that change an answer, in the manner of ParseBench-style document-parsing checks, rather than
only how many characters differ: a number that is missing or different, a negation that is lost ("not refundable"
read as "refundable"), table headers out of order, a table row whose cells moved. Any one of them fails the check;
the character error rate is shown beside them. --gate exits 1 on a failure, for CI.
"""
from __future__ import annotations

import json
import re
import time
import unicodedata
from pathlib import Path

NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
NEGATION = re.compile(r"\b(?:not|never|no|none|nor|cannot|can't|won't|isn't|aren't|don't|doesn't|without)\b", re.I)
WORD = re.compile(r"[\w'.,:]+")


def _norm(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).replace("|", " ").split())


def _words(line: str) -> set[str]:
    return {w.strip(".,:").lower() for w in WORD.findall(line) if w.strip(".,:")}


def _lines(text: str) -> list[str]:
    return [_norm(x) for x in text.splitlines() if _norm(x)]


def cer(truth: str, got: str) -> float:
    """Character error rate: edits to turn what was read into the truth, over the truth's length."""
    a, b = _norm(truth), _norm(got)
    if not a:
        return 0.0 if not b else 1.0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1] / len(a)


def _in_order(line: str, cells: list[str]) -> bool:
    pos, low = 0, line.lower()
    for c in cells:
        m = re.compile(r"(?<!\w)" + r"\s+".join(map(re.escape, c.lower().split())) + r"(?!\w)").search(low, pos)
        if not m:
            return False
        pos = m.end()
    return True


def score_page(truth: dict, got: str) -> dict:
    """The critical errors on one page and its character error rate."""
    lines = list(truth.get("lines") or [])
    table = truth.get("table")
    rows = ([table["header"]] + table["rows"]) if table else []
    after = list((table or {}).get("after") or [])
    truth_text = "\n".join(lines + [" ".join(r) for r in rows] + after)
    got_lines = _lines(got)
    errors = []
    want = NUMBER.findall(_norm(truth_text))
    have = NUMBER.findall(_norm(got))
    pool = list(have)
    for n in want:
        if n in pool:
            pool.remove(n)
        else:
            errors.append({"kind": "number", "detail": f"{n} missing or read differently"})
    for line in lines + after:
        neg = NEGATION.findall(line)
        if not neg:
            continue
        w = _words(line)
        best = max(got_lines, key=lambda g: len(w & _words(g)) / max(1, len(w | _words(g))), default="")
        if not all(re.search(r"\b" + re.escape(n) + r"\b", best, re.I) for n in neg):
            errors.append({"kind": "negation", "detail": f"lost in: {line}"})
    if table:
        if not any(_in_order(g, table["header"]) for g in got_lines):
            present = all(any(re.search(r"(?<!\w)" + re.escape(h.lower()) + r"(?!\w)", g.lower()) for g in got_lines) for h in table["header"])
            errors.append({"kind": "table", "detail": ("headers out of order: " if present else "headers missing: ") + " | ".join(table["header"])})
        for r in table["rows"]:
            if not any(_in_order(g, r) for g in got_lines):
                errors.append({"kind": "table", "detail": "row cells moved or missing: " + " | ".join(r)})
    return {"critical": errors, "cer": round(cer(truth_text, got), 4)}


def pages_of(path: Path, engine) -> tuple[list[str], list[str]]:
    from .ingest import pdf_pages
    got = pdf_pages(path, engine)
    return got["pages"], got["notes"]


def run(cfg, pdf: str | None = None, truth: str | None = None, engine: str | None = None, max_cer: float | None = None) -> dict:
    from . import ocr
    base = cfg.root / "evals" / "parse"
    t = json.loads(Path(truth or base / "truth.json").read_text(encoding="utf-8"))
    path = Path(pdf) if pdf else (Path(truth).parent if truth else base) / t["file"]
    c = dict(cfg["ocr"])
    if engine:
        c["engine"] = engine
    eng = ocr.reader(c)
    if eng is None:
        raise ocr.OCRError("[ocr] engine is off: set it in the settings file, or pass --engine tesseract (or vision)")
    t0 = time.time()
    pages, notes = pages_of(path, eng)
    secs = (time.time() - t0) / max(1, len(t["pages"]))
    limit = float(max_cer if max_cer is not None else c.get("max_cer", 0.02))
    out = []
    for i, tp in enumerate(t["pages"]):
        s = score_page(tp, pages[i] if i < len(pages) else "")
        out.append({"page": i + 1, **s})
    crit = sum(len(p["critical"]) for p in out)
    worst = max((p["cer"] for p in out), default=0.0)
    return {"file": path.name, "engine": eng.name, "pages": out, "critical": crit, "max_cer": limit, "worst_cer": worst,
            "seconds_a_page": round(secs, 2), "notes": notes, "ok": crit == 0 and worst <= limit}


def report(res: dict) -> str:
    head = (f"Parse check, {res['file']} through {res['engine']}: {res['critical']} critical error(s), worst character "
            f"error rate {res['worst_cer']:.1%} (limit {res['max_cer']:.0%}), {res['seconds_a_page']} s a page. "
            + ("PASS" if res["ok"] else "FAIL"))
    lines = [head]
    for p in res["pages"]:
        lines.append(f"- page {p['page']}: {len(p['critical'])} critical, character error rate {p['cer']:.1%}")
        lines += [f"    {e['kind']}: {e['detail']}" for e in p["critical"]]
    lines += [f"- note: {n}" for n in res["notes"]]
    return "\n".join(lines)
