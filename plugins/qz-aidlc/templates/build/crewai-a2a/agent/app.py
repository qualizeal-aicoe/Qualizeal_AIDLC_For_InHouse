"""The crew: CrewAI, a planner and two workers, a person's approval before any refund, limits per agent, OpenTelemetry.

The planner reads the request and sends it to one worker with ask_worker: the orders clerk (look an order up, read
the company's documents) or the refunds clerk (check the order, request a refund). Each worker is its own CrewAI agent
with its own tools and limits (policy.AGENTS); every tool call is recorded with the agent that made it, and
result["agents"] says who did what, in order, for the gold set, the audit log and the board (`qz board`).

A refund waits for a person: the run ends with the call pending and the crew's record saved as result["state"], so
answer() makes or declines it from any process, once (agent/durable.py). Each agent is also an A2A agent
(agent/a2a.py), so another team's agents can call the crew, or one worker, over the Agent2Agent protocol."""
from __future__ import annotations

import json
import os

for _k, _v in (("CREWAI_DISABLE_TELEMETRY", "true"), ("CREWAI_DISABLE_TRACKING", "true"), ("CREWAI_TRACING_ENABLED", "false")):
    if os.environ.get("AGENT_CREWAI_TELEMETRY", "off") != "on":
        os.environ.setdefault(_k, _v)                  # nothing goes to CrewAI's servers; set before CrewAI is imported

from crewai import Agent, Crew, Process, Task             # noqa: E402
from crewai.tools import BaseTool                          # noqa: E402
from crewai.llms.hooks.base import BaseInterceptor         # noqa: E402
from pydantic import BaseModel, Field                      # noqa: E402

from . import durable, gateway, guardrails, policy, stub, tools   # noqa: E402
from .telemetry import tracer                              # noqa: E402

DECLINED = "a person declined it"
WAITING = "This needs approval from a person before it can go ahead: {names}. It is waiting; nothing has been changed."


def _live() -> bool:
    return os.environ.get("AGENT_MODE", "stub") != "stub"


def _llm(model_id: str | None = None, agent: str = "crew"):
    if not _live():
        return stub.StubLLM()
    from crewai import LLM
    if gateway.on():                                      # every call through the model gateway (gateway/litellm.yaml)
        guardrails.check_endpoint(gateway.url())
        return LLM(model="openai/" + (model_id or gateway.model()), base_url=gateway.url() + "/v1", api_key=gateway.key(),
                   max_tokens=policy.MAX_OUTPUT_TOKENS, timeout=policy.REQUEST_TIMEOUT_S, interceptor=_TraceContext())
    if policy.MODEL:                                      # OpenAI, chosen by setting AGENT_MODEL; OPENAI_API_KEY from the environment
        guardrails.check_endpoint(os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com")
        # OpenAI caches a repeated prefix of 1,024 tokens or more on its own. Each agent's instructions and tools are the
        # same on every call, byte for byte, and prompt_cache_key keeps that agent's calls on the same cache.
        return LLM(model="openai/" + (model_id or policy.MODEL), max_tokens=policy.MAX_OUTPUT_TOKENS, timeout=policy.REQUEST_TIMEOUT_S,
                   prompt_cache_key=f"{policy.CACHE_KEY}-{agent}")
    guardrails.check_endpoint(policy.LOCAL_BASE_URL)      # open source first: an open-weight model on this machine (Ollama)
    return LLM(model="openai/" + (model_id or policy.LOCAL_MODEL), base_url=policy.LOCAL_BASE_URL, api_key=os.environ.get("OPENAI_API_KEY") or "local",
               max_tokens=policy.MAX_OUTPUT_TOKENS, timeout=policy.REQUEST_TIMEOUT_S)


class _TraceContext(BaseInterceptor):
    """The run's W3C trace context on every call to the gateway, so it files the call inside the run's trace."""

    def on_outbound(self, message):
        message.headers.update(gateway.trace_context())
        return message

    def on_inbound(self, message):
        return message

    async def aon_outbound(self, message):
        return self.on_outbound(message)

    async def aon_inbound(self, message):
        return message


def _agent(name: str, tool_list: list[BaseTool], model_id: str | None) -> Agent:
    a = policy.AGENTS[name]
    return Agent(role=a["role"], goal=a["goal"], backstory=a["backstory"] + "\n" + policy.SYSTEM, tools=tool_list, llm=_llm(model_id, name),
                 max_iter=min(a["max_iter"], policy.MAX_TURNS), allow_delegation=False, verbose=False, cache=False, memory=False)


def _note(agent: str, did: str, status: str = "done") -> None:
    run = tools.RUN.get()
    run["agents"].append({"agent": agent, "did": did, "status": status})


# ---------------------------------------------------------------------- the workers
def work(worker: str, request: str, model_id: str | None = None) -> str:
    """One worker's task on one request, inside a crew run (tools.RUN). Its answer, or why it stopped."""
    if worker not in policy.WORKERS:
        return f"There is no worker called {worker}."
    run = tools.RUN.get()
    before = len(run["calls"])
    who = guardrails.role()
    agent = _agent(worker, tools.for_agent(worker, who), model_id)
    task = Task(description="The person asks: {message}", expected_output="A short, plain answer for the person, built only from the tools' results.",
                agent=agent)
    with tracer().start_as_current_span("crew.worker") as span:
        span.set_attribute("crew.agent", worker)
        try:
            out = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False).kickoff(inputs={"message": request})
            text = str(out.raw or "")
        except Exception as e:                            # a framework failure is recorded as the worker's, then the run fails
            _note(worker, f"stopped: {type(e).__name__}", "failed")
            raise
    mine = [c["name"] for c in run["calls"][before:]]
    waiting = run["pending"] is not None and run["pending"]["agent"] == worker
    if waiting:
        text = WAITING.format(names=run["pending"]["name"])
    _note(worker, ", ".join(mine) if mine else "answered without a tool", "waiting for a person" if waiting else "done")
    return text


class WorkerArgs(BaseModel):
    worker: str = Field(description="orders (look an order up, how things are done here) or refunds (a refund)")
    request: str = Field(description="The person's request, in their words")


class AskWorker(BaseTool):
    """The planner's one tool: send the request to a worker and bring back its answer. Inside one process the worker
    runs here; agent/a2a.py exposes the same workers to other processes and teams over A2A."""
    name: str = "ask_worker"
    description: str = "Send the person's request to one worker: orders or refunds. Returns that worker's answer."
    args_schema: type[BaseModel] = WorkerArgs
    model_id: str | None = None

    def _run(self, worker: str, request: str) -> str:
        run = tools.RUN.get()
        run["counts"]["planner"] = run["counts"].get("planner", 0) + 1
        if run["counts"]["planner"] > policy.AGENTS["planner"]["max_tool_calls"]:
            return json.dumps({"ok": False, "error": f"the planner may ask workers {policy.AGENTS['planner']['max_tool_calls']} times in a run"})
        _note("planner", f"asked the {policy.AGENTS.get(worker, {}).get('title', worker)}")
        return json.dumps({"worker": worker, "answer": work(worker.strip().lower(), request, self.model_id)})


# ---------------------------------------------------------------------- a run
def _new_run(approve: bool | None) -> dict:
    return {"calls": [], "agents": [], "counts": {}, "approve": approve, "pending": None}


def _crew(message: str, approve: bool | None, model_id: str | None, worker: str | None) -> dict:
    run = _new_run(approve)
    token, usage = tools.RUN.set(run), stub.USAGE.set({"input_tokens": 0, "output_tokens": 0, "calls": 0})
    try:
        with tracer().start_as_current_span("agent.run") as span:
            if durable.THREAD.get():
                span.set_attribute("langfuse.session.id", durable.THREAD.get())
            if gateway.content_in_traces():
                span.set_attribute("langfuse.observation.input", message)
            if worker:                                    # one worker, asked directly (an A2A call to it)
                text = work(worker, message, model_id)
            else:
                planner = _agent("planner", [AskWorker(model_id=model_id)], model_id)
                task = Task(description="Route this request: {message}", expected_output="The worker's answer, passed on as it is.", agent=planner)
                out = Crew(agents=[planner], tasks=[task], process=Process.sequential, verbose=False).kickoff(inputs={"message": message})
                text = str(out.raw or "")
                if run["pending"] is not None:
                    text = WAITING.format(names=run["pending"]["name"])
            span.set_attribute("agent.tool_calls", json.dumps([f"{c['agent']}:{c['name']}:{c['status']}" for c in run["calls"]]))
            span.set_attribute("crew.agents", json.dumps([a["agent"] for a in run["agents"]]))
            if gateway.content_in_traces():
                span.set_attribute("langfuse.observation.output", text)
        u = stub.USAGE.get()
        log(run["agents"], run["calls"], run["pending"] is not None)
        return _result(message, text, run, u)
    finally:
        tools.RUN.reset(token)
        stub.USAGE.reset(usage)


def log(agents: list[dict], calls: list[dict], waiting: bool) -> None:
    """One line per run or answer in .agent/crew.jsonl: who did what and whether it waits. `qz board` shows it as who
    is doing what; nothing in it but agent names, tool names and statuses."""
    import datetime as _dt
    p = os.environ.get("AGENT_CREW_LOG", os.path.join(".agent", "crew.jsonl"))
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    line = {"at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"), "thread": durable.THREAD.get() or "",
            "agents": [{"agent": a["agent"], "did": a["did"], "status": a["status"]} for a in agents],
            "calls": [{"agent": c.get("agent"), "name": c.get("name"), "status": c.get("status")} for c in calls], "waiting": waiting}
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")


def _result(message: str, text: str, run: dict, usage: dict) -> dict:
    waiting = run["pending"] is not None
    state = json.dumps({"message": message, "calls": run["calls"], "agents": run["agents"], "pending": run["pending"]}) if waiting else None
    return {"output": text, "tool_calls": [dict(c) for c in run["calls"]], "agents": list(run["agents"]),
            "usage": {"input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"], "cache_read_tokens": 0},
            "awaiting_approval": waiting, "state": state}


@guardrails.guarded
def run(message: str, approve: bool | None = None, worker: str | None = None) -> dict:
    """approve: True or False answers the approval request in this call; None leaves it waiting (result["state"]).
    worker: ask one worker directly instead of the planner (what an A2A call to that worker does)."""
    mid = policy.pick_model(message)
    out = _crew(message, approve, mid if _live() else None, worker)
    out["model"] = mid if isinstance(mid, str) and _live() else None
    return out


@guardrails.guarded_resume
def answer(thread: str, approve: bool, saved: dict) -> dict:
    """A person's answer to a run that waits, from this process or any other: the waiting refund is made (once) or
    declined, and the reply says which."""
    if not saved.get("state"):
        raise RuntimeError(f"thread {thread} has no saved run state")
    st = json.loads(saved["state"])
    p = st["pending"]
    calls = st["calls"]
    call = next(c for c in reversed(calls) if c["name"] == p["name"] and c["status"] == "pending")
    if approve:
        res = tools.refund_now(p["args"])
        call.update(status="ok", result=res)
    else:
        res = {"ok": False, "error": DECLINED}
        call.update(status="denied", result=res)
    agents = st["agents"] + [{"agent": p["agent"], "did": f"{p['name']} {'approved by a person' if approve else 'declined by a person'}", "status": "done"}]
    done = [(c["name"], c.get("result") or {}) for c in calls if c.get("agent") == p["agent"] and c["status"] in ("ok", "denied")]
    text = _reply(st["message"], done, p["agent"])
    log(agents, calls, False)
    return {"output": text, "tool_calls": calls, "agents": agents, "usage": {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0},
            "awaiting_approval": False, "state": None}


def _reply(message: str, done: list[tuple[str, dict]], worker: str) -> str:
    """The worker's last word once the person has answered: the scripted rules offline; live, the same worker writes it
    from the results, with no tools, so it can only report what happened."""
    if not _live():
        return stub.decide(message, done, policy.AGENTS[worker]["tools"]).get("say", "")
    a = _agent(worker, [], None)
    facts = json.dumps([{"tool": n, "result": r} for n, r in done])
    t = Task(description="The person asked: {message}\nWhat happened, from the tools: {facts}\nTell the person, in one or two sentences.",
             expected_output="A short, plain answer that reports only what the results say.", agent=a)
    return str(Crew(agents=[a], tasks=[t], process=Process.sequential, verbose=False).kickoff(inputs={"message": message, "facts": facts}).raw or "")


if __name__ == "__main__":
    import sys
    r = run(" ".join(sys.argv[1:]) or "Where is my order ORD-1001?")
    print(json.dumps({k: v for k, v in r.items() if k != "state"}, indent=2))
