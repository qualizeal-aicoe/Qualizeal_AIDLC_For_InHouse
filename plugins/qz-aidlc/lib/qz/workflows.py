"""Workflow profiles: one per kind of work (express, bug fix, refactor, feature, infrastructure, security patch, proof
of concept, MVP, enterprise, workshop), each naming the stages a lane runs, how deep (run, light or skip), and which
gates hold. The data is policy/qz-workflows.json.

A run gets its profile when it starts, from the person's own words (the request they typed, kept on this machine
only) by the rules there: a profile they name wins, then the strong cues, then the weak ones, and below the floor the
Studio asks them instead of guessing. The plan is shown before the first stage. The person can change the profile at
any time; the stages already finished stay finished, and gates already approved stay approved.

A gate holds before the first stage of the kinds it names. Entering that stage, or any later one, is refused until a
person approves the gate: `qz gate approve`, which the guard puts to the person (in a tool that cannot ask, they run it
themselves). A sensor a team makes blocking at a gate (qz sensors) must pass first. Two gates hold in every profile: a
person merges, and in a project with a gold set the gold set passes before anything ships. In the deliver lane the
AWS AI-DLC engine runs its own plan and gates: the run passes it the matching plan (`/aidlc <plan>`).

  qz workflow list                                 the profiles, what each is for
  qz workflow pick "<request>" [--lane L] [--json] which profile the words give, and why, or the question to ask
  qz workflow show <name> [--lane L]               a profile's plan for a lane
  qz workflow plan [--json]                        this run's plan: its stages, their depth, its gates and where each holds
  qz workflow set <name> --why "<their words>"     change this run's profile (the guard asks the person first)
  qz workflow check [--json]                       the gold set: each request given its profile or asked about, none wrong
  qz gate list [--json]                            this run's gates: approved, open, or not in this lane
  qz gate approve <gate> --why "<their words>"     a person's approval (the guard asks them first)"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

from . import audit
from .util import PLUGIN_ROOT, identity, now, qz_dir

ORDER = ("express", "bug-fix", "refactor", "feature", "infrastructure", "security-patch", "poc", "mvp", "enterprise", "workshop")
DEPTHS = ("run", "light", "skip")
# A lane with no cue in the request takes its usual profile; a lane missing here asks.
LANE_DEFAULT = {"deck": "feature", "bid": "feature", "design": "feature", "demo": "feature", "office": "feature", "spec": "feature"}
NO_WORKFLOW = {"general", "kf", "report", "mentor", "project", "publish", "knowledge"}


@lru_cache(maxsize=1)
def policy() -> dict:
    return json.loads((PLUGIN_ROOT / "policy" / "qz-workflows.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=512)
def _rx(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.I)


def _named(names: tuple[str, ...]) -> re.Pattern:
    n = "|".join(names)
    return _rx(rf"\b(?:use|run|pick|choose|as|with|on|via|this is|it'?s|treat (?:it|this) as)\s+(?:(?:the|an?|our)\s+)?(?:{n})\b"
               rf"|\b(?:{n})\s+(?:workflow|profile|plan)\b")


def _noisy_or(ws: list[float]) -> float:
    p = 1.0
    for w in ws:
        p *= 1 - w
    return 1 - p


def kind_of(stage: str) -> str | None:
    for kind, stages in policy()["kinds"].items():
        if stage in stages:
            return kind
    return None


def pick(text: str, lane: str | None = None) -> dict:
    """{"profile" or None, "confidence", "ask", "candidates", "cues", "by": named|strong|weak|lane default|none}."""
    pol, t = policy(), " ".join(str(text or "").split())
    w = pol["weights"]
    tiers: dict[str, dict[str, list[tuple[str, float]]]] = {"named": {}, "strong": {}, "weak": {}}
    for name in ORDER:
        spec = pol["profiles"][name]
        if spec.get("named") and _named(tuple(spec["named"])).search(t):
            tiers["named"].setdefault(name, []).append((f"named: {name}", w["named"]))
        for tier in ("strong", "weak"):
            for p in spec.get(tier, []):
                m = _rx(p).search(t)
                if m:
                    tiers[tier].setdefault(name, []).append((m.group(0), w[tier]))
    for tier in ("named", "strong", "weak"):
        hits = tiers[tier]
        if not hits:
            continue
        scores = {k: _noisy_or([x for _, x in v]) for k, v in hits.items()}
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], ORDER.index(kv[0])))
        top, second = ranked[0][1], (ranked[1][1] if len(ranked) > 1 else 0.0)
        conf = round(top * (1 - 0.6 * second), 3)
        ask = conf < float(pol["floor"])
        return {"profile": None if ask else ranked[0][0], "confidence": conf, "ask": ask, "by": tier,
                "candidates": [k for k, _ in ranked[:3]], "cues": {k: [c for c, _ in v] for k, v in hits.items()}}
    if lane in LANE_DEFAULT:
        return {"profile": LANE_DEFAULT[lane], "confidence": 0.5, "ask": False, "by": "lane default", "candidates": [LANE_DEFAULT[lane]], "cues": {}}
    return {"profile": None, "confidence": 0.0, "ask": True, "by": "none", "candidates": ["feature", "bug-fix", "express"], "cues": {}}


def has_gold(proj: Path | None) -> bool:
    return bool(proj) and any(Path(proj).glob("evals/gold*.jsonl"))


def _stages(lane: str) -> list[str]:
    from .navigate import lane_stages
    return lane_stages(lane)


def plan(profile: str, lane: str, proj: Path | None = None) -> dict:
    """The stages a lane runs under a profile, each with its depth, and where each gate holds."""
    pol = policy()
    spec = pol["profiles"][profile]
    stages = []
    for s in _stages(lane):
        kind = kind_of(s)
        depth = spec.get("stages", {}).get(s) or ("run" if kind in (None, "init") else spec["depth"].get(kind, "run"))
        stages.append({"stage": s, "kind": kind or "lane", "depth": depth})
    held = list(dict.fromkeys(spec.get("gates", []) + pol["always"]))
    gates = []
    for g in held:
        info = pol["gates"][g]
        if info.get("when") == "evals" and not has_gold(proj):
            gates.append({"gate": g, "what": info["what"], "at": None, "note": "no gold set in this project"})
            continue
        if info.get("by") == "the guard":
            gates.append({"gate": g, "what": info["what"], "at": None, "note": "held by the guard in every lane"})
            continue
        at = next((x["stage"] for x in stages if x["depth"] != "skip" and
                   (x["stage"] in info.get("before", []) or x["kind"] in info.get("before_kinds", []))), None)
        gates.append({"gate": g, "what": info["what"], "at": at,
                      "note": "AWS AI-DLC's own gate" if lane == "deliver" else ("" if at else "not in this lane")})
    return {"profile": profile, "title": spec["title"], "for": spec["for"], "lane": lane, "aws_plan": spec.get("aws_plan"),
            "note": spec.get("note", ""), "stages": stages, "gates": gates}


def summary(p: dict) -> str:
    """One paragraph a person reads before the first stage."""
    run = [s["stage"] for s in p["stages"] if s["depth"] == "run"]
    light = [s["stage"] for s in p["stages"] if s["depth"] == "light"]
    skip = [s["stage"] for s in p["stages"] if s["depth"] == "skip"]
    gates = "; ".join(f"{g['gate']}" + (f" before {g['at']}" if g["at"] else f" ({g['note']})") for g in p["gates"])
    out = [f"Workflow {p['profile']} ({p['for']})."]
    if p["lane"] == "deliver" and p.get("aws_plan"):
        out.append(f"Start AWS AI-DLC on its {p['aws_plan']} plan: /aidlc {p['aws_plan']} <the request>.")
    out.append(f"Stages: {', '.join(run) or 'none'} in full" + (f"; {', '.join(light)} light" if light else "")
               + (f"; skipped: {', '.join(skip)}" if skip else "") + ".")
    out.append(f"Gates: {gates}.")
    if p.get("note"):
        out.append(p["note"])
    return " ".join(out)


# ---------------------------------------------------------------- the run's profile and its gates

def _qz() -> str:
    return f'uv run -q --no-project --python ">=3.11,<3.14" python -I -B -X utf8 "{PLUGIN_ROOT / "scripts" / "qz.py"}"'


def prompt_file(proj: Path) -> Path:
    return qz_dir(proj) / "scratch" / "prompt.txt"


def remember_prompt(proj: Path, text: str) -> None:
    """The person's latest request, so the run it starts can take its profile from their words. Kept in the
    project's scratch folder, which git ignores; the ledger keeps only the cues that matched."""
    try:
        f = prompt_file(proj)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(str(text or "")[:2000], encoding="utf-8")
    except OSError:
        pass


def at_start(proj: Path, led: dict, title: str = "") -> str:
    """Pick the new run's profile from the person's words and say what was picked, or what to ask."""
    lane = led.get("lane") or "general"
    if lane in NO_WORKFLOW:
        return ""
    try:
        words = prompt_file(proj).read_text(encoding="utf-8")
    except OSError:
        words = ""
    r = pick(f"{words} {title}".strip(), lane)
    if r["ask"]:
        led["workflow"] = {"name": None, "asked": r["candidates"], "ts": now()}
        opts = "; ".join(f"{c} ({policy()['profiles'][c]['for']})" for c in r["candidates"])
        return (f"Workflow: not clear from the request. Ask the person which fits: {opts}. Then run: "
                f'{_qz()} workflow set <name> --why "<their words>"')
    record(proj, led, r["profile"], by="rule", why=", ".join(c for v in r["cues"].values() for c in v)[:200] or r["by"])
    return summary(plan(r["profile"], lane, proj)) + f' To change it: {_qz()} workflow set <name> --why "<their words>".'


def record(proj: Path, led: dict, name: str, by: str, why: str) -> dict:
    prev = (led.get("workflow") or {}).get("name")
    cur = led.get("stage")
    kept = [s for s in led.get("order") or [] if s not in ("start", cur)]
    wf = led.setdefault("workflow", {})
    wf.setdefault("history", []).append({"ts": now(), "from": prev, "to": name, "by": by, "why": why, "kept": kept})
    wf.update(name=name, ts=now(), by=by, why=why)
    wf.pop("asked", None)
    audit.append(proj, "WORKFLOW_SET", run=led.get("run_id"), workflow=name, previous=prev or "", by=by)
    return wf


def approved(proj: Path, led: dict) -> set[str]:
    """The gates approved in this run: each in the ledger and on the audit chain, so neither alone can claim one."""
    mine = {a["gate"] for a in led.get("gate_approvals") or []}
    chain = set()
    f = audit.chain_file(proj)
    for line in f.read_text(encoding="utf-8").splitlines() if f.exists() else []:
        if '"GATE_APPROVED"' in line:
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("run") == led.get("run_id"):
                chain.add(rec.get("gate"))
    return mine & chain


def blocking(proj: Path, led: dict, stage: str) -> str | None:
    """Why entering this stage is refused, or None. Only a run with a profile, outside the deliver lane, is held."""
    name = (led.get("workflow") or {}).get("name")
    lane = led.get("lane") or "general"
    if not name or lane == "deliver" or lane in NO_WORKFLOW:
        return None
    p = plan(name, lane, proj)
    order = [s["stage"] for s in p["stages"]]
    if stage not in order:
        return None
    done = approved(proj, led)
    for g in p["gates"]:
        if g["at"] and g["gate"] not in done and order.index(stage) >= order.index(g["at"]):
            return (f"The {g['gate']} gate holds before {g['at']} in the {name} workflow: {g['what']}. Show the person what it "
                    f'covers; when they approve, run: {_qz()} gate approve {g["gate"]} --why "<their words>"')
    return None


def approve(proj: Path, led: dict, gate: str, why: str) -> dict:
    name = (led.get("workflow") or {}).get("name")
    if not name:
        return {"ok": False, "why": "this run has no workflow profile: `qz workflow set <name>` first"}
    p = plan(name, led.get("lane") or "general", proj)
    g = next((x for x in p["gates"] if x["gate"] == gate), None)
    if not g:
        return {"ok": False, "why": f"the {name} workflow holds no {gate!r} gate; it holds {', '.join(x['gate'] for x in p['gates'])}"}
    if not g["at"]:
        return {"ok": False, "why": f"the {gate} gate is {g['note']}; nothing to approve here"}
    if not str(why).strip():
        return {"ok": False, "why": "--why takes the person's own words: an approval without them is not one"}
    from . import sensors
    stops = sensors.blocking(proj, gate)
    if stops:
        return {"ok": False, "why": f"a sensor the team made blocking at the {gate} gate fails: " + "; ".join(stops)}
    check = policy()["gates"][gate].get("check")
    if check:
        r = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(PLUGIN_ROOT / "scripts" / "qz.py"), *check], cwd=proj,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
        if r.returncode != 0:
            return {"ok": False, "why": f"`qz {' '.join(check)}` did not pass: " + (r.stdout + r.stderr).strip()[-400:]}
    who = identity(proj)
    rec = {"gate": gate, "ts": now(), "stage": led.get("stage"), "by": who.get("email") or who.get("name") or "", "why": why[:300]}
    led.setdefault("gate_approvals", []).append(rec)
    audit.append(proj, "GATE_APPROVED", run=led.get("run_id"), gate=gate, workflow=name, by=rec["by"])
    from . import attest                                  # what the approval covers, byte for byte (qz attest)
    rec["receipt"] = attest.receipt(proj, led, gate, rec["by"])
    return {"ok": True, **rec}


def gold_check(path: Path | None = None) -> dict:
    """Each request in the gold set given its profile, or asked about: a wrong profile is a defect, an extra question
    is counted."""
    f = path or PLUGIN_ROOT / "policy" / "qz-workflows-gold.jsonl"
    right, asked_extra, wrong, n = 0, [], [], 0
    for line in f.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        c = json.loads(line)
        n += 1
        r = pick(c["text"], c.get("lane"))
        got = "ask" if r["ask"] else r["profile"]
        if got == c["profile"]:
            right += 1
        elif got == "ask":
            asked_extra.append({"id": c["id"], "expected": c["profile"]})
        else:
            wrong.append({"id": c["id"], "text": c["text"], "expected": c["profile"], "got": got, "cues": r["cues"]})
    return {"cases": n, "right": right, "asked": asked_extra, "wrong": wrong, "ok": not wrong and right == n}


def main(argv: list[str], gate: bool = False) -> int:
    import argparse
    from . import ledger
    from .util import project_dir
    ap = argparse.ArgumentParser(prog="qz gate" if gate else "qz workflow", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    if gate:
        sub.add_parser("list").add_argument("--json", action="store_true")
        x = sub.add_parser("approve")
        x.add_argument("gate")
        x.add_argument("--why", default="")
    else:
        sub.add_parser("list")
        x = sub.add_parser("pick")
        x.add_argument("text")
        x.add_argument("--lane")
        x.add_argument("--json", action="store_true")
        x = sub.add_parser("show")
        x.add_argument("name", choices=ORDER)
        x.add_argument("--lane", default="build")
        sub.add_parser("plan").add_argument("--json", action="store_true")
        x = sub.add_parser("set")
        x.add_argument("name", choices=ORDER)
        x.add_argument("--why", default="")
        sub.add_parser("check").add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not gate and a.cmd == "list":
        for n in ORDER:
            s = policy()["profiles"][n]
            print(f"{n:15} {s['for']}; gates: {', '.join(s['gates'] + policy()['always'])}")
        return 0
    if not gate and a.cmd == "pick":
        r = pick(a.text, a.lane)
        print(json.dumps(r, indent=2) if a.json else
              (f"Ask the person: {', '.join(r['candidates'])} (confidence {r['confidence']})" if r["ask"]
               else f"{r['profile']} (by {r['by']}, confidence {r['confidence']}): {'; '.join(c for v in r['cues'].values() for c in v)}"))
        return 0
    if not gate and a.cmd == "show":
        print(summary(plan(a.name, a.lane, project_dir())))
        return 0
    if not gate and a.cmd == "check":
        r = gold_check()
        if a.json:
            print(json.dumps(r, indent=2))
        else:
            print(f"Workflow profiles: {r['right']} of {r['cases']} given the right profile or asked about"
                  + (f"; {len(r['asked'])} asked that the gold set expects picked" if r["asked"] else "")
                  + (f"; {len(r['wrong'])} wrong" if r["wrong"] else ""))
            for x in r["wrong"]:
                print(f"  wrong: {x['id']}: {x['expected']} expected, {x['got']} picked ({x['cues']})")
            for x in r["asked"]:
                print(f"  asked: {x['id']} ({x['expected']} expected)")
        return 0 if r["ok"] else 1
    proj = project_dir()
    led = ledger.load(proj)
    name = (led.get("workflow") or {}).get("name")
    if not gate and a.cmd == "plan":
        if not name:
            print("This run has no workflow profile." + (f" It asked: {', '.join(led['workflow']['asked'])}." if (led.get("workflow") or {}).get("asked") else ""))
            return 0
        p = plan(name, led.get("lane") or "general", proj)
        print(json.dumps(p, indent=2) if a.json else summary(p))
        return 0
    if not gate and a.cmd == "set":
        if not a.why.strip():
            sys.exit("--why takes the person's own words: the profile changes because they asked")
        wf = record(proj, led, a.name, by=identity(proj).get("email") or "person", why=a.why[:300])
        ledger.save(proj, led)
        kept = wf["history"][-1]["kept"]
        print(f"Workflow now {a.name}" + (f"; finished stages kept: {', '.join(kept)}" if kept else "") + ".")
        print(summary(plan(a.name, led.get("lane") or "general", proj)))
        return 0
    if gate and a.cmd == "list":
        if not name:
            print("This run has no workflow profile, so no gate of one holds.")
            return 0
        done = approved(proj, led)
        p = plan(name, led.get("lane") or "general", proj)
        rows = [{**g, "state": "approved" if g["gate"] in done else ("open" if g["at"] else g["note"])} for g in p["gates"]]
        print(json.dumps(rows, indent=2) if a.json else
              "\n".join(f"{r['gate']:16} {r['state']:12} {('before ' + r['at']) if r['at'] else ''}  {r['what']}" for r in rows))
        return 0
    r = approve(proj, led, a.gate, a.why)
    if not r["ok"]:
        print(f"Not approved: {r['why']}", file=sys.stderr)
        return 2
    ledger.save(proj, led)
    print(f"Approved: the {a.gate} gate, by {r['by'] or 'the person'}, at {r['stage']}. Receipt {r['receipt']['seq']}: "
          f"{r['receipt']['files']} file(s) as they stand now (qz attest checks what lands against it).")
    return 0
