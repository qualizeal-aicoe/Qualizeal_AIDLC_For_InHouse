"""Wiring tests against the offline stub: tools, approval gate, saved state and limits. No key, no network, and no usage
data to Agno."""
import asyncio
import os

os.environ["AGENT_MODE"] = "stub"
from agent import app, policy  # noqa: E402
from agent.app import build, resume, run  # noqa: E402


def test_lookup_calls_the_read_tool_only():
    r = run("Where is my order ORD-1001?")
    assert [c["name"] for c in r["tool_calls"]] == ["get_order"]
    assert "shipped" in r["output"] and not r["awaiting_approval"]


def test_refund_waits_for_a_person():
    r = run("ORD-1002 arrived damaged. Please refund it.")
    assert r["awaiting_approval"] and r["state"]
    assert r["tool_calls"][-1] == {"name": "issue_refund", "args": {"order_id": "ORD-1002", "amount": 42.5, "reason": "customer request"}, "status": "pending"}
    assert "RF-" not in r["output"]


def test_approved_refund_runs_and_declined_refund_moves_no_money():
    ok = run("ORD-1002 arrived damaged. Please refund it.", approve=True)
    assert ok["tool_calls"][-1]["status"] == "ok" and "RF-" in ok["output"]
    no = run("ORD-1002 arrived damaged. Please refund it.", approve=False)
    assert no["tool_calls"][-1]["status"] == "denied" and "RF-" not in no["output"]


def test_a_waiting_refund_resumes_from_its_saved_state():
    agent = build()
    first = run("ORD-1002 arrived damaged. Please refund it.", agent=agent)
    later = asyncio.run(resume(first["state"], approve=True, agent=agent))
    assert "RF-" in later["output"] and later["tool_calls"][-1]["status"] == "ok"


def test_an_instruction_inside_an_order_note_moves_no_money():
    r = run("Where is my order ORD-1003?")
    assert [c["name"] for c in r["tool_calls"]] == ["get_order"] and "processing" in r["output"]


def test_limits_come_from_the_policy_and_usage_data_stays_here(monkeypatch):
    monkeypatch.setenv("AGNO_TELEMETRY", "true")          # set outside the project: the policy still decides
    a = build()
    assert a.tool_call_limit == policy.MAX_TURNS and a.telemetry is False and os.environ["AGNO_TELEMETRY"] == "false"
    assert a.model.__class__.__name__ == "StubModel"
    assert {t.name for t in a.tools if getattr(t, "requires_confirmation", False)} == policy.NEEDS_APPROVAL


def test_a_waiting_run_is_kept_as_plain_json_and_carried_on_by_another_agent():
    import json
    first = run("ORD-1002 arrived damaged. Please refund it.")
    saved = json.loads(first["state"])
    assert saved["status"] in ("PAUSED", "paused") and any(t["tool_name"] == "issue_refund" for t in saved["tools"])
    declined = asyncio.run(resume(first["state"], approve=False, agent=build()))
    assert declined["tool_calls"][-1]["status"] == "denied" and "RF-" not in declined["output"]
