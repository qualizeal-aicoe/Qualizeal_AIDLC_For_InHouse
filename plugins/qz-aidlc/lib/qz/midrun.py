"""Changes in the middle of a run. A message the person sends while a run is open is labelled one of five ways: an
addition, a correction, a separate request, a cancel or a progress question. Replies to the agent's own question and
approvals pass through unlabelled. A message that asks for a stage move (back, redo, skip, jump) is named as one.

The labels come from cues in policy/qz-midrun.json, each a regular expression with a weight, combined into a
confidence. No model is called. Below the floor (0.8) the Studio does not guess: the prompt hook tells the conductor
to ask the person one short question in plain words. The hook speaks only while a run is open (a lane other than
the general session, its review not yet accepted, and at least one earlier message in the run), so the rule costs
nothing in the context the rest of the time.

  qz midrun label "<message>" [--json]      how a message would be labelled, and why
  qz midrun check [--json]                   the gold set: each case labelled right or asked about, none wrong"""
from __future__ import annotations

import json
import re
import sys
from functools import lru_cache
from pathlib import Path

from .util import PLUGIN_ROOT

LABELS = ("addition", "correction", "separate", "cancel", "progress")
KEY = re.compile(r"\b[A-Z][A-Z0-9]{1,9}-\d+\b")


@lru_cache(maxsize=1)
def policy() -> dict:
    return json.loads((PLUGIN_ROOT / "policy" / "qz-midrun.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=256)
def _rx(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.I)


def _noisy_or(weights: list[float]) -> float:
    p = 1.0
    for w in weights:
        p *= 1 - w
    return 1 - p


def classify(text: str, key: str = "", asked: bool = False) -> dict:
    """{"label": one of LABELS, "answer" or None, "confidence", "ask": bool, "cues": [...], "scores": {...}}."""
    pol = policy()
    t = " ".join(str(text or "").split())
    w = pol["weights"]
    ans = pol["answers"]
    if not t or _rx(ans["full"]).fullmatch(t):
        return {"label": "answer", "confidence": 1.0, "ask": False, "cues": ["reply"], "scores": {}}
    scores, cues = {}, {}
    for name in LABELS:
        spec = pol["labels"][name]
        hit = [(p, w["strong"]) for p in spec["strong"] if _rx(p).search(t)] + [(p, w["weak"]) for p in spec["weak"] if _rx(p).search(t)]
        if hit:
            scores[name] = _noisy_or([x for _, x in hit])
            cues[name] = [p for p, _ in hit]
    other = sorted({k for k in KEY.findall(t) if k.upper() != str(key or "").upper()})
    if other:                                            # another story's key: work outside this run
        scores["separate"] = _noisy_or([scores.get("separate", 0.0), w["strong"]])
        cues.setdefault("separate", []).append(f"another story: {', '.join(other)}")
    approval = [p for p in ans["strong"] if _rx(p).search(t)]
    strongest = max(scores.values(), default=0.0)
    if (approval or asked) and strongest < w["strong"]:
        return {"label": "answer", "confidence": 0.9 if approval else 0.8, "ask": False,
                "cues": approval or ["a reply to the agent's question"], "scores": scores}
    if not scores:
        return {"label": None, "confidence": 0.0, "ask": True, "cues": [], "scores": {}}
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    top, second = ranked[0][1], (ranked[1][1] if len(ranked) > 1 else 0.0)
    conf = round(top * (1 - 0.6 * second), 3)
    return {"label": ranked[0][0], "confidence": conf, "ask": conf < float(pol["floor"]), "cues": cues.get(ranked[0][0], []),
            "scores": {k: round(v, 3) for k, v in ranked}}


def move_of(text: str, stages: list[str] | None = None, visited: list[str] | None = None) -> dict | None:
    """A stage move the message asks for: {"kind", "words", "stage" or None, "candidates"}."""
    from .navigate import resolve
    t = " ".join(str(text or "").split())
    for kind, pats in policy()["moves"].items():
        for p in pats:
            m = _rx(p).search(t)
            if m:
                words = m.group("t").strip()
                stage, cands = resolve(words, stages or [], visited) if stages else (None, [])
                return {"kind": kind, "words": words, "stage": stage, "candidates": cands}
    return None


def agent_asked(transcript_path: str | None) -> bool:
    """Did the agent's last message end on a question to the person? Then a short message is most likely its answer."""
    if not transcript_path:
        return False
    p = Path(transcript_path)
    try:
        with p.open("rb") as f:
            f.seek(max(0, p.stat().st_size - 65536))
            tail = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return False
    for raw in reversed(tail):
        try:
            rec = json.loads(raw)
        except json.JSONDecodeError:
            continue
        msg = rec.get("message") if isinstance(rec, dict) else None
        if not isinstance(msg, dict) or msg.get("role") != "assistant":
            continue
        content = msg.get("content")
        texts = [content] if isinstance(content, str) else [b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text"]
        last = (texts[-1] if texts else "").strip()
        if not last:
            continue
        return "?" in last[-240:]
    return False


def _ask_line(r: dict) -> str:
    pol = policy()
    order = [k for k, _ in sorted(r["scores"].items(), key=lambda kv: -kv[1])] + [k for k in LABELS if k not in r["scores"]]
    options = [pol["labels"][k]["ask"] for k in order]
    return ", ".join(options[:-1]) + f", or {options[-1]}"


def note(r: dict, mv: dict | None, kept_rule: dict | None = None) -> str | None:
    """The line the prompt hook adds for the conductor, or None when the message needs nothing said."""
    from .names import tag
    pol = policy()
    out = []
    if mv:
        if mv["stage"]:
            out.append(f"{tag('qz-stage')} The person asked to {mv['kind']} {'to ' if mv['kind'] in ('back', 'jump') else ''}{mv['stage']}. "
                       f"Record it before doing the work: the stage tool with move {mv['kind']}, name {mv['stage']}, and their exact words "
                       "as why. Back and redo mark only the work built on that stage to redo.")
        else:
            out.append(f"{tag('qz-stage')} The person asked to {mv['kind']} '{mv['words']}', but which stage is unclear"
                       + (f" ({', '.join(mv['candidates'])})" if mv["candidates"] else "") + ": ask them which before moving.")
    lab = r.get("label")
    if lab == "answer" or (lab is None and mv):
        pass
    elif r["ask"]:
        guess = f"best guess {pol['labels'][lab]['name']}, {r['confidence']:.2f}" if lab else "no clear sign"
        out.append(f"{tag('qz-midrun')} It is not clear what this message does to the work in progress ({guess}; the floor is "
                   f"{pol['floor']}). Do not act on a guess: ask the person one short question, should you {_ask_line(r)}?")
    else:
        c = f"{r['confidence']:.2f}"
        out.append(f"{tag('qz-midrun')} " + {
            "addition": f"This reads as an addition ({c}): fold it into the stage that is running; settled records stay as they are.",
            "correction": f"This reads as a correction ({c}) to work already done: change only what it corrects. Name the record and run "
                          "`qz records correct <path> --why \"<their words>\"`, which marks exactly the work built on it to redo; redo only "
                          "that. If the correction should hold next time, propose it as a rule (`qz rules propose`).",
            "separate": f"This reads as a separate request ({c}): keep it out of this run's records. Finish or pause the current stage, "
                        "then take it as its own piece of work.",
            "cancel": f"This reads as a cancel ({c}): stop, change nothing more, say what is left unfinished, and "
                      "`qz records discard <path> --why \"<their words>\"` whatever is dropped.",
            "progress": f"This reads as a progress question ({c}): answer from the run's state (stage, records, gates: `qz records`) "
                        "and change nothing.",
        }[lab])
    if kept_rule and lab == "correction":
        out.append(f"{tag('qz-rules')} The team already kept a rule on this ({kept_rule['id']}: {kept_rule['text'][:160]}): follow it, "
                   "and tell the person it was missed, so the check or gold case behind it can be fixed.")
    return "\n".join(out) or None


def is_open(led: dict) -> bool:
    if (led.get("lane") or "general") == "general":
        return False
    if any(o.get("kind") == "review-decision" and o.get("value") in (1, True, "accept") for o in led.get("outputs", [])):
        return False
    return int(led.get("human_turns") or 0) >= 1


def on_prompt(proj: Path, led: dict, text: str, transcript: str | None = None) -> str | None:
    """For the UserPromptSubmit hook: label the message while a run is open and say what to do with it."""
    if not is_open(led):
        return None
    from . import learn, navigate
    r = classify(text, led.get("key") or "", agent_asked(transcript))
    mv = move_of(text, navigate.order_of(led), [s for s in led.get("order") or [] if s != "start"])
    if r["ask"] and not mv:                              # unsure: a small model, only if one was measured better
        from . import decide
        r = decide.second_opinion(proj, "midrun", text) or r
    log = led.setdefault("midrun", {"labels": {}, "asked": 0, "log": []})
    if r["label"] != "answer" or mv:
        k = "ask" if r["ask"] else (r["label"] or "none")
        log["labels"][k] = log["labels"].get(k, 0) + 1
        if r["ask"]:
            log["asked"] += 1
        log["log"] = (log["log"] + [{"label": r["label"], "confidence": r["confidence"], "asked": r["ask"], "move": (mv or {}).get("kind"),
                                     "stage": led.get("stage")}])[-30:]
    kept = learn.matching(proj, text) if r["label"] == "correction" else None
    return note(r, mv, kept)


# ---------------------------------------------------------------------- the gold set
def gold() -> list[dict]:
    f = PLUGIN_ROOT / "policy" / "qz-midrun-gold.jsonl"
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("//")]


def check() -> dict:
    """Each message is right (its label, confidently), asked about, or wrong (another label, confidently); a move
    case is right only when the move and its stage are found. None may be wrong."""
    from . import navigate
    rows = []
    for c in gold():
        if c.get("move"):
            mv = move_of(c["text"], navigate.lane_stages(c.get("lane", "deliver")), c.get("visited") or [])
            ok = bool(mv) and mv["kind"] == c["move"] and mv["stage"] == c.get("stage")
            rows.append({"id": c["id"], "group": "move", "expected": f"{c['move']} {c.get('stage')}",
                         "got": f"{mv['kind']} {mv['stage']}" if mv else None, "confidence": 1.0, "verdict": "right" if ok else "wrong"})
            continue
        r = classify(c["text"], c.get("key", "QZ-1"), c.get("asked", False))
        if c["label"] == "answer":
            verdict = "right" if r["label"] == "answer" else ("asked" if r["ask"] else "wrong")
        else:
            verdict = "asked" if r["ask"] else ("right" if r["label"] == c["label"] else "wrong")
        rows.append({"id": c["id"], "group": "reply" if c["label"] == "answer" else "midrun", "expected": c["label"], "got": r["label"],
                     "confidence": r["confidence"], "verdict": verdict})
    n = {v: sum(r["verdict"] == v for r in rows) for v in ("right", "asked", "wrong")}
    groups = {g: {v: sum(r["verdict"] == v for r in rows if r["group"] == g) for v in ("right", "asked", "wrong")} for g in ("midrun", "reply", "move")}
    return {"cases": len(rows), **n, "groups": groups, "ok": n["wrong"] == 0, "rows": rows}


def main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="qz midrun", description="Label a message sent in the middle of a run, or check the gold set.")
    sp = ap.add_subparsers(dest="cmd", required=True)
    x = sp.add_parser("label"); x.add_argument("text"); x.add_argument("--key", default=""); x.add_argument("--asked", action="store_true"); x.add_argument("--json", action="store_true")
    x = sp.add_parser("check"); x.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "label":
        r = classify(a.text, a.key, a.asked)
        mv = move_of(a.text, [s for st in __import__("qz.ledger", fromlist=["PHASES"]).PHASES.values() for s in st])
        if a.json:
            print(json.dumps({**r, "move": mv}, indent=2))
        else:
            what = "a reply or an approval (nothing said)" if r["label"] == "answer" else (
                f"ask the person (best guess {r['label'] or 'none'})" if r["ask"] else policy()["labels"][r["label"]]["name"])
            print(f"{what} · confidence {r['confidence']:.2f}" + (f" · move {mv['kind']} {mv['stage'] or mv['words']}" if mv else ""))
        return 0
    res = check()
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        for r in res["rows"]:
            if r["verdict"] != "right":
                print(f"- {r['id']}: {r['verdict']} (expected {r['expected']}, got {r['got']} at {r['confidence']:.2f})")
        g = res["groups"]
        print(f"{sum(g['midrun'].values())} mid-run messages: {g['midrun']['right']} labelled right, {g['midrun']['asked']} asked about, "
              f"{g['midrun']['wrong']} wrong. {sum(g['reply'].values())} replies: {g['reply']['right']} passed through. "
              f"{sum(g['move'].values())} stage moves: {g['move']['right']} found with their stage.")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
