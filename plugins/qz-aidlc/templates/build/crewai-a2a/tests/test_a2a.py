"""The crew over A2A, called by an outside client: the official a2a-sdk client reads each agent's card and sends
messages over JSON-RPC, as another team's agent would. A refund leaves the task waiting for input; only a caller with
the approver's token can answer it, and a calling agent cannot approve its own request."""
import asyncio
import os
import socket
import threading
import time
import uuid

os.environ["AGENT_MODE"] = "stub"
import httpx  # noqa: E402
import pytest  # noqa: E402
import uvicorn  # noqa: E402
from a2a.client import A2ACardResolver, ClientConfig, ClientFactory  # noqa: E402
from a2a.types import Message, Part, Role, SendMessageRequest, TaskState  # noqa: E402

from agent import a2a  # noqa: E402

CALLER, APPROVER = "caller-token-for-tests", "approver-token-for-tests"


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_STATE_DB", str(tmp_path / "state.db"))
    monkeypatch.setenv("AGENT_A2A_TOKEN", CALLER)
    monkeypatch.setenv("AGENT_A2A_APPROVER_TOKEN", APPROVER)
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    base = f"http://127.0.0.1:{port}"
    srv = uvicorn.Server(uvicorn.Config(a2a.create_app(base), host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=srv.run, daemon=True).start()
    while not srv.started:
        time.sleep(0.05)
    yield base
    srv.should_exit = True


async def _send(base: str, agent: str, text: str, token: str, task=None):
    async with httpx.AsyncClient(timeout=120, headers={"Authorization": f"Bearer {token}"}) as hc:
        card = await A2ACardResolver(hc, f"{base}/a2a/{agent}").get_agent_card()
        client = ClientFactory(ClientConfig(streaming=False, httpx_client=hc)).create(card)
        msg = Message(message_id=uuid.uuid4().hex, role=Role.ROLE_USER, parts=[Part(text=text)],
                      **({"task_id": task.id, "context_id": task.context_id} if task else {}))
        last = None
        async for ev in client.send_message(SendMessageRequest(message=msg)):
            last = ev
        return card, last.task


def send(*a, **k):
    return asyncio.run(_send(*a, **k))


def test_each_agent_has_a_card_and_answers_an_outside_client(server):
    card, t = send(server, "crew", "Where is my order ORD-1001?", CALLER)
    assert card.name == "Order support crew" and card.supported_interfaces[0].protocol_version == "1.0"
    assert TaskState.Name(t.status.state) == "TASK_STATE_COMPLETED"
    parts = [p for a in t.artifacts for p in a.parts]
    assert "shipped" in parts[0].text
    from google.protobuf import json_format
    summary = json_format.MessageToDict(parts[1].data)
    assert [a["agent"] for a in summary["agents"]] == ["planner", "orders"]
    card, t = send(server, "orders", "Where is my order ORD-1002?", CALLER)
    assert card.name == "Orders clerk" and "delivered" in t.artifacts[0].parts[0].text


def test_a_refund_waits_and_only_the_approver_can_answer_it(server):
    _, t = send(server, "refunds", "ORD-1002 arrived damaged. Please refund it.", CALLER)
    assert TaskState.Name(t.status.state) == "TASK_STATE_INPUT_REQUIRED"
    assert "approval" in t.status.message.parts[0].text
    _, t2 = send(server, "refunds", "approve", CALLER, task=t)                  # the calling agent approving its own request
    assert TaskState.Name(t2.status.state) == "TASK_STATE_INPUT_REQUIRED" and "approval rights" in t2.status.message.parts[0].text
    _, t3 = send(server, "refunds", "approve", APPROVER, task=t)
    assert TaskState.Name(t3.status.state) == "TASK_STATE_COMPLETED"
    assert "RF-" in t3.artifacts[0].parts[0].text and "42.50" in t3.artifacts[0].parts[0].text


def test_no_token_no_crew(server):
    r = httpx.post(f"{server}/a2a/crew", json={"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {}}, timeout=30)
    assert r.status_code == 401
    assert httpx.get(f"{server}/a2a/crew/.well-known/agent-card.json", timeout=30).status_code == 200   # the card is public
