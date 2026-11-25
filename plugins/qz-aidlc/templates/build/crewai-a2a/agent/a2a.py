"""The crew over the Agent2Agent protocol (A2A 1.0, through the a2a-sdk): three agents on one server, each with its own
agent card, so another team's agent can call the whole crew or one worker.

  /a2a/crew      the planner: sends the request to the right worker      card: /a2a/crew/.well-known/agent-card.json
  /a2a/orders    the orders clerk: orders, and how things are done here  card: /a2a/orders/.well-known/agent-card.json
  /a2a/refunds   the refunds clerk: refunds, with a person's approval    card: /a2a/refunds/.well-known/agent-card.json

  python -m agent.a2a serve [--host 127.0.0.1] [--port 9100]

Every call goes through the same guards as any other run (agent/guardrails.py): the input and output filters, the
caller's role (policy.ROLE, set by whoever starts the server, never by the message), the audit log. A refund the crew
asks for leaves the A2A task in the input-required state: nothing moves money until a person answers. The answer comes
in the same task, as a message that says approve or decline, and counts only from a caller holding the approver's
token (AGENT_A2A_APPROVER_TOKEN): another agent cannot approve its own request. Off this machine the server needs a
caller token too (AGENT_A2A_TOKEN), so nobody reaches the crew without one."""
from __future__ import annotations

import argparse
import asyncio
import hmac
import json
import os
import re
import sys

from a2a.helpers.proto_helpers import new_task_from_user_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill, Part
from google.protobuf import json_format
from google.protobuf.struct_pb2 import Value
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.responses import JSONResponse

from . import app, durable, policy

APPROVE = re.compile(r"^\s*(approve|approved|yes,? approve)\b", re.I)
DECLINE = re.compile(r"^\s*(decline|declined|reject|no,? decline)\b", re.I)
AGENTS = {
    "crew": (None, "Order support crew", "Sends each request to the worker whose job it is: orders, or refunds with a person's approval.",
             [("route", "Order support", "Answers order questions and handles refund requests", ["orders", "refunds"])]),
    "orders": ("orders", "Orders clerk", "Looks orders up and answers from the company's documents. Never moves money.",
               [("order-status", "Order status", "Where an order is, from the order system", ["orders"])]),
    "refunds": ("refunds", "Refunds clerk", "Checks the order and requests a refund up to its limit; a person approves it before it is made.",
                [("refund", "Refund an order", "A refund, made only after a person approves it", ["refunds"])]),
}


def _bearer(context: RequestContext) -> str:
    headers = (getattr(context.call_context, "state", None) or {}).get("headers") or {}
    h = headers.get("authorization") or ""
    return h[7:].strip() if h.lower().startswith("bearer ") else ""


def _same(a: str, b: str) -> bool:
    return bool(a) and bool(b) and hmac.compare_digest(a.encode(), b.encode())


def _summary(r: dict) -> Value:
    """Who did what, for a calling agent to read (a JSON part): the agents in order, each tool call with its agent and
    status, and how the run ended. No arguments and no results: those stay in the audit log."""
    v = Value()
    json_format.ParseDict({"outcome": r.get("outcome"), "agents": r.get("agents") or [], "thread_id": r.get("thread_id"),
                           "tool_calls": [{"agent": c.get("agent"), "name": c.get("name"), "status": c.get("status")} for c in r.get("tool_calls") or []]}, v)
    return v


class CrewExecutor(AgentExecutor):
    def __init__(self, worker: str | None):
        self.worker = worker

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        first = context.current_task is None
        if first:
            await event_queue.enqueue_event(new_task_from_user_message(context.message))
        u = TaskUpdater(event_queue, context.task_id, context.context_id)
        text = context.get_user_input()
        await u.start_work()
        thread = durable.thread_for_task(context.task_id) if not first else None
        if thread:                                        # an answer to a waiting refund, in the same task
            ok = APPROVE.match(text or "")
            if not (ok or DECLINE.match(text or "")):
                await u.requires_input(u.new_agent_message([Part(text="It is still waiting. Reply approve or decline.")]))
                return
            if not _same(_bearer(context), os.environ.get("AGENT_A2A_APPROVER_TOKEN", "")):
                await u.requires_input(u.new_agent_message([Part(text="Only a person with approval rights can answer this; it is still waiting.")]))
                return
            r = await asyncio.to_thread(app.answer, thread, bool(ok), approver="a2a-approver")
        else:
            r = await asyncio.to_thread(app.run, text, worker=self.worker, actor="a2a:" + (context.context_id or "client"))
            if r.get("awaiting_approval") and r.get("thread_id"):
                durable.link_task(context.task_id, r["thread_id"])
                await u.requires_input(u.new_agent_message([Part(text=r["output"] + " Reply approve or decline."), Part(data=_summary(r))]))
                return
        await u.add_artifact([Part(text=r["output"]), Part(data=_summary(r))], name="answer")
        await u.complete()

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        u = TaskUpdater(event_queue, context.task_id, context.context_id)
        thread = durable.thread_for_task(context.task_id)
        if thread:                                        # a cancelled task never leaves a refund waiting
            await asyncio.to_thread(app.answer, thread, False, approver="a2a-cancel")
        await u.cancel()


def card(name: str, base: str) -> AgentCard:
    worker, title, about, skills = AGENTS[name]
    return AgentCard(name=title, description=about, version="1.0.0",
                     supported_interfaces=[AgentInterface(url=f"{base}/a2a/{name}", protocol_binding="JSONRPC", protocol_version="1.0")],
                     capabilities=AgentCapabilities(streaming=False, push_notifications=False),
                     default_input_modes=["text/plain"], default_output_modes=["text/plain", "application/json"],
                     skills=[AgentSkill(id=i, name=n, description=d, tags=t) for i, n, d, t in skills])


def create_app(base: str) -> Starlette:
    routes = []
    for name, (worker, *_rest) in AGENTS.items():
        c = card(name, base)
        handler = DefaultRequestHandler(agent_executor=CrewExecutor(worker), task_store=InMemoryTaskStore(), agent_card=c)
        routes += create_agent_card_routes(c, card_url=f"/a2a/{name}/.well-known/agent-card.json")
        routes += create_jsonrpc_routes(handler, rpc_url=f"/a2a/{name}")
    return Starlette(routes=routes, middleware=[Middleware(CallerToken)])


class CallerToken:
    """With AGENT_A2A_TOKEN set, every request but the agent cards carries a caller token (or the approver's)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        token = os.environ.get("AGENT_A2A_TOKEN", "")
        if scope["type"] == "http" and token and not scope["path"].endswith("/.well-known/agent-card.json"):
            got = dict(scope.get("headers") or []).get(b"authorization", b"").decode("latin-1")
            ok = got.lower().startswith("bearer ") and (_same(got[7:].strip(), token) or _same(got[7:].strip(), os.environ.get("AGENT_A2A_APPROVER_TOKEN", "")))
            if not ok:
                await JSONResponse({"error": "a caller token is required"}, status_code=401)(scope, receive, send)
                return
        await self.app(scope, receive, send)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m agent.a2a", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("serve")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=int(os.environ.get("AGENT_A2A_PORT", "9100")))
    s.add_argument("--base", default="", help="the address callers use, for the agent cards (default http://<host>:<port>)")
    a = ap.parse_args(argv)
    if a.host not in ("127.0.0.1", "localhost", "::1") and not os.environ.get("AGENT_A2A_TOKEN"):
        sys.exit("Off this machine the A2A server needs AGENT_A2A_TOKEN: callers must hold a token.")
    import uvicorn
    base = a.base or f"http://{a.host}:{a.port}"
    print(json.dumps({"serving": [f"{base}/a2a/{n}" for n in AGENTS], "role": policy.ROLE}))
    uvicorn.run(create_app(base), host=a.host, port=a.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
