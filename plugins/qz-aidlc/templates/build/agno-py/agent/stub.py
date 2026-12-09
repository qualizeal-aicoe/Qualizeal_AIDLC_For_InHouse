"""A scripted stand-in for the model, for offline runs and CI. It follows fixed rules, so it proves the wiring
(tools, approval gate, limits, tracing), not the quality of a model's answers. Same rules as the other starters."""
import ast
import json
import re
from dataclasses import dataclass

from agno.models.base import Model
from agno.metrics import MessageMetrics
from agno.models.response import ModelResponse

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


def _body(output) -> dict:
    """A tool result as the model sees it: JSON text from our tools, plain text when a person declined."""
    if isinstance(output, dict):
        return output
    for parse in (json.loads, ast.literal_eval):
        try:
            v = parse(output)
            return v if isinstance(v, dict) else {"value": v}
        except (ValueError, SyntaxError, TypeError):
            continue
    return {"ok": False, "error": str(output)[:200]}


def _text(content) -> str:
    if isinstance(content, str):
        return content
    return " ".join(p.get("text", "") for p in content or [] if isinstance(p, dict))


@dataclass
class StubModel(Model):
    """Agno's model interface, answered by the rules above. Agno runs the tools, the approval pause and the limits as
    it would for any model."""
    id: str = "stub"
    name: str = "StubModel"
    provider: str = "stub"

    def invoke(self, messages, assistant_message=None, response_format=None, tools=None, tool_choice=None, run_response=None,
               compress_tool_results=False, **kwargs) -> ModelResponse:
        user = next((_text(m.content) for m in reversed(messages) if m.role == "user"), "")
        names = {c.get("id"): (c.get("function") or {}).get("name") for m in messages if m.role == "assistant" for c in m.tool_calls or []}
        results = [(names.get(m.tool_call_id) or m.tool_name or "?", _body(m.content)) for m in messages if m.role == "tool"]
        d = decide(user, results, [(t.get("function") or {}).get("name", "") for t in tools or []])
        r = ModelResponse(role="assistant")
        if "say" in d:
            r.content = d["say"]
        else:
            r.tool_calls = [{"id": f"call_{len(results) + 1}", "type": "function",
                             "function": {"name": d["call"], "arguments": json.dumps(d["args"])}}]
        tokens_in = sum(len(str(m.content or "")) + len(json.dumps(m.tool_calls or [])) for m in messages) // 4
        r.response_usage = MessageMetrics(input_tokens=tokens_in, output_tokens=24, total_tokens=tokens_in + 24)
        return r

    async def ainvoke(self, *args, **kwargs) -> ModelResponse:
        return self.invoke(*args, **kwargs)

    def invoke_stream(self, *args, **kwargs):
        yield self.invoke(*args, **kwargs)

    async def ainvoke_stream(self, *args, **kwargs):
        yield self.invoke(*args, **kwargs)

    def _parse_provider_response(self, response, **kwargs) -> ModelResponse:
        return response

    def _parse_provider_response_delta(self, response) -> ModelResponse:
        return response
