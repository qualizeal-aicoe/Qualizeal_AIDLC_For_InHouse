"""1.7.0: team decisions across branches. An edit to a function a teammate's open branch also changes is named right
after the edit, with whether the two clash; the team view of every repository's decisions lives on its own branch,
written with git plumbing only; and two branches' records merge entry by entry, each by the rule for its type, asking
a person only where no rule applies. Files and git only: no server, nothing leaves the machines."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
sys.path.insert(0, str(ROOT / "lib"))
from qz import records, team  # noqa: E402

ENV = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_AUTHOR", "GIT_COMMITTER"))}


def git(cwd: Path, *args: str) -> str:
    r = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, env=ENV, timeout=60)
    assert r.returncode == 0, (args, r.stderr)
    return r.stdout.strip()


def qz(proj: Path, *args: str):
    env = {**ENV, "CLAUDE_PROJECT_DIR": str(proj), "CLAUDE_PLUGIN_ROOT": str(ROOT)}
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "qz.py"), *args], capture_output=True, text=True, env=env, cwd=proj, timeout=120)


def hook(event: str, payload: dict, proj: Path):
    env = {**ENV, "CLAUDE_PROJECT_DIR": str(proj), "CLAUDE_PLUGIN_ROOT": str(ROOT)}
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "qz_hook.py"), event], input=json.dumps({"cwd": str(proj), "session_id": "s", **payload}),
                       capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout) if r.stdout.strip() else None


def clone(tmp: Path, remote: Path, name: str, who: str) -> Path:
    git(tmp, "clone", "-q", str(remote), name)
    d = tmp / name
    git(d, "config", "user.name", who)
    git(d, "config", "user.email", f"{who.lower()}@example.com")
    return d


PRICING = '''def price(x):
    return x * 2


def discount(x):
    """What a customer saves."""
    rate = 0.1
    floor = 0
    return max(floor, x * rate)


def tax(x):
    return x * 0.2
'''


def edit(d: Path, old: str, new: str, rel: str = "src/pricing.py") -> None:
    p = d / rel
    p.write_text(p.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")


def test_two_clones_see_each_others_unmerged_change_to_the_same_function_and_nothing_else(tmp_path):
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    a = clone(tmp_path, origin, "a", "Asha")
    (a / "src").mkdir()
    (a / "src" / "pricing.py").write_text(PRICING, encoding="utf-8")
    (a / "src" / "other.py").write_text("def other():\n    return 1\n", encoding="utf-8")
    git(a, "add", ".")
    git(a, "commit", "-qm", "init")
    git(a, "push", "-q", "origin", "main")
    b = clone(tmp_path, origin, "b", "Priya")
    git(b, "checkout", "-q", "-b", "QZ-15-discounts")
    edit(b, "rate = 0.1", "rate = 0.15")
    edit(b, "return 1", "return 2", "src/other.py")
    git(b, "commit", "-qam", "feat: QZ-15 bigger discount")
    git(b, "push", "-q", "origin", "QZ-15-discounts")
    git(a, "fetch", "-q", "origin")

    edit(a, "return x * 0.2", "return x * 0.18")                               # a function Priya's branch does not touch
    assert team.overlaps(a, "src/pricing.py") == []
    git(a, "checkout", "-q", "src/pricing.py")
    edit(a, "rate = 0.1", "rate = 0.12")                                         # the same line of the same function
    hits = team.overlaps(a, "src/pricing.py")
    assert [(h["branch"], h["author"], h["functions"], h["clash"]) for h in hits] == [("origin/QZ-15-discounts", "Priya", ["discount"], True)]
    git(a, "checkout", "-q", "src/pricing.py")
    edit(a, "return max(floor, x * rate)", "return round(max(floor, x * rate), 2)")   # the same function, lines apart
    out = hook("PostToolUse", {"tool_name": "Edit", "tool_use_id": "e1", "tool_input": {"file_path": str(a / "src" / "pricing.py")},
                               "tool_response": {"ok": True}}, a)
    note = out["hookSpecificOutput"]["additionalContext"]
    assert "[qz-team] src/pricing.py: `discount` also changes on Priya's open branch origin/QZ-15-discounts" in note
    assert "They merge line by line; check the two changes agree." in note
    again = hook("PostToolUse", {"tool_name": "Edit", "tool_use_id": "e2", "tool_input": {"file_path": str(a / "src" / "pricing.py")},
                                 "tool_response": {"ok": True}}, a)
    assert not again or "[qz-team]" not in json.dumps(again)                     # said once per branch and function
    assert team.overlaps(a, "src/other.py") == []                                # Priya changed it; Asha did not
    assert git(a, "status", "--porcelain", "--untracked-files=no") == "M src/pricing.py"   # nothing else was touched

    git(a, "checkout", "-q", "-b", "QZ-16-rounding")                            # the other way round, once Asha pushes
    git(a, "commit", "-qam", "fix: QZ-16 round the discount")
    git(a, "push", "-q", "origin", "QZ-16-rounding")
    git(b, "fetch", "-q", "origin")
    edit(b, "return max(floor, x * rate)", "return max(floor, x * rate * 2)")
    seen = team.overlaps(b, "src/pricing.py")
    assert [(h["branch"], h["author"], h["functions"]) for h in seen] == [("origin/QZ-16-rounding", "Asha", ["discount"])]


DECISION = """---
title: Money is integer cents
author: {who}
date: 2026-11-20
touches:
  - src/money.py
{extra}---

## Decided
- Store money as integer cents.
"""


def repo(tmp: Path, name: str, who: str, remote: Path, decision: str, extra: str = "") -> Path:
    d = tmp / name
    d.mkdir()
    git(d, "init", "-q", "-b", "main")
    git(d, "config", "user.name", who)
    git(d, "config", "user.email", f"{who.lower()}@example.com")
    (d / "docs" / "decisions").mkdir(parents=True)
    (d / "docs" / "decisions" / f"{decision}.md").write_text(DECISION.format(who=who, extra=extra), encoding="utf-8")
    (d / "README.md").write_text(name, encoding="utf-8")
    git(d, "add", ".")
    git(d, "commit", "-qm", "init")
    git(d, "remote", "add", "team", str(remote))
    (d / ".qz").mkdir(exist_ok=True)
    (d / ".qz" / "config.json").write_text(json.dumps({"team": {"remote": "team", "repo": name}}), encoding="utf-8")
    return d


def share(d: Path) -> None:
    cfg = json.loads((d / ".qz" / "config.json").read_text(encoding="utf-8"))
    cfg["team"]["shared"] = True
    (d / ".qz" / "config.json").write_text(json.dumps(cfg), encoding="utf-8")


def test_the_team_view_lives_on_its_own_branch_written_with_git_plumbing(tmp_path):
    shared = tmp_path / "coe-team.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(shared))
    a = repo(tmp_path, "quotes", "Asha", shared, "2026-11-20-money-is-integer-cents")
    b = repo(tmp_path, "billing", "Priya", shared, "2026-11-22-cents-for-invoices", "reuses:\n  - quotes/2026-11-20-money-is-integer-cents\n")
    refused = qz(a, "team", "publish")
    assert refused.returncode != 0 and "shared remote 'team'" in refused.stderr and "Never share one across clients" in refused.stderr
    share(a)
    share(b)
    head, index = git(a, "rev-parse", "HEAD"), (a / ".git" / "index").read_bytes()
    r = qz(a, "team", "publish")
    assert r.returncode == 0 and "Published quotes: 1 decision(s), 0 team rule(s) on qz/team" in r.stdout and "git push team qz/team" in r.stdout
    assert git(a, "rev-parse", "HEAD") == head and (a / ".git" / "index").read_bytes() == index and git(a, "symbolic-ref", "HEAD") == "refs/heads/main"
    assert git(a, "status", "--porcelain", "--untracked-files=no") == ""
    assert "repos/quotes/decisions/2026-11-20-money-is-integer-cents.md" in git(a, "ls-tree", "-r", "--name-only", "qz/team")
    assert "already has" in qz(a, "team", "publish").stdout                      # nothing changed: nothing new is written
    git(a, "push", "-q", "team", "qz/team")
    assert qz(b, "team", "fetch").returncode == 0
    assert qz(b, "team", "publish").returncode == 0
    git(b, "push", "-q", "team", "qz/team")
    assert qz(a, "team", "fetch").returncode == 0
    v = json.loads(qz(a, "team", "view", "--json").stdout)
    assert sorted(v["repos"]) == ["billing", "quotes"]
    q = v["repos"]["quotes"]["decisions"][0]
    assert q["title"] == "Money is integer cents" and q["reused_by"] == ["billing/2026-11-22-cents-for-invoices"]
    assert "reused by billing/2026-11-22-cents-for-invoices" in qz(a, "team", "view").stdout
    assert qz(a, "team", "view", "--out", "team.html").returncode == 0 and "Money is integer cents" in (a / "team.html").read_text()


def entry(i, typ, **kw):
    return {"id": i, "type": typ, "story": "QZ-1", "ts": kw.pop("ts", "2026-11-20T00:00:00.000000Z"), **kw}


def write(path: Path, entries: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(records.dump(entries), encoding="utf-8")


BASE = [entry("f-1", "finding", text="The API allows 100 calls a minute", status="live"),
        entry("c-1", "constraint", text="Data stays in the EU", status="live"),
        entry("d-1", "decision", text="Batch the calls in fifties", status="live", rests_on=["f-1"]),
        entry("a-1", "artifact", path="docs/QZ-1/design.md", kind="design", status="settled", version=1),
        entry("p-1", "progress", text="Started", status="live"),
        entry("o-1", "owner", text="Asha owns the batch job")]


def test_records_from_two_branches_merge_entry_by_entry(tmp_path):
    d = tmp_path / "r"
    d.mkdir()
    git(d, "init", "-q", "-b", "main")
    git(d, "config", "user.name", "Asha")
    git(d, "config", "user.email", "asha@example.com")
    plan = qz(d, "team", "setup")
    assert plan.returncode == 0 and "Run again with --yes" in plan.stdout and not (d / ".gitattributes").exists()
    assert qz(d, "team", "setup", "--yes").returncode == 0
    assert ".qz/records/*.jsonl merge=qz-records" in (d / ".gitattributes").read_text()
    rec = d / ".qz" / "records" / "QZ-1.jsonl"
    write(rec, BASE)
    git(d, "add", "-A")
    git(d, "commit", "-qm", "base")
    git(d, "checkout", "-q", "-b", "theirs")
    t = {e["id"]: dict(e) for e in BASE}
    t["f-1"].update(text="The API allows 90 calls a minute", ts="2026-11-22T00:00:00.000000Z")      # the later finding
    t["c-3"] = entry("c-3", "constraint", text="Keep orders 30 days", status="live")
    t["a-1"].update(status="settled", version=2, by="Priya")
    t["p-3"] = entry("p-3", "progress", text="Priya wired the batch job", status="live")
    t["o-1"].update(text="Priya owns the batch job")
    write(rec, list(t.values()))
    git(d, "commit", "-qam", "theirs")
    git(d, "checkout", "-q", "main")
    o = {e["id"]: dict(e) for e in BASE}
    o["f-1"].update(text="The API allows 120 calls a minute", ts="2026-11-21T00:00:00.000000Z")
    o["c-2"] = entry("c-2", "constraint", text="No personal data in logs", status="live")
    o["n-1"] = entry("n-1", "correction", text="The design must batch by tenant", status="live", corrects="a-1")
    o["a-1"].update(status="running", cause="n-1", sha_at="abc")
    o["p-2"] = entry("p-2", "progress", text="Asha drafted the design", status="live")
    o["o-1"].update(text="Ravi owns the batch job")
    write(rec, list(o.values()))
    git(d, "commit", "-qam", "ours")
    m = subprocess.run(["git", "merge", "--no-edit", "theirs"], cwd=str(d), capture_output=True, text=True, env=ENV, timeout=60)
    assert m.returncode != 0 and "QZ-1.jsonl" in (m.stdout + m.stderr)              # one entry needs a person
    got = records.parse(rec.read_text(encoding="utf-8"))
    assert got["f-1"]["text"] == "The API allows 90 calls a minute"                # the later finding wins
    assert {"c-1", "c-2", "c-3"} <= set(got)                                        # constraints add up
    assert got["a-1"]["cause"] == "n-1" and got["a-1"]["status"] == "running"       # the correction wins
    assert got["d-1"]["status"] == "revisit" and "f-1" in got["d-1"]["why"]          # what it rests on changed
    assert "p-2" in got and "p-1" in got and "p-3" not in got                         # progress stays on its own branch
    assert got["o-1"]["conflict"]["ours"]["text"] == "Ravi owns the batch job"       # no rule for this: a person decides
    qs = qz(d, "records", "questions")
    assert "o-1 (owner): both branches changed this owner differently" in qs.stdout
    assert qz(d, "records", "resolve", "o-1", "theirs").returncode == 0
    assert records.parse(rec.read_text(encoding="utf-8"))["o-1"]["text"] == "Priya owns the batch job"
    assert "No questions" in qz(d, "records", "questions").stdout


def test_reconcile_settles_every_rule_without_git():
    b = {e["id"]: e for e in BASE}
    o = {**b, "c-2": entry("c-2", "constraint", text="x", status="live")}
    t = {**b, "c-3": entry("c-3", "constraint", text="y", status="live")}
    merged, qs = team.reconcile(b, o, t)
    assert not qs and {"c-2", "c-3"} <= set(merged) and merged["d-1"]["status"] == "live"   # nothing it rests on changed
    same = dict(b["c-1"], text="Data stays in the EU and the UK")
    other = dict(b["c-1"], text="Data stays in the EU, encrypted")
    merged, qs = team.reconcile(b, {**b, "c-1": same}, {**b, "c-1": other})
    assert not qs and merged["c-1"]["text"] == same["text"] and merged["c-1-b"]["text"] == other["text"]   # both constraints hold
