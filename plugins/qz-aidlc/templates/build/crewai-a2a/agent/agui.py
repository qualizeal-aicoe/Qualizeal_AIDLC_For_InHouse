"""AG-UI, the protocol CopilotKit speaks: POST /agui runs the crew on the person's last message and sends the run back
as AG-UI events (Server-Sent Events). The agents that handled it are steps and state; the reply is one text message.

A refund that waits for a person is in the run's state (`waiting`), so the page shows what waits and for whom. An
approver who asks what waits gets the oldest refund they may answer as a call to the page's own `request_approval`
tool, which the page shows with Approve and Decline; listing what waits is the desk's own records, never a model's
answer. The approver's answer comes back as that call's result, and the desk applies it with the rules of
POST /runs/<thread>/approve: an approver only, never the person who asked, and once. Every text is a string for the
page to show as text."""
from __future__ import annotations

import json
import re
import uuid

APPROVAL_TOOL = "request_approval"
PREFIX = "approve-"
# An approver asking what waits, as the page's button words it ("What is waiting for my approval?") or close to it.
WAITING = re.compile(r"\b(?:what(?:'s| is)?\s+waiting|what\s+waits|pending|show)\b.*\bapprov", re.I)


def sse(event: dict) -> bytes:
    return b"data: " + json.dumps(event, ensure_ascii=False).encode("utf-8") + b"\n\n"


def _text(message: dict) -> str:
    c = message.get("content")
    if isinstance(c, list):                                   # parts: [{"type": "text", "text": "..."}]
        return " ".join(str(p.get("text", "")) for p in c if isinstance(p, dict)).strip()
    return str(c or "").strip()


def _say(text: str) -> list[dict]:
    mid = uuid.uuid4().hex
    return [{"type": "TEXT_MESSAGE_START", "messageId": mid, "role": "assistant"},
            {"type": "TEXT_MESSAGE_CONTENT", "messageId": mid, "delta": text or " "},
            {"type": "TEXT_MESSAGE_END", "messageId": mid}]


def summary(pending: list[dict]) -> str:
    p = (pending or [{}])[0]
    args = p.get("args") or {}
    if p.get("name") == "issue_refund":
        return f"Refund {float(args.get('amount') or 0):.2f} on {args.get('order_id', '?')}"
    return p.get("name") or "an action"


def approval_call(saved: dict, parent: str) -> list[dict]:
    """A waiting run as a call to the page's approval tool: what is asked and who asked, nothing else."""
    call = PREFIX + str(saved.get("thread"))
    args = {"thread": saved.get("thread"), "summary": summary(saved.get("pending") or []), "asked_by": saved.get("actor") or ""}
    return [{"type": "TOOL_CALL_START", "toolCallId": call, "toolCallName": APPROVAL_TOOL, "parentMessageId": parent},
            {"type": "TOOL_CALL_ARGS", "toolCallId": call, "delta": json.dumps(args)},
            {"type": "TOOL_CALL_END", "toolCallId": call}]


def result_events(r: dict, saved: dict | None) -> list[dict]:
    """A desk result as AG-UI events: a step per agent, the state (with what waits, when something does), the reply."""
    agents = [a.get("agent", "") for a in r.get("agents") or [] if isinstance(a, dict)]
    chain = [a for i, a in enumerate(agents) if a and (i == 0 or a != agents[i - 1])]
    out = []
    for a in chain:
        out += [{"type": "STEP_STARTED", "stepName": a}, {"type": "STEP_FINISHED", "stepName": a}]
    state = {"agents": chain, "outcome": r.get("outcome"), "thread": r.get("thread_id"), "ai_notice": r.get("ai_notice", ""),
             "waiting": None}
    if r.get("awaiting_approval") and saved:
        state["waiting"] = {"thread": saved.get("thread"), "summary": summary(saved.get("pending") or []), "asked_by": saved.get("actor") or ""}
    out.append({"type": "STATE_SNAPSHOT", "snapshot": state})
    return out + _say(str(r.get("output") or ""))


def what_waits(who, waiting, offers_tool: bool, self_approval: bool) -> list[dict]:
    """For an approver: how many refunds wait, and the oldest one they may answer as an approval card."""
    runs = waiting()
    mine = [x for x in runs if x.get("actor") == who.user and not self_approval]
    theirs = [x for x in runs if x not in mine]
    out = [{"type": "STATE_SNAPSHOT", "snapshot": {"agents": [], "outcome": "listed", "waiting": None, "waits": len(theirs)}}]
    if not theirs:
        own = f" {len(mine)} you asked for wait{'s' if len(mine) == 1 else ''} for another approver." if mine else ""
        return out + _say("Nothing waits for your approval." + own)
    first = theirs[0]
    n = len(theirs)
    words = _say(f"{n} refund{'s wait' if n > 1 else ' waits'} for approval. The oldest: {summary(first.get('pending') or [])}, "
                 f"asked by {first.get('actor') or 'someone'}.")
    if not offers_tool:
        return out + words + _say("An approver answers it in the support console.")
    return out + words + approval_call(first, words[0]["messageId"])


def run(body: dict, who, *, ask, answer, load, waiting, may_ask, may_approve, self_approval: bool) -> list[dict]:
    """The events for one AG-UI run. `ask(message)` and `answer(thread, approve)` run the desk; `load(thread)` reads a
    saved run and `waiting()` lists the runs that wait; `may_ask` and `may_approve` say whether this person may."""
    thread_id, run_id = str(body.get("threadId") or uuid.uuid4().hex), str(body.get("runId") or uuid.uuid4().hex)
    events = [{"type": "RUN_STARTED", "threadId": thread_id, "runId": run_id}]
    messages = [m for m in body.get("messages") or [] if isinstance(m, dict)]
    offers_tool = any(isinstance(t, dict) and t.get("name") == APPROVAL_TOOL for t in body.get("tools") or [])
    last = messages[-1] if messages else {}
    if last.get("role") == "tool" and str(last.get("toolCallId", "")).startswith(PREFIX):
        thread = str(last["toolCallId"])[len(PREFIX):]
        try:
            approve = json.loads(_text(last) or "{}").get("approve") is True
        except (ValueError, AttributeError):
            approve = False
        saved = load(thread)
        if not may_approve:
            events += _say("Not done: only an approver may answer a waiting action.")
        elif not saved:
            events += _say("Not done: there is no such run.")
        elif saved.get("actor") == who.user and not self_approval:
            events += _say("Not done: nobody approves a request they made. Ask another approver.")
        elif saved.get("status") != "awaiting_approval":
            by = saved.get("answered_by")
            events += _say(f"Not done: {by} has already answered it." if by else f"Not done: the run is {saved.get('status')}, not waiting.")
        else:
            events += result_events(answer(thread, approve), None)
            more = [x for x in waiting() if self_approval or x.get("actor") != who.user]
            if more:
                events += _say(f"{len(more)} more wait{'s' if len(more) == 1 else ''} for approval. Ask what waits to see the next one.")
    else:
        text = next((_text(m) for m in reversed(messages) if m.get("role") == "user"), "")
        if not may_ask:
            events += _say("Not done: none of your groups may use this agent.")
        elif not text:
            events += _say("Ask about an order, or for a refund.")
        elif WAITING.search(text):
            events += what_waits(who, waiting, offers_tool, self_approval) if may_approve else _say("Not done: only an approver sees what waits.")
        else:
            r = ask(text)
            events += result_events(r, load(str(r.get("thread_id"))) if r.get("awaiting_approval") else None)
    events.append({"type": "RUN_FINISHED", "threadId": thread_id, "runId": run_id})
    return events
