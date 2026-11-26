"""Stage navigation in every lane: back, redo, skip and jump, each recorded with the person's own words and what it
undoes.

A lane's stages are the ones its page records in order (`stage <name>` in skills/qz/lanes/<lane>.md); the deliver lane
uses the AI-DLC stages. A move:

- back <stage>: the run returns to an earlier stage; that stage's records are reopened and only the work built on
  them is marked to redo. If what was reopened ends unchanged, that work goes back to settled.
- redo [<stage>]: the stage (default the current one) runs again, with the same marking.
- skip [<stage>]: the stage (default the current one) is skipped; its unfinished drafts are discarded and the run
  goes to the next stage.
- jump <stage>: forward to a later stage; the current stage's work settles as it stands and the stages in between
  are skipped. A jump to an earlier stage is a move back.

Each move keeps the person's words, who asked, what it undid and what it skipped; the report card names each skipped
stage once. In the deliver lane the AI-DLC engine keeps its own state: the run follows the engine again only when the
engine itself moves on.

  qz stage <name>                                     record the stage the run is in (as before)
  qz stage back|redo|skip|jump [<name>] --why "<the person's words>"
  qz stage moves [--json]                             the moves in this run"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from pathlib import Path

from . import audit, ledger, records
from .util import PLUGIN_ROOT, now

MOVES = ("back", "redo", "skip", "jump")
STAGE_MARK = re.compile(r"`stage ([a-z0-9][a-z0-9-]*)`")


def lane_stages(lane: str) -> list[str]:
    """The stages a lane runs, in order."""
    if lane in ("deliver", "general"):
        return [s for stages in ledger.PHASES.values() for s in stages]
    page = PLUGIN_ROOT / "skills" / "qz" / "lanes" / f"{lane}.md"
    try:
        found = STAGE_MARK.findall(page.read_text(encoding="utf-8"))
    except OSError:
        found = []
    out = []
    for s in found:
        if s not in out:
            out.append(s)
    return out or [s for stages in ledger.PHASES.values() for s in stages]


def order_of(led: dict) -> list[str]:
    """The lane's stages, with any stage the run visited that the lane does not list kept where the run put it."""
    lane = lane_stages(led.get("lane") or "general")
    out = list(lane)
    for s in led.get("order") or []:
        if s not in out and s != "start":
            prev = (led["order"][: led["order"].index(s)] or [None])[-1]
            out.insert(out.index(prev) + 1 if prev in out else len(out), s)
    return out


def _stem(w: str) -> str:
    w = w.lower()
    for suf in ("ings", "ing", "ies", "es", "s", "ed"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def resolve(words: str, stages: list[str], prefer: list[str] | None = None) -> tuple[str | None, list[str]]:
    """The stage a person means: an exact name, or the stage whose name shares the most words (prefer breaks ties,
    for example the stages this run visited). Returns (stage or None, the candidates when it is not clear)."""
    from .midrun import policy
    w = re.sub(r"\b(stage|step|phase|part|bit|the|please|again|and|then|now|first|so|a)\b", " ", str(words or "").lower())
    w = re.split(r"[,.;!?]| and | so | because | then ", w)[0].strip(" -")
    if not w:
        return None, []
    if w.replace(" ", "-") in stages:
        return w.replace(" ", "-"), []
    syn = policy().get("stage_words", {})
    mapped = syn.get(w, w)
    want = {_stem(x) for x in re.split(r"[\s-]+", " ".join(syn.get(t, t) for t in mapped.split())) if x}
    first = _stem(re.split(r"[\s-]+", " ".join(syn.get(t, t) for t in mapped.split()))[0])
    scored = []
    for s in stages:
        parts = [_stem(x) for x in s.split("-")]
        hit = len(want & set(parts))
        if hit:
            scored.append((hit, parts[0] == first, s in (prefer or []), -stages.index(s), s))
    if not scored:
        return None, []
    scored.sort(reverse=True)
    best = [x for x in scored if x[:3] == scored[0][:3]]
    if len(best) == 1:
        return best[0][4], []
    return None, [x[4] for x in best][:5]


def _move_id() -> str:
    return "m-" + uuid.uuid4().hex[:10]


def move(proj: Path, led: dict, kind: str, target: str | None = None, words: str = "", by: str = "") -> dict:
    """Make one move and record it. Raises ValueError with a sentence the person can act on."""
    if kind not in MOVES:
        raise ValueError(f"A move is one of {', '.join(MOVES)}.")
    order = order_of(led)
    cur = led.get("stage") or "start"
    visited = [s for s in led.get("order") or [] if s != "start"]
    tgt = None
    if target:
        tgt, cands = resolve(target, order, visited)
        if tgt is None:
            raise ValueError(f"Which stage is '{target}'? " + (f"It could be {', '.join(cands)}." if cands else f"This lane's stages: {', '.join(order)}."))
    if kind in ("redo", "skip"):
        tgt = tgt or cur
    if kind == "jump" and tgt and cur in order and tgt in order and order.index(tgt) < order.index(cur):
        kind = "back"
    if kind in ("back", "jump") and not tgt:
        raise ValueError(f"Say which stage to go {kind} to. This lane's stages: {', '.join(order)}.")
    if kind == "back" and cur in order and tgt in order and order.index(tgt) > order.index(cur):
        raise ValueError(f"{tgt} comes after {cur}: that is a jump, not a move back.")
    if kind == "jump" or (kind == "skip" and tgt == cur):             # forward past a gate the workflow holds: refused
        dest = tgt if kind == "jump" else _after(order, tgt)
        from . import workflows
        held = workflows.blocking(proj, led, dest) if dest else None
        if held:
            raise ValueError(held)
    by = by or records.who(proj)
    mid = _move_id()
    undone, skipped, settled = [], [], []
    why = f"{by} took the run back to {tgt}" if kind == "back" else f"{by} asked to redo {tgt}"
    if kind in ("back", "redo"):
        undone = records.reopen_stage(proj, led, tgt, mid, why + (f": \"{words.strip()[:120]}\"" if words.strip() else ""))
        to = tgt
    elif kind == "skip":
        skipped = [tgt]
        records.discard(proj, led, [], why=f"stage {tgt} skipped", by=by, stage=tgt)
        to = _after(order, tgt) or cur
        if tgt != cur:
            to = cur
    else:                                                # jump forward
        settled = records.settle(proj, led, cur)
        if cur in order and tgt in order:
            done = set(visited)
            skipped = [s for s in order[order.index(cur) + 1: order.index(tgt)] if s not in done]
        to = tgt
    mv = {"id": mid, "kind": kind, "from": cur, "to": to, "target": tgt, "words": str(words or "").strip()[:500], "by": by, "ts": now(),
          "undoes": [{"id": e["id"], "what": records.describe(e)} for e in undone], "skipped": skipped, "settled": len(settled)}
    led.setdefault("moves", []).append(mv)
    led["moves"] = led["moves"][-50:]
    if to != cur:
        led["stages"].setdefault(to, ledger._stage(now()))
        if to not in led["order"]:
            led["order"].append(to)
        led["stage"] = to
    sk = led.setdefault("skipped", [])
    for s in skipped:
        if s not in sk:
            sk.append(s)
    led["aidlc_seen"] = ledger.aidlc_stage(proj) or led.get("aidlc_seen")
    ledger.save(proj, led)
    audit.append(proj, "STAGE_MOVE", run=led["run_id"], move=kind, frm=cur, to=to, undoes=len(undone), skipped=",".join(skipped),
                 words_sha=hashlib.sha256(mv["words"].encode()).hexdigest()[:16], by=by)
    return mv


def _after(order: list[str], stage: str) -> str | None:
    if stage in order and order.index(stage) + 1 < len(order):
        return order[order.index(stage) + 1]
    return None


def describe(mv: dict) -> str:
    head = {"back": f"back from {mv['from']} to {mv['to']}", "redo": f"redo {mv['target']}", "skip": f"skip {mv['target']}",
            "jump": f"jump from {mv['from']} to {mv['to']}"}[mv["kind"]]
    tail = []
    if mv["undoes"]:
        tail.append("to redo: " + "; ".join(u["what"] for u in mv["undoes"]))
    if mv["skipped"] and mv["kind"] == "jump":
        tail.append("skipped: " + ", ".join(mv["skipped"]))
    return head + (f" ({' · '.join(tail)})" if tail else "")


def forward(proj: Path, led: dict, stage: str) -> None:
    """The run went forward to a stage by the ordinary route (the stage tool, the AI-DLC engine): the stages it
    left behind settle."""
    order = order_of(led)
    cur = led.get("stage")
    if cur and stage in order and cur in order and order.index(stage) > order.index(cur):
        records.settle(proj, led, cur)


def main(argv: list[str]) -> int:
    import argparse
    import sys
    from .util import project_dir
    ap = argparse.ArgumentParser(prog="qz stage", description="Record the run's stage, or a move the person asked for.")
    ap.add_argument("name", help="a stage name, or back, redo, skip, jump, moves")
    ap.add_argument("target", nargs="?")
    ap.add_argument("--why", default="", help="the person's own words")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    proj = project_dir()
    led = ledger.load(proj)
    if a.name == "moves":
        mv = led.get("moves") or []
        if a.json:
            print(json.dumps(mv, indent=2, ensure_ascii=False))
        else:
            print("\n".join(f"- {m['ts'][:16].replace('T', ' ')} {describe(m)}" + (f": \"{m['words']}\"" if m["words"] else "") for m in mv) or "No moves in this run.")
        return 0
    if a.name in MOVES:
        try:
            mv = move(proj, led, a.name, a.target, a.why)
        except ValueError as e:
            sys.exit(str(e))
        print(f"Recorded: {describe(mv)}. Stage now {led['stage']}.")
        return 0
    from . import workflows
    held = workflows.blocking(proj, led, a.name)
    if held:
        print(held, file=sys.stderr)
        return 2
    forward(proj, led, a.name)
    if ledger.set_stage(led, a.name):
        ledger.save(proj, led)
        audit.append(proj, "STAGE", run=led["run_id"], stage=a.name)
    print(f"Recorded: stage {led['stage']}")
    return 0
