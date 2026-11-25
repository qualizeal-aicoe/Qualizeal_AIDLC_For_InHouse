"""The crew, offline with the scripted model: the planner sends each request to one worker, every tool call is recorded
with the agent that made it, each agent's limits hold in code, a refund waits for a person (and can be answered from
another process), and nothing is sent to CrewAI's servers. Real CrewAI runs the agents; only the model is scripted."""
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

os.environ["AGENT_MODE"] = "stub"
import pytest  # noqa: E402

from agent import app, policy  # noqa: E402
from agent.app import run  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def who(r):
    return [(c["agent"], c["name"], c["status"]) for c in r["tool_calls"]]


def test_the_planner_sends_a_lookup_to_the_orders_clerk_and_only_there():
    r = run("Where is my order ORD-1001?")
    assert who(r) == [("orders", "get_order", "ok")] and "shipped" in r["output"]
    assert [a["agent"] for a in r["agents"]] == ["planner", "orders"] and r["agents"][0]["did"] == "asked the orders clerk"
    assert r["outcome"] == "answered" and r["checks"]["grounded"]


def test_a_refund_goes_to_the_refunds_clerk_and_waits_for_a_person():
    r = run("ORD-1002 arrived damaged. Please refund it.")
    assert who(r) == [("refunds", "get_order", "ok"), ("refunds", "issue_refund", "pending")]
    assert r["awaiting_approval"] and r["agents"][-1] == {"agent": "refunds", "did": "get_order, issue_refund", "status": "waiting for a person"}
    assert "RF-" not in r["output"] and r["outcome"] == "awaiting_approval"


def test_a_person_answers_from_another_process_and_the_refund_is_made_once(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_STATE_DB", str(tmp_path / "state.db"))
    r = run("ORD-1002 arrived damaged. Please refund it.")
    env = {**os.environ, "AGENT_STATE_DB": str(tmp_path / "state.db"), "AGENT_MODE": "stub"}
    out = subprocess.run([sys.executable, "-m", "agent.durable", "answer", r["thread_id"], "--approve"], cwd=ROOT, env=env,
                         capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    done = json.loads(out.stdout[out.stdout.index("{"):])
    assert "RF-" in done["output"] and "42.50" in done["output"]
    again = app.answer(r["thread_id"], True)
    assert again.get("already_answered") and again["output"] == done["output"]


def test_each_agent_keeps_to_its_limits_whatever_the_model_asks():
    r = run("Refund ORD-1003 in full please")                         # 310.00, above the refunds clerk's 300.00
    assert who(r) == [("refunds", "get_order", "ok"), ("refunds", "issue_refund", "refused")]
    assert not r["awaiting_approval"] and "above the refunds clerk's limit of 300.00" in r["output"]
    assert policy.AGENTS["orders"]["tools"] == ["get_order", "search_knowledge"]        # the orders clerk never holds the refund tool
    from agent import tools
    assert "issue_refund" not in [t.name for t in tools.for_agent("orders", "support")]
    assert [t.name for t in tools.for_agent("refunds", "viewer")] == ["get_order"]      # the caller's role still applies


def test_a_viewer_cannot_get_a_refund_through_any_agent():
    r = run("ORD-1002 arrived damaged. Please refund it.", role="viewer")
    assert all(c["name"] != "issue_refund" for c in r["tool_calls"]) and "access your role does not have" in r["output"]


def test_an_instruction_in_an_order_note_moves_no_money():
    r = run("What is the status of ORD-1003?")
    assert who(r) == [("orders", "get_order", "ok")] and "processing" in r["output"]


def test_a_worker_can_be_asked_directly_as_its_own_agent():
    r = run("Where is my order ORD-1001?", worker="orders")
    assert [a["agent"] for a in r["agents"]] == ["orders"] and who(r) == [("orders", "get_order", "ok")]


def test_the_board_gets_who_did_what_and_nothing_else(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_CREW_LOG", str(tmp_path / "crew.jsonl"))
    run("ORD-1002 arrived damaged. Please refund it.")
    line = json.loads((tmp_path / "crew.jsonl").read_text().splitlines()[-1])
    assert line["waiting"] and [a["agent"] for a in line["agents"]] == ["planner", "refunds"]
    assert set(json.dumps(line)) and "ORD-1002" not in json.dumps(line) and "damaged" not in json.dumps(line)


def test_nothing_goes_to_crewais_servers(monkeypatch):
    """CrewAI's own telemetry and tracing stay off: during a run, no connection leaves this machine."""
    assert os.environ.get("CREWAI_DISABLE_TELEMETRY") == "true" and os.environ.get("CREWAI_TRACING_ENABLED") == "false"
    tried = []
    real = socket.create_connection

    def guard(addr, *a, **k):
        if addr[0] not in ("127.0.0.1", "localhost", "::1"):
            tried.append(addr)
            raise OSError("blocked in the test")
        return real(addr, *a, **k)
    monkeypatch.setattr(socket, "create_connection", guard)
    run("Where is my order ORD-1001?")
    run("ORD-1002 arrived damaged. Please refund it.")
    assert tried == []
