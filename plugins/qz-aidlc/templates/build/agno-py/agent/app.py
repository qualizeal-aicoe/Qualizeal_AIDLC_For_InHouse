"""The agent: Agno, a person's approval before any refund, hard limits, OpenTelemetry spans.

A refund pauses the run (Agno's requires_confirmation). The paused run is kept as JSON (Agno's own RunOutput.to_dict)
in the state database (agent/durable.py), so answer() carries it on from any process: after a restart, a deploy, or
from the HTTP interface (agent/server.py). Agno's usage data to Agno is off (policy.SEND_USAGE_TO_AGNO)."""
import asyncio
import json
import os

from agno.agent import Agent
from agno.run.agent import RunOutput

from . import context, durable, gateway, guardrails, policy
from .telemetry import tracer
from .tools import TOOLS

DECLINED = "A person declined this action. Do not retry it."


def _usage_data() -> bool:
    """Agno reads AGNO_TELEMETRY over the agent's own setting, so it is set here too, before any agent runs."""
    os.environ["AGNO_TELEMETRY"] = "true" if policy.SEND_USAGE_TO_AGNO else "false"
    return policy.SEND_USAGE_TO_AGNO


def _openai_compatible(model_id: str, base_url: str, api_key: str, http_client=None):
    from agno.models.openai import OpenAILike
    return OpenAILike(id=model_id, base_url=base_url, api_key=api_key, http_client=http_client, max_tokens=policy.MAX_OUTPUT_TOKENS,
                      timeout=policy.REQUEST_TIMEOUT_S, max_retries=0)


def _model(model_id: str | None = None):
    if os.environ.get("AGENT_MODE", "stub") == "stub":
        from .stub import StubModel
        return StubModel()
    if gateway.on():                                      # every call through the model gateway (gateway/litellm.yaml)
        guardrails.check_endpoint(gateway.url())
        return _openai_compatible(model_id or gateway.model(), gateway.url() + "/v1", gateway.key(),
                                  gateway.httpx_client(True, policy.REQUEST_TIMEOUT_S))
    if policy.MODEL:                                      # OpenAI, chosen by setting AGENT_MODEL; OPENAI_API_KEY from the environment
        base = os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1"
        guardrails.check_endpoint(base)                   # go-live gates 3 and 6
        from agno.models.openai import OpenAIChat
        return OpenAIChat(id=model_id or policy.MODEL, base_url=base, max_tokens=policy.MAX_OUTPUT_TOKENS,
                          timeout=policy.REQUEST_TIMEOUT_S, max_retries=0)
    guardrails.check_endpoint(policy.LOCAL_BASE_URL)
    return _openai_compatible(model_id or policy.LOCAL_MODEL, policy.LOCAL_BASE_URL, os.environ.get("OPENAI_API_KEY") or "local")


def build(model_id: str | None = None) -> Agent:
    return Agent(name="__SLUG__", model=_model(model_id), instructions=policy.SYSTEM, tools=guardrails.tools_for(TOOLS),
                 tool_call_limit=policy.MAX_TURNS, telemetry=_usage_data(), markdown=False, add_history_to_context=False,
                 retries=0)


def _window(run: RunOutput) -> None:
    """policy.CONTEXT_BUDGET on what a continued run sends (agent/context.py): the person's first message and the latest
    whole turns. A run starts from one message, so only a long run that is carried on can outgrow it."""
    msgs = run.messages or []
    kept = context.trim(msgs, policy.CONTEXT_BUDGET, size=lambda m: context.estimate({"role": m.role, "content": str(m.content or ""),
                                                                                    "tool_calls": m.tool_calls or []}),
                        is_person=lambda m: m.role == "user",
                        call_ids=lambda m: {c.get("id") for c in m.tool_calls or []} if m.role == "assistant" else set(),
                        result_id=lambda m: m.tool_call_id if m.role == "tool" else None)
    run.messages = [m for m in msgs if m.role == "system"] + [m for m in kept if m.role != "system"]


def _settle(run: RunOutput, approve: bool) -> None:
    """A person's answer on the paused call itself (what Agno continues from) and on its requirement."""
    for t in run.tools or []:
        if t.requires_confirmation and t.confirmed is None:
            t.confirmed, t.confirmation_note = approve, (None if approve else DECLINED)
    for req in run.active_requirements:
        req.confirm() if approve else req.reject(note=DECLINED)


async def arun(message: str, approve: bool | None = None, agent: Agent | None = None) -> dict:
    """approve: True or False answers the approval request; None leaves it waiting. A waiting run can be kept with
    result["state"] (save it, then call resume() when the person answers)."""
    mid = policy.pick_model(message)
    agent = agent or build(mid)
    with tracer().start_as_current_span("agent.run") as span:
        if durable.THREAD.get():
            span.set_attribute("langfuse.session.id", durable.THREAD.get())     # a thread's runs and answers group as one session
        if gateway.content_in_traces():
            span.set_attribute("langfuse.observation.input", message)
        result = await agent.arun(message)
        gate = "none"
        while result.is_paused:
            if approve is None:
                gate = "pending"
                break
            _settle(result, approve)
            gate = "ok" if approve else "denied"
            _window(result)
            result = await agent.acontinue_run(run_response=result)
        out = _result(result, gate)
        out["model"] = mid if isinstance(mid, str) else None
        span.set_attribute("agent.tool_calls", json.dumps([f"{c['name']}:{c['status']}" for c in out["tool_calls"]]))
        span.set_attribute("gen_ai.usage.input_tokens", out["usage"]["input_tokens"])
        span.set_attribute("gen_ai.usage.output_tokens", out["usage"]["output_tokens"])
        if gateway.content_in_traces():
            span.set_attribute("langfuse.observation.output", out["output"])
        return out


async def resume(saved: str, approve: bool, agent: Agent | None = None) -> dict:
    """Carry on a run that waited for a person, from the text saved in result["state"]."""
    agent = agent or build()
    run = RunOutput.from_dict(json.loads(saved))
    _settle(run, approve)
    _window(run)
    return _result(await agent.acontinue_run(run_response=run), "ok" if approve else "denied")


@guardrails.guarded
def run(message: str, approve: bool | None = None, agent: Agent | None = None) -> dict:
    return asyncio.run(arun(message, approve, agent))


@guardrails.guarded_resume
def answer(thread: str, approve: bool, saved: dict, agent: Agent | None = None) -> dict:
    """A person's answer to a run that waits, from this process or any other, from its saved run state."""
    if not saved.get("state"):
        raise RuntimeError(f"thread {thread} has no saved run state")
    return asyncio.run(resume(saved["state"], approve, agent or build(policy.pick_model(saved.get("message") or ""))))


def _parsed(x):
    """What the tool returned (JSON text here), for the grounded check and the effects."""
    try:
        return json.loads(x) if isinstance(x, str) else x
    except ValueError:
        return x


def _result(result: RunOutput, gate: str) -> dict:
    calls = []
    for t in result.tools or []:
        name = t.tool_name or ""
        if name in policy.NEEDS_APPROVAL:
            status = "pending" if t.confirmed is None else ("ok" if t.confirmed else "denied")
        else:
            status = "ok"
        calls.append({"name": name, "args": dict(t.tool_args or {}), "status": status,
                      **({"result": _parsed(t.result)} if t.result is not None and status == "ok" else {})})
    m = result.metrics
    text = result.content if isinstance(result.content, str) else ""
    waiting = [c["name"] for c in calls if c["status"] == "pending"]
    if gate == "pending":
        text = f"This needs approval from a person before it can go ahead: {', '.join(waiting)}. It is waiting; nothing has been changed."
    if result.status is not None and str(getattr(result.status, "value", result.status)) == "ERROR" and not text:
        text = "Stopped: the run could not finish."
    return {"output": text, "tool_calls": calls,
            "usage": {"input_tokens": int(getattr(m, "input_tokens", 0) or 0), "output_tokens": int(getattr(m, "output_tokens", 0) or 0),
                      "cache_read_tokens": int(getattr(m, "cache_read_tokens", 0) or 0)},
            "awaiting_approval": gate == "pending", "state": json.dumps(result.to_dict(), default=str) if gate == "pending" else None}


if __name__ == "__main__":
    import sys
    r = run(" ".join(sys.argv[1:]) or "Where is my order ORD-1001?")
    print(json.dumps({k: v for k, v in r.items() if k != "state"}, indent=2))
