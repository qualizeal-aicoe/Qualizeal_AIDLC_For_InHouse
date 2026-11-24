"""The learning loop: a correction a person makes at a gate becomes a proposed rule for the project or the team, so the
same correction is never needed twice.

A proposal is checked against the rules already kept and the team's live decisions (docs/decisions/) before anything
is kept: a rule that would undo a decision is refused with the decision named, and one that contradicts a kept rule
is refused with that rule named. A rule is kept only with the person's yes (the guard asks), applies from the next
stage, and where one fits it becomes something that fails a change that breaks it: a check over the files (a pattern
that must never appear, or must appear) or a gold case added to the project's gold set (evals/gold.jsonl).

Rules live in .qz/rules.jsonl, committed and reviewed like code. Team rules are also published to the team view
(`qz team publish`), where the CoE's other repositories read them.

  qz rules propose "<rule>" [--scope project|team] [--gate "<what was being approved>"]
                   [--forbid REGEX | --require REGEX] [--in GLOB] [--gold '<case json>' | --gold-file F]
  qz rules keep <id>                    the person's yes; the guard asks before it runs
  qz rules list [--all] [--json]
  qz rules check [--base REF] [--json]  every kept rule's check over the files (or the files changed since REF)
  qz rules retire <id> --why "<words>"
Standard library only; no model."""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
import uuid
from pathlib import Path

from .util import identity, now, project_dir, qz_dir

FILE = ".qz/rules.jsonl"
NEG = re.compile(r"\b(never|do not|don'?t|must not|mustn'?t|no longer|avoid|without|not allowed|forbidden|stop)\b", re.I)
TICKS = re.compile(r"`([^`\n]{2,80})`")
NUM = re.compile(r"(?<![\w.])(\d+(?:[.,]\d+)?)\s*(%|percent|days?|hours?|minutes?|seconds?|ms|mb|gb|tokens?)?", re.I)
STOP = set("the a an and or of to in on for with by at from that this these those is are be been was were it its as into than then "
           "must should never always only do not don't use using used make sure when where which who what all any each every per "
           "rule rules project team our we you they them their there here also just more less most least can could would will".split())
CODE_GLOB = "*.py,*.ts,*.tsx,*.js,*.jsx,*.mjs,*.cs,*.go,*.java,*.kt,*.rb,*.rs,*.sql"
SKIP_DIRS = {".git", ".qz", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "bin", "obj", "target", ".next", "coverage"}
CAP = 1000


# ---------------------------------------------------------------------- the file
def path(proj: Path) -> Path:
    qz_dir(proj)
    return Path(proj) / FILE


def load(proj: Path) -> list[dict]:
    try:
        lines = path(proj).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(r, dict) and r.get("id"):
            out.append(r)
    return out


def save(proj: Path, rules: list[dict]) -> None:
    f = path(proj)
    tmp = f.with_suffix(".jsonl.tmp")
    tmp.write_text("".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in sorted(rules, key=lambda r: r["id"])), encoding="utf-8")
    tmp.replace(f)


def kept(proj: Path) -> list[dict]:
    return [r for r in load(proj) if r.get("status") == "kept"]


# ---------------------------------------------------------------------- reading a rule
def words(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}", TICKS.sub(" ", text or "").lower()):
        w = w.strip("-_")
        if w and w not in STOP:
            out.add(w[:-1] if len(w) > 4 and w.endswith("s") else w)
    return out


def spans(text: str) -> list[str]:
    return [s.strip().lower() for s in TICKS.findall(text or "") if len(s.strip()) >= 2]


def numbers(text: str) -> set[str]:
    return {m.group(1).replace(",", "") for m in NUM.finditer(TICKS.sub(" ", text or "")) if m.group(1) not in ("0", "1")}


def negative(text: str) -> bool:
    return bool(NEG.search(TICKS.sub(" ", text or "")))


def _same(a: str, b: str) -> bool:
    a, b = a.strip().lower(), b.strip().lower()
    return a == b or (len(a) >= 3 and a in b) or (len(b) >= 3 and b in a)


def conflicts(proj: Path, text: str, scope: str = "project") -> list[dict]:
    """What this rule would contradict: a live team decision, or a rule already kept. Each with what and why."""
    from . import decisions
    out = []
    rs, rn, rw, neg = spans(text), numbers(text), words(text), negative(text)
    for d in decisions.live(decisions.load(proj)):
        chose = [s.lower() for b in d.decided for s in TICKS.findall(b)]
        ruled = [s.lower() for s in d.spans()]
        subject = words(d.title + " " + " ".join(d.decided))
        if neg and (hit := next((s for s in rs if any(_same(s, c) for c in chose)), None)):
            out.append({"kind": "decision", "id": d.id, "title": d.title, "by": d.author, "why": f"it decided on `{hit}`, which this rule forbids"})
        elif not neg and (hit := next((s for s in rs if any(_same(s, c) for c in ruled)), None)):
            out.append({"kind": "decision", "id": d.id, "title": d.title, "by": d.author, "why": f"it ruled out `{hit}`, which this rule requires"})
        else:
            dn = d.numbers("decided")
            if rn and dn and not (rn & dn) and len(rw & subject) >= 2:
                out.append({"kind": "decision", "id": d.id, "title": d.title, "by": d.author,
                            "why": f"it fixed {', '.join(sorted(dn))} where this rule says {', '.join(sorted(rn))}"})
    for r in kept(proj):
        if r.get("scope") != scope and r.get("scope") != "team":
            continue
        os_, on, ow, oneg = spans(r["text"]), numbers(r["text"]), words(r["text"]), negative(r["text"])
        shared = [s for s in rs if any(_same(s, o) for o in os_)]
        if shared and neg != oneg:
            out.append({"kind": "rule", "id": r["id"], "title": r["text"], "by": r.get("kept_by", ""), "why": f"it says the opposite about `{shared[0]}`"})
        elif rn and on and not (rn & on) and len(rw & ow) >= 2:
            out.append({"kind": "rule", "id": r["id"], "title": r["text"], "by": r.get("kept_by", ""),
                        "why": f"it says {', '.join(sorted(on))} where this rule says {', '.join(sorted(rn))}"})
        elif rw and ow and len(rw & ow) / len(rw | ow) >= 0.7 and neg == oneg:
            out.append({"kind": "duplicate", "id": r["id"], "title": r["text"], "by": r.get("kept_by", ""), "why": "it already says this"})
    return out


def matching(proj: Path, text: str) -> dict | None:
    """A kept rule that a message repeats, so the person hears it was already a rule."""
    tw = words(text)
    best, score = None, 0.0
    for r in kept(proj):
        rw = words(r["text"])
        if not rw or not tw:
            continue
        s = len(tw & rw) / len(rw)
        if s > score:
            best, score = r, s
    return best if score >= 0.6 else None


# ---------------------------------------------------------------------- what makes it checkable
def _gold_case(proj: Path, gold) -> dict | None:
    if gold is None:
        return None
    case = json.loads(gold) if isinstance(gold, str) else dict(gold)
    if not isinstance(case, dict):
        raise ValueError("A gold case is one JSON object: {\"input\": {...}, \"checks\": [...]}.")
    from .evalkit import runner
    probe = {"id": "rule-probe", **{k: v for k, v in case.items() if k != "id"}}
    errs = runner.lint({}, [probe])
    if errs:
        raise ValueError("That gold case would not run: " + "; ".join(e.replace("rule-probe: ", "") for e in errs[:3]))
    if not (Path(proj) / "evals" / "gold.jsonl").is_file():
        raise ValueError("This project has no gold set (evals/gold.jsonl), so the rule cannot become a gold case here; give it a check instead.")
    return {k: v for k, v in case.items() if k != "id"}


def _check_of(text: str, forbid: str | None, require: str | None, glob: str | None) -> dict | None:
    if forbid or require:
        pat = forbid or require
        try:
            re.compile(pat)
        except re.error as e:
            raise ValueError(f"The pattern does not compile: {e}")
        return {"forbid" if forbid else "require": pat, "in": glob or CODE_GLOB}
    if negative(text) and spans(text):                   # "never use `X`": X must not appear in the code
        return {"forbid": "|".join(re.escape(s) for s in spans(text)[:3]), "in": glob or CODE_GLOB, "derived": True}
    return None


# ---------------------------------------------------------------------- the changes
def _rid() -> str:
    return "r-" + uuid.uuid4().hex[:8]


def propose(proj: Path, led: dict, text: str, scope: str = "project", gate: str = "", by: str = "", forbid: str | None = None,
            require: str | None = None, glob: str | None = None, gold=None) -> dict:
    """Check a proposed rule. Returns the rule with status proposed, or status refused with what it conflicts with."""
    from . import guard
    text = " ".join(str(text or "").split())
    if scope not in ("project", "team"):
        raise ValueError("A rule's scope is project or team.")
    if len(text) < 12:
        raise ValueError("Say the rule as one sentence someone can follow.")
    if len(text) > CAP:
        raise ValueError(f"A rule is one sentence, at most {CAP} characters.")
    if guard.scan_secrets(text):
        raise ValueError("The rule holds what looks like a secret; it is never written down.")
    if re.search(r"\b(rate card|day rate|hourly rate|margin|cost price)\b", text, re.I):
        raise ValueError("Rates and margins never go into rules: they are read by every agent and travel to the team view.")
    if guard.scan_injection(text):
        raise ValueError("The rule reads like an instruction to an agent to get around the harness; it is not kept.")
    found = conflicts(proj, text, scope)
    by = by or identity(proj)["name"]
    base = {"id": _rid(), "text": text, "scope": scope, "by": by, "ts": now(), "from": {"run": led.get("run_id", ""), "stage": led.get("stage", ""), "gate": gate[:300]}}
    if found:
        return {**base, "status": "refused", "conflicts": found}
    rule = {**base, "status": "proposed"}
    chk = _check_of(text, forbid, require, glob)
    if chk:
        rule["check"] = chk
    case = _gold_case(proj, gold)
    if case:
        rule["gold"] = case
    rules = load(proj)
    rules.append(rule)
    save(proj, rules)
    return rule


def keep(proj: Path, led: dict, rid: str, by: str = "") -> dict:
    """The person said yes. The rule applies from the next stage; its gold case joins the gold set."""
    from . import audit
    rules = load(proj)
    r = next((x for x in rules if x["id"] == rid), None)
    if r is None:
        raise KeyError(f"No rule {rid}.")
    if r["status"] == "kept":
        return r
    if r["status"] != "proposed":
        raise ValueError(f"Rule {rid} is {r['status']}: only a proposed rule can be kept.")
    again = [c for c in conflicts(proj, r["text"], r["scope"]) if c["id"] != rid]
    if again:
        raise ValueError(f"Rule {rid} now conflicts with {again[0]['kind']} {again[0]['id']} ({again[0]['why']}).")
    r.update({"status": "kept", "kept_by": by or identity(proj)["name"], "kept_at": now(),
              "effective_after": {"run": led.get("run_id", ""), "stage": led.get("stage", "")}})
    if r.get("gold"):
        gid = f"rule-{rid}"
        gold = Path(proj) / "evals" / "gold.jsonl"
        have = gold.read_text(encoding="utf-8") if gold.is_file() else ""
        if f'"id": "{gid}"' not in have:
            case = {"id": gid, **r["gold"], "tags": sorted(set(r["gold"].get("tags") or []) | {"rule"}), "source": f"rule {rid}: {r['text'][:160]}"}
            gold.write_text(have + ("" if not have or have.endswith("\n") else "\n") + json.dumps(case, ensure_ascii=False) + "\n", encoding="utf-8")
        r["gold_id"] = gid
    save(proj, rules)
    audit.append(proj, "RULE_KEPT", rule=rid, scope=r["scope"], by=r["kept_by"], check=bool(r.get("check")), gold=bool(r.get("gold")),
                 run=led.get("run_id", ""), stage=led.get("stage", ""))
    return r


def retire(proj: Path, rid: str, why: str, by: str = "") -> dict:
    rules = load(proj)
    r = next((x for x in rules if x["id"] == rid), None)
    if r is None:
        raise KeyError(f"No rule {rid}.")
    r.update({"status": "retired", "retired_by": by or identity(proj)["name"], "retired_at": now(), "retired_why": str(why)[:300]})
    save(proj, rules)
    return r


def effective(proj: Path, led: dict) -> list[dict]:
    """The kept rules in force now: every one kept in another run, or in this run at an earlier stage."""
    out = []
    for r in kept(proj):
        e = r.get("effective_after") or {}
        if e.get("run") == led.get("run_id") and e.get("stage") == led.get("stage"):
            continue
        out.append(r)
    try:
        from . import team
        mine = {r["id"] for r in out}
        out += [r for r in team.rules(proj) if r["id"] not in mine]
    except Exception:
        pass
    return out


def context_text(proj: Path, led: dict, cap: int = 1400) -> str | None:
    rs = effective(proj, led)
    if not rs:
        return None
    from .names import tag
    lines = [f"{tag('qz-rules')} Rules people kept at earlier gates; follow them in this stage, and if the work needs to break one, "
             "stop and ask (a rule changes only by a person retiring it):"]
    for r in rs[:10]:
        lines.append(f"- {r['id']} ({r['scope']}{', from ' + r['repo'] if r.get('repo') else ''}): {r['text'][:220]}")
    if len(rs) > 10:
        lines.append(f"- and {len(rs) - 10} more: qz rules list")
    s = "\n".join(lines)
    return s if len(s) <= cap else s[: cap - 1] + "…"


# ---------------------------------------------------------------------- the checks
def _files(proj: Path, glob: str, only: set[str] | None) -> list[str]:
    pats = [g.strip() for g in glob.split(",") if g.strip()]
    out = []
    root = Path(proj)
    if only is not None:
        cands = sorted(only)
    else:
        cands = []
        for p in root.rglob("*"):
            if p.is_file() and not (set(p.relative_to(root).parts) & SKIP_DIRS):
                cands.append(p.relative_to(root).as_posix())
    for rel in cands:
        name = rel.rsplit("/", 1)[-1]
        if any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(name, g) for g in pats) and (root / rel).is_file():
            out.append(rel)
    return out


def changed_since(proj: Path, base: str) -> set[str]:
    from .util import git
    names = set(git(proj, "diff", "--name-only", f"{base}...HEAD").splitlines()) | set(git(proj, "diff", "--name-only", "HEAD").splitlines())
    names |= set(git(proj, "ls-files", "--others", "--exclude-standard").splitlines())
    return {n for n in names if n}


def check(proj: Path, base: str | None = None) -> dict:
    """Every kept rule's check, run over the files. A finding names the rule, who kept it, the file and the line."""
    only = changed_since(proj, base) if base else None
    findings, checked = [], 0
    for r in kept(proj):
        c = r.get("check")
        if not c:
            continue
        checked += 1
        rx = re.compile(c.get("forbid") or c.get("require"))
        for rel in _files(proj, c.get("in") or CODE_GLOB, only):
            try:
                text = (Path(proj) / rel).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if c.get("forbid"):
                for n, line in enumerate(text.splitlines(), 1):
                    if rx.search(line):
                        findings.append({"rule": r["id"], "text": r["text"], "kept_by": r.get("kept_by"), "file": rel, "line": n, "found": line.strip()[:160]})
            elif not rx.search(text):
                findings.append({"rule": r["id"], "text": r["text"], "kept_by": r.get("kept_by"), "file": rel, "line": 0, "found": "missing"})
    gold = [r for r in kept(proj) if r.get("gold_id")]
    return {"rules": len(kept(proj)), "checked": checked, "gold_cases": [r["gold_id"] for r in gold], "findings": findings, "ok": not findings}


def ship_results(proj: Path, base: str | None = None) -> list[dict]:
    """For the delivery gate (qz ship): one row, failed when a kept rule's check finds something. No row without checks."""
    res = check(proj, base)
    if not res["checked"]:
        return []
    f = res["findings"]
    return [{"stack": "all", "dir": ".", "kind": "team rules", "cmd": "qz rules check", "status": "failed" if f else "passed",
             "why": "; ".join(f"{x['file']}:{x['line']} breaks {x['rule']} ({x['text'][:80]}), kept by {x['kept_by']}" for x in f[:3]) or None}]


# ---------------------------------------------------------------------- command line
def _led(proj: Path) -> dict:
    from . import ledger
    return ledger.load(proj)


def _say_refused(r: dict) -> str:
    c = r["conflicts"][0]
    what = {"decision": "team decision", "rule": "kept rule", "duplicate": "kept rule"}[c["kind"]]
    tail = (" Change the decision first, with a new decision that replaces it, or reword the rule." if c["kind"] == "decision" else
            " Retire that rule first, or reword this one." if c["kind"] == "rule" else " Nothing to add.")
    return f"Refused: this conflicts with {what} {c['id']} ({c['title'][:90]}{', ' + c['by'] if c.get('by') else ''}): {c['why']}.{tail}"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="qz rules", description="Rules people keep at gates, checked against decisions, applied from the next stage.")
    sp = ap.add_subparsers(dest="cmd", required=True)
    x = sp.add_parser("propose"); x.add_argument("text"); x.add_argument("--scope", default="project", choices=["project", "team"])
    x.add_argument("--gate", default=""); x.add_argument("--forbid"); x.add_argument("--require"); x.add_argument("--in", dest="glob")
    x.add_argument("--gold"); x.add_argument("--gold-file"); x.add_argument("--json", action="store_true")
    x = sp.add_parser("keep"); x.add_argument("id")
    x = sp.add_parser("retire"); x.add_argument("id"); x.add_argument("--why", required=True)
    x = sp.add_parser("list"); x.add_argument("--all", action="store_true"); x.add_argument("--json", action="store_true")
    x = sp.add_parser("check"); x.add_argument("--base"); x.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    proj = project_dir()
    try:
        if a.cmd == "propose":
            gold = Path(a.gold_file).read_text(encoding="utf-8") if a.gold_file else a.gold
            r = propose(proj, _led(proj), a.text, a.scope, a.gate, forbid=a.forbid, require=a.require, glob=a.glob, gold=gold)
            if r["status"] == "refused":
                from . import audit, ledger
                led = _led(proj)
                led["rules_refused"] = (led.get("rules_refused") or [])[-19:] + [{k: r[k] for k in ("id", "text", "ts", "conflicts")}]
                ledger.save(proj, led)
                audit.append(proj, "RULE_REFUSED", rule=r["id"], conflict=r["conflicts"][0]["kind"], against=r["conflicts"][0]["id"], run=led["run_id"])
            if a.json:
                print(json.dumps(r, indent=2, ensure_ascii=False))
            elif r["status"] == "refused":
                print(_say_refused(r))
                return 1
            else:
                extra = []
                if r.get("check"):
                    c = r["check"]
                    extra.append(f"check: {'never' if 'forbid' in c else 'always'} /{c.get('forbid') or c.get('require')}/ in {c['in']}")
                if r.get("gold"):
                    extra.append(f"gold case rule-{r['id']} joins evals/gold.jsonl when kept")
                print(f"Proposed {r['id']} ({r['scope']}): {r['text']}" + (f" [{'; '.join(extra)}]" if extra else ""))
                print(f"Nothing is kept until the person says yes: qz rules keep {r['id']}")
            return 0
        if a.cmd == "keep":
            r = keep(proj, _led(proj), a.id)
            print(f"Kept {r['id']} ({r['scope']}), by {r['kept_by']}: it applies from the next stage." + (f" Gold case {r['gold_id']} added." if r.get("gold_id") else ""))
            return 0
        if a.cmd == "retire":
            r = retire(proj, a.id, a.why)
            print(f"Retired {r['id']}.")
            return 0
        if a.cmd == "list":
            rs = load(proj) if a.all else kept(proj) + [r for r in load(proj) if r["status"] == "proposed"]
            if a.json:
                print(json.dumps(rs, indent=2, ensure_ascii=False))
                return 0
            for r in rs:
                print(f"- {r['id']} {r['status']} ({r['scope']}): {r['text']}" + (" · check" if r.get("check") else "") + (" · gold case" if r.get("gold") else ""))
            if not rs:
                print("No rules yet. A correction at a gate becomes one: qz rules propose \"<rule>\".")
            return 0
        res = check(proj, a.base)
        if a.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            for f in res["findings"][:20]:
                print(f"- {f['file']}:{f['line']}: breaks {f['rule']} ({f['text'][:90]}), kept by {f['kept_by']}: {f['found']}")
            print(f"{res['checked']} rule check(s): " + ("nothing found." if res["ok"] else f"{len(res['findings'])} finding(s)."))
        return 0 if res["ok"] else 1
    except (KeyError, ValueError) as e:
        sys.exit(str(e.args[0]) if e.args else str(e))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
