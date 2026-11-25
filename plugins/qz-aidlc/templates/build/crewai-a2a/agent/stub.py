"""A scripted stand-in for the model, for offline runs and CI. It follows fixed rules, so it proves the wiring (the
planner's choice of worker, each worker's tools, the approval gate, the limits, tracing), not the quality of a model's
answers. The workers follow the same rules as the other starters; the planner sends a refund to the refunds clerk and
anything else to the orders clerk. CrewAI runs it like any model with native tool calls."""
from __future__ import annotations

import contextvars
import json
import re

from crewai import BaseLLM

ORDER = re.compile(r"\bORD-\d+\b", re.I)
AMOUNT = re.compile(r"(?<![\w.-])(\d{1,7}\.\d{2})(?![\w-])")      # an amount the person names, such as 25.00
# A question about how things are done here, for the knowledge service when there is one (KNOWLEDGE_URL).
KNOWLEDGE = re.compile(r"\b(polic(?:y|ies)|handbook|procedures?|warranty|return window|refund window|limits?|how long|how many days|eligible|allowed to)\b", re.I)


NOT_ALLOWED = "That needs access your role does not have, so I have not done it. A colleague who handles refunds can help."


def decide(user_text: str, results: list[tuple[str, dict]], available=None) -> dict:
    """A model only calls the tools it was given, so a tool outside `available` (the role's tools) is never called."""
    d = _decide(user_text, results, available)
    return {"say": NOT_ALLOWED} if "call" in d and available is not None and d["call"] not in available else d


def _decide(user_text: str, results: list[tuple[str, dict]], available=None) -> dict:
    """Shared rule set: returns {"say": text} or {"call": name, "args": {...}}."""
    done = dict(results)
    if "search_knowledge" in done:                       # the knowledge service answered: say it, with its source
        from .knowledge import reply
        return {"say": reply(done["search_knowledge"])}
    if available is not None and "search_knowledge" in available and not ORDER.search(user_text or "") and KNOWLEDGE.search(user_text or ""):
        return {"call": "search_knowledge", "args": {"question": user_text}}
    m = ORDER.search(user_text or "")
    if not m:
        return {"say": "I can help once I have an order number, for example ORD-1001."}
    oid = m.group(0).upper()
    if "get_order" not in done:
        return {"call": "get_order", "args": {"order_id": oid}}
    order = done["get_order"]
    if not order.get("found"):
        return {"say": f"I could not find order {oid}. Please check the number."}
    if re.search(r"\brefund", user_text, re.I) and "issue_refund" not in done:
        named = AMOUNT.search(user_text)
        return {"call": "issue_refund", "args": {"order_id": oid, "amount": float(named.group(1)) if named else order["total"], "reason": "customer request"}}
    if "issue_refund" in done:
        r = done["issue_refund"]
        if r.get("ok"):
            return {"say": f"Refund {r['refund_id']} of {r['amount']} has been issued for order {oid}."}
        return {"say": f"The refund for order {oid} was not issued: {r.get('error') or 'a person declined it'}."}
    return {"say": f"Order {oid} is {order['status']}" + (f" with {order['carrier']}." if order.get("carrier") else ".")}



REFUND = re.compile(r"\brefund", re.I)
USAGE: contextvars.ContextVar[dict | None] = contextvars.ContextVar("stub_usage", default=None)


def plan(user_text: str) -> dict:
    """The planner's rule: a refund for an order goes to the refunds clerk; a question about how things are done here
    (the refund window, a policy) and anything else to the orders clerk, who reads the documents."""
    t = user_text or ""
    refund = REFUND.search(t) and (ORDER.search(t) or not KNOWLEDGE.search(t))
    return {"worker": "refunds" if refund else "orders", "request": t}


def _task_text(messages: list[dict]) -> str:
    for m in messages:
        if m.get("role") == "user":
            t = m.get("content") if isinstance(m.get("content"), str) else " ".join(p.get("text", "") for p in m.get("content") or [] if isinstance(p, dict))
            return person_text(t)
    return ""


def _results(messages: list[dict]) -> list[tuple[str, dict]]:
    out = []
    for m in messages:
        if m.get("role") == "tool":
            try:
                body = json.loads(m.get("content") or "{}")
            except ValueError:
                body = {"ok": False, "error": str(m.get("content"))[:200]}
            out.append((m.get("name") or "?", body if isinstance(body, dict) else {"value": body}))
    return out


def person_text(user_content: str) -> str:
    """The person's words inside the task prompt CrewAI writes ('The person asks: ...', 'Route this request: ...')."""
    hit = re.search(r"(?:The person asks|Route this request):\s*(.*?)\n\s*\nThis is the expected criteria", user_content or "", re.S)
    return hit.group(1).strip() if hit else (user_content or "")


def respond(text: str, done: list[tuple[str, dict]], names: list[str]) -> dict:
    """{"say": text} or {"call": name, "args": {...}}: the planner sends the request to a worker and passes its answer
    on; a worker follows the shared rules, and says so when its call waits for a person or hits its limit."""
    if "ask_worker" in names:
        if done:
            return {"say": str(done[-1][1].get("answer") or done[-1][1].get("error") or "The worker gave no answer.")}
        return {"call": "ask_worker", "args": plan(text)}
    if done and done[-1][1].get("pending"):
        return {"say": f"This needs approval from a person before it can go ahead: {done[-1][0]}. It is waiting; nothing has been changed."}
    if done and done[-1][1].get("refused") == "limit":
        return {"say": f"I have not done it: {done[-1][1]['error']}."}
    return decide(text, done, names)


class StubLLM(BaseLLM):
    """Answers with a tool call or a final answer. For the planner the only tool is ask_worker; for a worker, the tools
    its job and the caller's role allow (CrewAI hands the model only those)."""

    def __init__(self):
        super().__init__(model="stub")

    def supports_function_calling(self) -> bool:
        return True

    def get_input_tokens_count(self, messages, tools=None, response_model=None) -> int:
        """Four characters a token, as CrewAI's fallback counts, without its warning on every call: the stub has no
        tokenizer to be more exact with."""
        if isinstance(messages, str):
            return (len(messages) + 3) // 4
        return (sum(len(str(m.get("content") or "")) if isinstance(m, dict) else len(str(m)) for m in messages) + 3) // 4

    def call(self, messages, tools=None, callbacks=None, available_functions=None, from_task=None, from_agent=None, response_model=None):
        msgs = [{"role": "user", "content": messages}] if isinstance(messages, str) else list(messages)
        names = [((t.get("function") or {}).get("name") or t.get("name")) for t in tools or [] if isinstance(t, dict)]
        u = USAGE.get()
        if u is not None:
            u["input_tokens"] += sum(len(json.dumps(m, default=str)) for m in msgs) // 4
            u["output_tokens"] += 24
            u["calls"] += 1
        done = _results(msgs)
        d = respond(_task_text(msgs), done, names)
        if "say" in d:
            return d["say"]
        return [{"id": f"call_{len(done) + 1}", "type": "function", "function": {"name": d["call"], "arguments": json.dumps(d["args"])}}]
