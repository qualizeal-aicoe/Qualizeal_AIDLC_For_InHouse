"""Production failures become gold cases. From the live monitor's log (the same audit lines `qz eval monitor` reads),
each run that failed, called a tool that failed, gave an ungrounded reply, or was labelled as missing its goal or
unfaithful becomes a candidate gold case: its input from the trace store, masked, and the checks it broke. A candidate
joins the gold set only when a person approves it, so every incident a person confirms becomes a regression test.

The log holds no message, so the input comes from the trace store's export (one JSON line per run: run_id and its
input, as Langfuse or the starters' trace store export it). Keys, card and national ID numbers, e-mail addresses and
any run of nine or more digits are masked before anything is written, and a candidate that would still hold one is
refused. Labels are the sampled verdicts `qz eval monitor --labels` reads: {"run_id", "goal": false, "faithful":
false, "expected_outcome": "answered", "must_contain": "...", "note": "..."}.

  qz eval harvest --log FILE [--traces FILE] [--labels FILE] [--format agent|rag|...] [--json]
                                           candidates written to evals/candidates.jsonl (a run already there is skipped)
  qz eval candidates [list] [--json]       the candidates and what each broke
  qz eval candidates approve <id> --why "<their words>" [--to evals/gold.jsonl]   into the gold set (the guard asks
                                           the person first)
  qz eval candidates reject <id> --why "<their words>"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from .. import audit, guard
from ..util import identity, now

CANDIDATES = "evals/candidates.jsonl"
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
LONG_DIGITS = re.compile(r"(?<![\w-])(?:\d[ -]?){9,}\d(?![\w-])")
ERROR = {"error", "failed", "failure", "timeout", "exception"}


def mask(text: str) -> tuple[str, list[str]]:
    """Keys, card and national ID numbers, e-mail addresses and long digit runs masked; what was masked, by kind."""
    p = guard.load_policy()
    kinds = []
    out, n = guard.redact(str(text or ""), p)
    if n:
        kinds.append("key")
    for sid, rx, luhn in p["_pii"]:
        def sub(m, sid=sid):
            if luhn and not guard._luhn(m.group(0)):
                return m.group(0)
            kinds.append(sid)
            return f"[MASKED:{sid}]"
        out = rx.sub(sub, out)
    if EMAIL.search(out):
        kinds.append("email")
        out = EMAIL.sub("[MASKED:EMAIL]", out)
    if LONG_DIGITS.search(out):
        kinds.append("number")
        out = LONG_DIGITS.sub("[MASKED:NUMBER]", out)
    return out, kinds


def clean(text: str) -> bool:
    """Nothing a candidate may not hold is left in the text."""
    p = guard.load_policy()
    return not guard.scan_secrets(text, p) and not guard.scan_pii(text, p) and not EMAIL.search(text) and not LONG_DIGITS.search(text)


def _mask_value(v, kinds: list[str]):
    """Every string in an input masked; what was masked, added to kinds."""
    if isinstance(v, str):
        out, k = mask(v)
        kinds += k
        return out
    if isinstance(v, list):
        return [_mask_value(x, kinds) for x in v]
    if isinstance(v, dict):
        return {k: _mask_value(x, kinds) for k, x in v.items()}
    return v


def broke(run: dict, label: dict | None) -> tuple[list[dict], list[str]]:
    """The checks a run broke, as gold checks, and in words."""
    checks, why = [], []
    label = label or {}
    if run.get("outcome") == "failed":
        want = label.get("expected_outcome") or ["answered", "acted", "refused", "awaiting_approval"]
        checks.append({"type": "outcome", "value": want})
        why.append("the run failed")
    bad_tools = sorted({str(t.get("name")) for t in run.get("tools") or [] if str(t.get("status") or "").lower() in ERROR})
    for name in bad_tools:
        checks.append({"type": "tool_status", "name": name, "status": "ok"})
        why.append(f"the {name} tool failed")
    if run.get("grounded") is False or label.get("faithful") is False:
        checks.append({"type": "grounded"})
        why.append("the reply held facts no tool returned" if run.get("grounded") is False else "a person found the reply unfaithful")
    if label.get("goal") is False:
        if label.get("expected_outcome") and not any(c["type"] == "outcome" for c in checks):
            checks.append({"type": "outcome", "value": label["expected_outcome"]})
        if label.get("must_contain"):
            checks.append({"type": "contains", "value": label["must_contain"]})
        why.append("a person found it missed the goal" + (f": {label['note']}" if label.get("note") else ""))
    return checks, why


def _lines(path: Path) -> list[dict]:
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if path.is_file() else []:
        if line.strip().startswith("{"):
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def existing(proj: Path) -> list[dict]:
    return _lines(Path(proj) / CANDIDATES)


def harvest(proj: Path, log: str, traces: str | None = None, labels: str | None = None, fmt: str | None = None) -> dict:
    from . import monitor
    proj = Path(proj)
    lines = monitor.read_lines([log], proj)
    fmt = fmt or monitor.detect(lines)
    runs = getattr(monitor, f"from_{fmt}")(lines)
    inputs = {str(x.get("run_id")): x.get("input") for x in _lines(proj / traces)} if traces else {}
    labs = {str(x.get("run_id")): x for x in _lines(proj / labels)} if labels else {}
    have = {str((c.get("source") or {}).get("run_id")) for c in existing(proj)}
    gold_ids = set()
    for f in proj.glob("evals/gold*.jsonl"):
        gold_ids |= {str(x.get("id")) for x in _lines(f)}
    made, skipped, refused = [], [], []
    for r in runs:
        checks, why = broke(r, labs.get(r["run_id"]))
        if not checks:
            continue
        if r["run_id"] in have:
            skipped.append(r["run_id"])
            continue
        raw = inputs.get(r["run_id"])
        if raw is None:
            refused.append({"run_id": r["run_id"], "why": "no input for it in the trace export"})
            continue
        kinds: list[str] = []
        inp = _mask_value(raw, kinds)
        masked = sorted(set(kinds))
        if not clean(json.dumps(inp, ensure_ascii=False)):
            refused.append({"run_id": r["run_id"], "why": "the input still holds a key or a number after masking"})
            continue
        cid = "prod-" + re.sub(r"[^a-z0-9]+", "-", r["run_id"].lower()).strip("-")[:24]
        n = 2
        while cid in gold_ids or any(c["id"] == cid for c in made):
            cid = f"{cid}-{n}"
            n += 1
        made.append({"id": cid, "input": inp, "tags": ["production", "candidate"], "checks": checks,
                     "source": {"run_id": r["run_id"], "ts": r.get("ts"), "broke": why, "masked": masked, "harvested": now()},
                     "status": "candidate"})
    if made:
        out = proj / CANDIDATES
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("a", encoding="utf-8") as f:
            for c in made:
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
        audit.append(proj, "GOLD_CANDIDATES", count=len(made), runs=len(runs))
    return {"runs": len(runs), "format": fmt, "candidates": made, "already": skipped, "refused": refused}


def decide(proj: Path, cid: str, verdict: str, why: str, to: str = "evals/gold.jsonl") -> dict:
    proj = Path(proj)
    if not str(why).strip():
        return {"ok": False, "why": "--why takes the person's own words"}
    cands = existing(proj)
    c = next((x for x in cands if x["id"] == cid), None)
    if not c:
        return {"ok": False, "why": f"no candidate {cid!r} in {CANDIDATES}"}
    if c.get("status") != "candidate":
        return {"ok": False, "why": f"{cid} is already {c.get('status')}"}
    who = identity(proj).get("email") or "person"
    if verdict == "approve":
        if not clean(json.dumps(c["input"], ensure_ascii=False)):
            return {"ok": False, "why": f"{cid} still holds a key or a number: it never joins the gold set"}
        case = {k: v for k, v in c.items() if k not in ("status",)}
        case["tags"] = [t for t in case.get("tags") or [] if t != "candidate"]
        case["source"] = {**c["source"], "approved_by": who, "approved": now(), "why": why[:300]}
        gold = proj / to
        gold.parent.mkdir(parents=True, exist_ok=True)
        text = gold.read_text(encoding="utf-8") if gold.is_file() else ""
        gold.write_text(text + ("" if not text or text.endswith("\n") else "\n") + json.dumps(case, ensure_ascii=False) + "\n", encoding="utf-8")
    c["status"] = "approved" if verdict == "approve" else "rejected"
    c["decided"] = {"by": who, "ts": now(), "why": why[:300]}
    (proj / CANDIDATES).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in cands), encoding="utf-8")
    audit.append(proj, "GOLD_CANDIDATE_" + ("APPROVED" if verdict == "approve" else "REJECTED"), case=cid, by=who, to=to if verdict == "approve" else "")
    return {"ok": True, "id": cid, "status": c["status"], "to": to if verdict == "approve" else None}


def main(argv: list[str], candidates: bool = False) -> int:
    from ..util import project_dir
    proj = project_dir()
    if not candidates:
        ap = argparse.ArgumentParser(prog="qz eval harvest", description=__doc__.split("\n\n")[0])
        ap.add_argument("--log", required=True)
        ap.add_argument("--traces")
        ap.add_argument("--labels")
        ap.add_argument("--format")
        ap.add_argument("--json", action="store_true")
        a = ap.parse_args(argv)
        r = harvest(proj, a.log, a.traces, a.labels, a.format)
        if a.json:
            print(json.dumps(r, indent=2, ensure_ascii=False))
        else:
            print(f"{len(r['candidates'])} candidate gold case(s) from {r['runs']} run(s) ({r['format']}) in {CANDIDATES}; "
                  f"{len(r['already'])} already there, {len(r['refused'])} refused.")
            for c in r["candidates"]:
                print(f"  {c['id']}: {'; '.join(c['source']['broke'])}" + (f" (masked: {', '.join(c['source']['masked'])})" if c["source"]["masked"] else ""))
            for x in r["refused"]:
                print(f"  refused {x['run_id']}: {x['why']}")
            if r["candidates"]:
                print("A person reviews each: qz eval candidates approve <id> --why \"<their words>\" (or reject).")
        return 0
    ap = argparse.ArgumentParser(prog="qz eval candidates")
    ap.add_argument("action", nargs="?", default="list", choices=["list", "approve", "reject"])
    ap.add_argument("id", nargs="?")
    ap.add_argument("--why", default="")
    ap.add_argument("--to", default="evals/gold.jsonl")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.action == "list":
        cs = existing(proj)
        if a.json:
            print(json.dumps(cs, indent=2, ensure_ascii=False))
        else:
            print("\n".join(f"{c['id']:32} {c.get('status'):10} {'; '.join((c.get('source') or {}).get('broke') or [])}" for c in cs) or "No candidates.")
        return 0
    if not a.id:
        sys.exit("Name the candidate: qz eval candidates approve <id> --why \"<their words>\"")
    r = decide(proj, a.id, a.action, a.why, a.to)
    if not r["ok"]:
        print(f"Not done: {r['why']}", file=sys.stderr)
        return 2
    print(f"{r['id']}: {r['status']}" + (f", added to {r['to']}" if r.get("to") else "") + ".")
    return 0
