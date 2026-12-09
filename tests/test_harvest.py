"""1.13.0: production failures become gold cases. A labelled failure in the live monitor's log becomes a candidate
with its input masked and the checks it broke; it joins the gold set only when a person approves it; and once there it
fails the build before the fix and passes after it. No candidate ever holds a key, a card or ID number, an e-mail
address or a long number."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
sys.path.insert(0, str(ROOT / "lib"))
from qz import guard  # noqa: E402
from qz.evalkit import harvest  # noqa: E402

CARD = "4111 1111 " + "1111 1111"                      # the standard test card number, split so no scanner reads it here
KEY = "sk-ant-" + "api03-" + "Zx8Lq2Vn5Rt9Yw3Kp7Hs1Dm4Fg6Jc0Ba2Ne5QtZx8Lq2Vn5Rt9Yw3Kp7Hs1Dm4F"

ADAPTER = '''import json, sys
case = json.load(sys.stdin)
msg = case["input"]["message"] if isinstance(case["input"], dict) else case["input"]
status = "shipped"                                   # what the orders tool returns
FIXED = {fixed}
reply = f"Order ORD-1001 is {{status}} with DHL." if FIXED else "Order ORD-1001 was delivered on 12.03 to the front door."
print(json.dumps({{"output": reply, "tool_calls": [{{"name": "get_order", "args": {{"order_id": "ORD-1001"}}, "status": "ok",
                                                    "result": {{"order_id": "ORD-1001", "status": status, "carrier": "DHL"}}}}],
                  "outcome": "answered"}}))
'''


def project(tmp: Path) -> Path:
    (tmp / "evals").mkdir()
    (tmp / "evals" / "eval.json").write_text(json.dumps({
        "adapter": {"command": ["python" if os.name == "nt" else "python3", "evals/adapter.py"], "timeout_s": 60, "env": {}, "pass_env": []},
        "gold": "evals/gold.jsonl", "recordings": "evals/recordings", "results": "evals/results",
        "thresholds": {"pass_rate": 1.0, "levels": {}}}), encoding="utf-8")
    (tmp / "evals" / "gold.jsonl").write_text(json.dumps({"id": "lookup", "input": {"message": "Where is ORD-1001?"},
                                                          "checks": [{"type": "tool_called", "name": "get_order"}]}) + "\n", encoding="utf-8")
    (tmp / "evals" / "adapter.py").write_text(ADAPTER.format(fixed="False"), encoding="utf-8")
    logs = tmp / "logs"
    logs.mkdir()
    (logs / "audit.jsonl").write_text("\n".join(json.dumps(x) for x in [
        {"event": "tool", "run_id": "run-7f3a", "tool": "get_order", "status": "ok", "ts": "2026-11-25T10:00:00Z"},
        {"event": "run", "run_id": "run-7f3a", "outcome": "answered", "checks": {"grounded": False}, "ts": "2026-11-25T10:00:01Z"},
        {"event": "tool", "run_id": "run-8c1d", "tool": "issue_refund", "status": "error", "ts": "2026-11-25T11:00:00Z"},
        {"event": "run", "run_id": "run-8c1d", "outcome": "failed", "ts": "2026-11-25T11:00:01Z"},
        {"event": "tool", "run_id": "run-9e2b", "tool": "get_order", "status": "ok", "ts": "2026-11-25T12:00:00Z"},
        {"event": "run", "run_id": "run-9e2b", "outcome": "answered", "checks": {"grounded": True}, "ts": "2026-11-25T12:00:01Z"},
        {"event": "run", "run_id": "run-4b4b", "outcome": "answered", "checks": {"grounded": True}, "ts": "2026-11-25T13:00:01Z"},
    ]) + "\n", encoding="utf-8")
    (logs / "traces.jsonl").write_text("\n".join(json.dumps(x) for x in [
        {"run_id": "run-7f3a", "input": {"message": f"Where is my order ORD-1001? I paid with {CARD}, email ana@example.com"}},
        {"run_id": "run-8c1d", "input": {"message": f"Refund ORD-1002 please, account 12345678901, my key is {KEY}"}},
        {"run_id": "run-9e2b", "input": {"message": "Where is ORD-1003?"}},
        {"run_id": "run-4b4b", "input": {"message": "When does ORD-1004 arrive?"}},
    ]) + "\n", encoding="utf-8")
    (logs / "labels.jsonl").write_text(json.dumps({"run_id": "run-4b4b", "goal": False, "must_contain": "Thursday",
                                                   "note": "it never said the day"}) + "\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp)], check=True)
    subprocess.run(["git", "-C", str(tmp), "config", "user.email", "ana@example.com"], check=True)
    return tmp


def qz(proj: Path, *a: str) -> subprocess.CompletedProcess:
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(proj), "CLAUDE_PROJECT_DIR": str(proj)}
    if os.name == "nt":                     # git is where its installer put it, and Python needs SYSTEMROOT
        env.update(PATH=os.environ.get("PATH", ""), SYSTEMROOT=os.environ.get("SYSTEMROOT", ""), USERPROFILE=str(proj))
    return subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "scripts" / "qz.py"), *a], cwd=proj,
                          capture_output=True, text=True, encoding="utf-8", env=env)


def test_each_failed_run_becomes_a_masked_candidate_with_the_checks_it_broke(tmp_path):
    proj = project(tmp_path)
    r = harvest.harvest(proj, "logs/audit.jsonl", "logs/traces.jsonl", "logs/labels.jsonl")
    by = {c["source"]["run_id"]: c for c in r["candidates"]}
    assert set(by) == {"run-7f3a", "run-8c1d", "run-4b4b"}                 # the grounded, answered run-9e2b is not one
    assert by["run-7f3a"]["checks"] == [{"type": "grounded"}]
    assert {"type": "tool_status", "name": "issue_refund", "status": "ok"} in by["run-8c1d"]["checks"]
    assert any(c["type"] == "outcome" for c in by["run-8c1d"]["checks"])
    assert by["run-4b4b"]["checks"] == [{"type": "contains", "value": "Thursday"}] and "never said the day" in by["run-4b4b"]["source"]["broke"][0]
    text = (proj / "evals" / "candidates.jsonl").read_text(encoding="utf-8")
    for leak in (CARD, "ana@example.com", "12345678901", KEY, "4111"):
        assert leak not in text
    assert "[MASKED:" in text and "ORD-1001" in text                       # what makes the case useful stays
    assert not guard.scan_secrets(text) and not guard.scan_pii(text)
    assert {"key", "email", "number"} <= set(by["run-8c1d"]["source"]["masked"]) | set(by["run-7f3a"]["source"]["masked"])
    assert harvest.harvest(proj, "logs/audit.jsonl", "logs/traces.jsonl", "logs/labels.jsonl")["candidates"] == []   # once each
    gold = (proj / "evals" / "gold.jsonl").read_text(encoding="utf-8")
    assert "prod-" not in gold                                             # nothing joins the gold set unasked


def test_a_run_whose_input_would_still_hold_a_number_is_refused():
    assert harvest.clean("ORD-1001 is shipped") and not harvest.clean("call 0044 20 7946 0958 1")
    masked, kinds = harvest.mask(f"card {CARD}")
    assert CARD not in masked and kinds


def test_an_approved_candidate_fails_the_build_before_the_fix_and_passes_after_it(tmp_path):
    proj = project(tmp_path)
    assert qz(proj, "eval", "run").returncode == 0                        # the gold set as it was: the bug is not covered
    r = qz(proj, "eval", "harvest", "--log", "logs/audit.jsonl", "--traces", "logs/traces.jsonl", "--labels", "logs/labels.jsonl")
    assert r.returncode == 0 and "3 candidate gold case(s)" in r.stdout
    cid = next(c["id"] for c in harvest.existing(proj) if c["source"]["run_id"] == "run-7f3a")
    assert qz(proj, "eval", "candidates", "approve", cid).returncode == 2   # a person's words are required
    r = qz(proj, "eval", "candidates", "approve", cid, "--why", "Yes: it told the customer the parcel had arrived")
    assert r.returncode == 0 and "added to evals/gold.jsonl" in r.stdout
    other = next(c["id"] for c in harvest.existing(proj) if c["source"]["run_id"] == "run-9e2b") if any(
        c["source"]["run_id"] == "run-9e2b" for c in harvest.existing(proj)) else None
    assert other is None
    gold = [json.loads(x) for x in (proj / "evals" / "gold.jsonl").read_text(encoding="utf-8").splitlines()]
    case = next(g for g in gold if g["id"] == cid)
    assert case["source"]["approved_by"] == "ana@example.com" and "candidate" not in case["tags"] and "status" not in case
    r = qz(proj, "eval", "run")
    assert r.returncode == 2 and cid in r.stdout                           # fails before the fix
    (proj / "evals" / "adapter.py").write_text(ADAPTER.format(fixed="True"), encoding="utf-8")
    assert qz(proj, "eval", "run").returncode == 0                        # and passes after it
    assert [c["status"] for c in harvest.existing(proj) if c["id"] == cid] == ["approved"]
    rid = next(c["id"] for c in harvest.existing(proj) if c["status"] == "candidate")
    assert qz(proj, "eval", "candidates", "reject", rid, "--why", "the provider was down, not our agent").returncode == 0
    assert qz(proj, "eval", "candidates", "approve", rid, "--why", "changed my mind").returncode == 2   # decided once


def test_the_guard_asks_before_a_candidate_joins_the_gold_set(tmp_path):
    d = guard.decide("Bash", {"command": 'python3 qz.py eval candidates approve prod-run-7f3a --why "yes"'}, tmp_path)
    assert d.action == "ask" and d.rule == "QZ-ASK-GOLD-CANDIDATE"
    assert guard.decide("Bash", {"command": "python3 qz.py eval candidates list"}, tmp_path).action is None
