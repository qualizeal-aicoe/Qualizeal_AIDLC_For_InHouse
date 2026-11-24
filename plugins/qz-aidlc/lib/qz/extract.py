"""Fields from free text, schema-valid: glossary terms with their definitions, and a test case's fields (preconditions,
steps with their expected results, type, priority) from a tester's notes. The rules do it with no model; a small
extraction model (GLiNER2, served by the team through SIE or any endpoint that speaks its extract API) can fill what
the rules leave empty, once a project turns it on after it was measured better on the gold set
(policy/qz-extract-gold.jsonl). Whatever comes back is checked against the schema before it is used: a field that
does not fit is dropped and said, never passed on.

  qz extract glossary|case <file or -> [--json]       the fields, from the rules and the kept model
  qz extract measure glossary|case --backend sie --url U --model M
  qz extract check                                    the rules on the gold set (no model)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request

from .util import PLUGIN_ROOT, project_dir

GOLD = PLUGIN_ROOT / "policy" / "qz-extract-gold.jsonl"
TASKS = ("glossary", "case")
TYPES = ("positive", "negative", "boundary", "security", "accessibility", "performance", "resilience", "agent-behaviour")
SCHEMAS = {
    "glossary": {"type": "object", "required": ["terms"], "properties": {"terms": {"type": "array", "items": {
        "type": "object", "required": ["term", "definition"], "properties": {
            "term": {"type": "string", "description": "the word, phrase or acronym the text defines"},
            "definition": {"type": "string", "description": "what the text says it means, in its words"}}}}}},
    "case": {"type": "object", "required": ["steps"], "properties": {
        "preconditions": {"type": "string", "description": "what must be true before the first step"},
        "steps": {"type": "array", "items": {"type": "object", "required": ["action"], "properties": {
            "action": {"type": "string", "description": "what the tester does"},
            "expected": {"type": "string", "description": "what should happen, observable"}}}},
        "type": {"type": "string", "enum": list(TYPES), "description": "the kind of test"},
        "priority": {"type": "string", "enum": ["P1", "P2", "P3"], "description": "P1 highest"}}},
}


# ---------------------------------------------------------------------- schema check (the subset the schemas use)
def problems(value, schema: dict, at: str = "$") -> list[str]:
    t = schema.get("type")
    kinds = {"object": dict, "array": list, "string": str}
    if t in kinds and not isinstance(value, kinds[t]):
        return [f"{at}: expected {t}"]
    out = []
    if t == "object":
        out += [f"{at}.{k}: missing" for k in schema.get("required", []) if k not in value]
        for k, sub in (schema.get("properties") or {}).items():
            if k in value and value[k] is not None:
                out += problems(value[k], sub, f"{at}.{k}")
    elif t == "array":
        for i, x in enumerate(value):
            out += problems(x, schema.get("items") or {}, f"{at}[{i}]")
    elif t == "string" and "enum" in schema and value not in schema["enum"]:
        out.append(f"{at}: {value!r} is not one of {', '.join(schema['enum'])}")
    return out


def clean(task: str, data: dict) -> tuple[dict, list[str]]:
    """Only what fits the schema: an item or field that does not is dropped, and the reason kept."""
    schema, said = SCHEMAS[task], []
    data = data if isinstance(data, dict) else {}
    if task == "glossary":
        items = data.get("terms") if isinstance(data.get("terms"), list) else []
        keep = []
        for i, x in enumerate(items):
            p = problems(x, schema["properties"]["terms"]["items"], f"$.terms[{i}]")
            said += p
            if not p and str(x["term"]).strip():
                keep.append({"term": x["term"].strip(), "definition": x["definition"].strip()})
        return {"terms": keep}, said
    out = {}
    for k, sub in schema["properties"].items():
        if data.get(k) in (None, "", []):
            continue
        p = problems(data[k], sub, f"$.{k}")
        if k == "steps" and not p:
            p = [] if all(str(s.get("action", "")).strip() for s in data[k]) else ["$.steps: a step with no action"]
        said += p
        if not p:
            out[k] = data[k]
    return out, said


# ---------------------------------------------------------------------- the rules
def rules_glossary(text: str) -> dict:
    from .kf import ontology
    return {"terms": [{"term": d["term"], "definition": d["definition"]} for d in ontology.definitions_in(text)]}


NEG = re.compile(r"\b(invalid|reject(?:s|ed)?|error|wrong|fails?|not allowed|denied|expired|blocked|refus(?:e|es|ed))\b", re.I)
BOUND = re.compile(r"\b(boundary|maximum|minimum|limit|exactly|at most|at least|edge|longest|shortest)\b", re.I)
SEC = re.compile(r"\b(unauthori[sz]ed|injection|xss|csrf|another user's|other user's|privilege|without (?:a |the )?(?:token|login|permission))\b", re.I)
A11Y = re.compile(r"\b(screen reader|keyboard only|keyboard|contrast|aria|focus order)\b", re.I)
PERF = re.compile(r"\b(within \d+ ?(?:ms|s|seconds|milliseconds)|p9[59]|concurrent|under load|requests per second)\b", re.I)
PRIO = re.compile(r"\b(P[123])\b|\bpriority\s*[:=-]?\s*(critical|high|medium|low)\b", re.I)
STEP = re.compile(r"^\s*(?:\d+[.)]|[-*])\s+(.+)$")
LABEL = re.compile(r"^\s*(pre-?conditions?|setup|given|steps?|expected(?: results?)?|then|when|and|but|priority|type)\b\s*[:,-]?\s*(.*)$", re.I)
ARROW = re.compile(r"\s*(?:->|→|=>|;\s*expected\s*:|\bexpected\s*:)\s*", re.I)


def rules_case(text: str) -> dict:
    pre, steps, mode, gherkin = [], [], "", False
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        m = LABEL.match(line)
        word = m.group(1).lower() if m else ""
        rest = (m.group(2) if m else "").strip()
        if word in ("priority", "type"):                 # read from the whole text below; ends the block before it
            mode = ""
            continue
        if word.startswith(("pre", "setup")):
            mode = "pre"
            if rest:
                pre.append(rest)
            continue
        if word == "given":
            gherkin, mode = True, "pre"
            pre.append(rest)
            continue
        if word.startswith("step"):
            mode = "steps"
            if rest:
                steps.append({"action": rest})
            continue
        if word == "when":
            gherkin, mode = True, "steps"
            steps.append({"action": rest})
            continue
        if word.startswith(("expected", "then")):
            mode = "expected"
            if rest and steps:
                steps[-1]["expected"] = (steps[-1].get("expected", "") + " " + rest).strip()
            continue
        if word in ("and", "but") and gherkin:
            if mode == "pre":
                pre.append(rest)
            elif mode == "steps":
                steps.append({"action": rest})
            elif mode == "expected" and steps:
                steps[-1]["expected"] = (steps[-1].get("expected", "") + "; " + rest).strip("; ")
            continue
        s = STEP.match(line)
        body = s.group(1).strip() if s else line
        if mode == "pre":
            pre.append(body)
        elif mode == "steps" and s:
            parts = ARROW.split(body, maxsplit=1)
            steps.append({"action": parts[0].strip(), **({"expected": parts[1].strip()} if len(parts) > 1 and parts[1].strip() else {})})
        elif mode == "expected" and steps:
            steps[-1]["expected"] = (steps[-1].get("expected", "") + " " + body).strip()
    whole = text or ""
    kind = next((k for k, rx in (("security", SEC), ("accessibility", A11Y), ("performance", PERF), ("boundary", BOUND), ("negative", NEG)) if rx.search(whole)),
                "positive" if steps else None)
    pm = PRIO.search(whole)
    prio = (pm.group(1).upper() if pm.group(1) else {"critical": "P1", "high": "P1", "medium": "P2", "low": "P3"}[pm.group(2).lower()]) if pm else None
    out = {"preconditions": "; ".join(x for x in pre if x) or None, "steps": steps or None, "type": kind, "priority": prio}
    return {k: v for k, v in out.items() if v}


RULES = {"glossary": rules_glossary, "case": rules_case}


# ---------------------------------------------------------------------- a model through an SIE-compatible endpoint
class SIEExtract:
    def __init__(self, url: str, model: str, timeout: float = 30.0):
        if not url or not model:
            raise ValueError("The sie backend needs the endpoint and the model: --url http://<your SIE>:8080 --model <name>.")
        self.url, self.model, self.timeout = url.rstrip("/"), model, timeout

    def ask(self, text: str, schema: dict) -> dict:
        from .decide import pack, unpack
        body = pack({"items": [{"text": text}], "params": {"output_schema": schema}})
        req = urllib.request.Request(f"{self.url}/v1/extract/{self.model}", data=body, method="POST",
                                     headers={"Content-Type": "application/msgpack", "Accept": "application/msgpack"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            raw, ctype = r.read(), r.headers.get("Content-Type", "")
        res = json.loads(raw) if "json" in ctype else unpack(raw)
        return (res.get("items") or [{}])[0].get("data") or {}


def merge(task: str, rules: dict, model: dict) -> dict:
    """The model only where the rules found nothing: terms the rules did not find, fields the rules left empty."""
    if task == "glossary":
        have = {t["term"].lower() for t in rules.get("terms", [])}
        return {"terms": rules.get("terms", []) + [t for t in model.get("terms", []) if t["term"].lower() not in have]}
    return {**{k: v for k, v in model.items() if k not in rules}, **rules}


def run(task: str, text: str, proj=None) -> dict:
    """The rules' fields and, where a model is kept for the task, what it adds; with what the schema refused."""
    got = RULES[task](text)
    from . import decide
    cfg = decide.kept(proj, task) if proj is not None else None
    if not cfg:
        return {"fields": got, "via": "rules", "refused": []}
    try:
        data, refused = clean(task, SIEExtract(cfg.get("url", ""), cfg.get("model", ""), float(cfg.get("timeout", 10))).ask(text, SCHEMAS[task]))
    except Exception as e:                               # noqa: BLE001 - a failed model leaves the rules' fields
        return {"fields": got, "via": "rules", "refused": [f"the model did not answer ({type(e).__name__})"]}
    return {"fields": merge(task, got, data), "via": f"rules, then {cfg['backend']} where they found nothing", "refused": refused}


# ---------------------------------------------------------------------- scoring
def _tok(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", str(s or "").lower()))


def _close(a: str, b: str, at: float = 0.6) -> bool:
    x, y = _tok(a), _tok(b)
    if not x or not y:
        return False
    p, r = len(x & y) / len(x), len(x & y) / len(y)
    return p + r > 0 and 2 * p * r / (p + r) >= at


def score(task: str, got: dict, want: dict) -> dict:
    """right, wrong (filled, and not what the gold says) and missing (left empty), item by item."""
    n = {"right": 0, "wrong": 0, "missing": 0}
    if task == "glossary":
        exp = {t.lower() for t in want["terms"]}
        found = {t["term"].lower() for t in got.get("terms", [])}
        n["right"], n["missing"], n["wrong"] = len(exp & found), len(exp - found), len(found - exp)
        return n
    for k in ("preconditions", "type", "priority"):
        if k not in want:
            continue
        if not got.get(k):
            n["missing"] += 1
        elif (_close(got[k], want[k]) if k == "preconditions" else got[k] == want[k]):
            n["right"] += 1
        else:
            n["wrong"] += 1
    ws, gs = want.get("steps") or [], got.get("steps") or []
    for i, w in enumerate(ws):
        g = gs[i] if i < len(gs) else None
        for part in ("action", "expected"):
            if part not in w:
                continue
            if not g or not g.get(part):
                n["missing"] += 1
            elif _close(g[part], w[part]):
                n["right"] += 1
            else:
                n["wrong"] += 1
    n["wrong"] += max(0, len(gs) - len(ws))              # steps the gold does not have
    return n


def gold(task: str | None = None) -> list[dict]:
    rows = [json.loads(x) for x in GOLD.read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r for r in rows if task is None or r["task"] == task]


def _want(task: str, row: dict) -> dict:
    return {"terms": row["terms"]} if task == "glossary" else row["fields"]


def _sum(rows: list[dict], key: str) -> dict:
    return {v: sum(r[key][v] for r in rows) for v in ("right", "wrong", "missing")}


def check() -> dict:
    out = {}
    for task in TASKS:
        rows = [{"id": r["id"], "rules": score(task, RULES[task](r["text"]), _want(task, r))} for r in gold(task)]
        out[task] = {"cases": len(rows), **_sum(rows, "rules"), "rows": rows}
    return out


def measure(task: str, name: str, url: str = "", model: str = "") -> dict:
    """The gold set three ways: the rules, the model alone, and the model only where the rules found nothing (the
    only one that can be turned on); kept for qz models enable, like the decision models' numbers."""
    from . import models
    if name != "sie":
        raise ValueError("Extraction models run behind an endpoint: --backend sie --url U --model M.")
    b = SIEExtract(url, model)
    rows, t0 = [], time.time()
    for r in gold(task):
        want, mine = _want(task, r), RULES[task](r["text"])
        data, refused = clean(task, b.ask(r["text"], SCHEMAS[task]))
        rows.append({"id": r["id"], "rules": score(task, mine, want), "model": score(task, data, want),
                     "fallback": score(task, merge(task, mine, data), want), "refused": refused})
    ms = int((time.time() - t0) * 1000 / max(1, len(rows)))
    as_result = lambda key: {"right": _sum(rows, key)["right"], "asked": _sum(rows, key)["missing"], "wrong": _sum(rows, key)["wrong"]}
    out = {"cases": len(rows), "rules_result": as_result("rules"), "backend_result": as_result("model"), "fallback_result": as_result("fallback"),
           "ms_per_case": ms, "rows": rows, "revision": model, "refused": sum(len(r["refused"]) for r in rows)}
    models.record(task, name, model, out)
    return out


# ---------------------------------------------------------------------- command line
def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="qz extract", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    for t in TASKS:
        x = sp.add_parser(t)
        x.add_argument("file")
        x.add_argument("--json", action="store_true")
    x = sp.add_parser("measure")
    x.add_argument("task", choices=TASKS)
    x.add_argument("--backend", default="sie", choices=["sie"])
    x.add_argument("--url", default="")
    x.add_argument("--model", default="")
    x.add_argument("--json", action="store_true")
    sp.add_parser("check")
    a = ap.parse_args(argv)
    try:
        if a.cmd in TASKS:
            text = sys.stdin.read() if a.file == "-" else open(a.file, encoding="utf-8").read()
            res = run(a.cmd, text, project_dir())
            if a.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            elif a.cmd == "glossary":
                for t in res["fields"]["terms"]:
                    print(f"- {t['term']}: {t['definition']}")
                print(f"{len(res['fields']['terms'])} term(s), from {res['via']}." + (f" Refused by the schema: {'; '.join(res['refused'])}." if res["refused"] else ""))
            else:
                print(json.dumps(res["fields"], indent=2, ensure_ascii=False))
                print(f"From {res['via']}." + (f" Refused by the schema: {'; '.join(res['refused'])}." if res["refused"] else ""))
            return 0
        if a.cmd == "check":
            for t, r in check().items():
                print(f"{t}: {r['cases']} cases, the rules: {r['right']} right, {r['missing']} missing, {r['wrong']} wrong.")
            return 0
        from .models import better
        res = measure(a.task, a.backend, a.url, a.model)
        if a.json:
            print(json.dumps(res, indent=2))
            return 0
        n3 = lambda x: f"{x['right']} right, {x['asked']} missing, {x['wrong']} wrong"
        r, b, f = res["rules_result"], res["backend_result"], res["fallback_result"]
        ok, why = better(f, r)
        print(f"{a.task} gold set, {res['cases']} cases, {a.model}, {res['ms_per_case']:,} ms a case.\n  rules alone: {n3(r)}\n  model alone: {n3(b)}"
              f"\n  model only where the rules found nothing: {n3(f)}\n  refused by the schema: {res['refused']}")
        print(("It can be turned on (qz models enable " + a.task + " sie ...): " if ok else "It stays off: ") + why + ".")
        return 0
    except (OSError, ValueError, KeyError) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
