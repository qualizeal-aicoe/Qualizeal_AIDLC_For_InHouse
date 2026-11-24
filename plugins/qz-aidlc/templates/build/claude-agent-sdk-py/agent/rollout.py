"""Trust before automation: how far the agent may act on its own. One setting, policy.ROLLOUT (or AGENT_ROLLOUT):

  shadow  The agent proposes and nothing runs. What it would have done is kept as a proposal, and a person records
          what they did (POST /runs/<thread>/decided), so the agent builds a record against people before it acts.
  assist  Every action that changes something waits for a person: the default, and where every agent starts.
  auto    An action runs without a person only when every rule below holds; otherwise it waits, as in assist:
            - the tool may run on its own at all, within its amount limit (policy.AUTO_LIMITS)
            - the order numbers and amounts in its arguments came from the person or a tool, none made up
            - neither filter found anything in the message (no masked number, no secret)
            - the role may act on its own (policy.AUTO_ROLES)
            - on this tool, people agreed with the agent's proposals at least policy.AUTO_MATCH_FLOOR of the time over
              at least policy.AUTO_MIN_CASES decisions (the last policy.AUTO_WINDOW of them)

Before any of that, at the gate: a call whose arguments fail their schema (policy.TOOL_ARGS) is refused there and
then, so a person is never asked to approve it and nothing runs.

Each proposal, and what a person decided about it, is a row in the state database's `decisions` table: approve or
decline in assist, a person's record in shadow, and "auto" where the rules let it run, which never counts as a
person agreeing. `python -m agent.rollout` prints each tool's record."""
from __future__ import annotations

import json
import os

from . import durable, guardrails, policy

MODES = ("shadow", "assist", "auto")
PEOPLE = ("person", "shadow")         # decisions that count towards the agent's record
SHADOW = ("Proposed for a person to decide: {what}. Nothing has been changed; the proposal is kept with this run, and a "
          "person records what they did.")
REFUSED = "That was refused before anything ran: {why}. Nothing has been changed."


def mode() -> str:
    """The rollout mode now: AGENT_ROLLOUT, else policy.ROLLOUT. Anything else is treated as assist (fail safe)."""
    m = (os.environ.get("AGENT_ROLLOUT") or getattr(policy, "ROLLOUT", "assist") or "assist").strip().lower()
    return m if m in MODES else "assist"


def _short(name: str) -> str:
    return str(name or "").split("__")[-1]


def _what(calls: list[dict]) -> str:
    out = []
    for c in calls:
        args = ", ".join(f"{k} {v:.2f}" if isinstance(v, float) else f"{k} {v}" for k, v in (c.get("args") or {}).items() if k != "reason")
        out.append(f"{_short(c['name'])} ({args})" if args else _short(c["name"]))
    return "; ".join(out) or "an action"


def at_gate(result: dict) -> dict:
    """A run that stopped at the approval gate, before it is kept: a call with arguments that fail their schema is
    refused here (nobody is asked); in shadow, every waiting call becomes a proposal and the run ends. In assist and
    auto the run still waits; after_wait() decides whether auto may answer it."""
    pending = [c for c in result.get("tool_calls") or [] if c.get("status") == "pending"]
    if not pending:
        return result
    bad = {id(c): guardrails.check_args(c["name"], c.get("args") or {}) for c in pending}
    if any(bad.values()):
        why = []
        for c in pending:
            if bad[id(c)]:
                c["status"], c["error"] = "invalid", "; ".join(bad[id(c)])
                why.append(f"{_short(c['name'])}: {c['error']}")
            else:
                c["status"] = "denied"                         # never asked: the run stops with nothing done
        result.update(awaiting_approval=False, output=REFUSED.format(why="; ".join(why)), ai_generated=False)
        result.setdefault("guard", {})["arguments"] = why
        result["rollout"] = {"mode": mode(), "auto": False}
        return result
    m = mode()
    result["rollout"] = {"mode": m}
    if m == "shadow":
        propose(result["thread_id"], pending, "shadow")        # a person's record of what they did settles it later
        for c in pending:
            c["status"] = "proposed"
        result.update(awaiting_approval=False, proposed=True, output=SHADOW.format(what=_what(pending)), ai_generated=False)
    return result


def propose(thread: str, calls: list[dict], m: str) -> None:
    con = durable.connect()
    try:
        for c in calls:
            con.execute("INSERT INTO decisions (thread, tool, args, mode, proposed) VALUES (?, ?, ?, ?, ?)",
                        (thread, _short(c["name"]), json.dumps(c.get("args") or {}, sort_keys=True, default=str), m, durable._now()))
    finally:
        con.close()


def decide(thread: str, approve: bool, by: str, how: str) -> int:
    """What a person (or the rules, how="auto") decided about a thread's open proposals. Returns how many it settled."""
    con = durable.connect()
    try:
        cur = con.execute("UPDATE decisions SET decided = ?, approve = ?, by = ?, how = ? WHERE thread = ? AND decided IS NULL",
                          (durable._now(), 1 if approve else 0, by, how, thread))
        return cur.rowcount
    finally:
        con.close()


def open_proposals(thread: str) -> list[dict]:
    con = durable.connect()
    try:
        rows = con.execute("SELECT tool, args FROM decisions WHERE thread = ? AND decided IS NULL", (thread,)).fetchall()
    finally:
        con.close()
    return [{"tool": t, "args": json.loads(a or "{}")} for t, a in rows]


def record(tool: str) -> dict:
    """The agent's record on one tool: how many of its last proposals people decided, and how many they agreed with."""
    con = durable.connect()
    try:
        rows = con.execute("SELECT approve FROM decisions WHERE tool = ? AND decided IS NOT NULL AND how IN (?, ?) ORDER BY id DESC LIMIT ?",
                           (_short(tool), *PEOPLE, int(policy.AUTO_WINDOW))).fetchall()
    finally:
        con.close()
    n, k = len(rows), sum(1 for (a,) in rows if a)
    return {"tool": _short(tool), "cases": n, "matched": k, "rate": round(k / n, 4) if n else None}


def _facts(args: dict) -> str:
    return " ".join(f"{v:.2f}" if isinstance(v, float) else str(v) for k, v in args.items() if k != "reason")


def reasons(call: dict, result: dict, message: str, role: str) -> list[str]:
    """Why this call may not run on its own; empty when every rule holds."""
    name, args = _short(call["name"]), call.get("args") or {}
    why = []
    limit = policy.AUTO_LIMITS.get(name)
    if limit is None:
        why.append(f"{name} never runs on its own (policy.AUTO_LIMITS)")
    elif limit is not True:
        amount = args.get("amount")
        if not isinstance(amount, (int, float)) or isinstance(amount, bool) or amount > limit:
            why.append(f"the amount {amount} is over the limit for acting alone ({limit:.2f})")
    if role not in policy.AUTO_ROLES:
        why.append(f"the role {role!r} does not act on its own (policy.AUTO_ROLES)")
    guard = result.get("guard") or {}
    if guard.get("input") or guard.get("output"):
        why.append("a filter found something in the message: " + ", ".join((guard.get("input") or []) + (guard.get("output") or [])))
    sources = [message, policy.SYSTEM] + [c.get("result") for c in result.get("tool_calls") or [] if c.get("result") is not None]
    bad = guardrails.ungrounded(_facts(args), sources)
    if bad:
        why.append("not grounded in what the person wrote or a tool returned: " + ", ".join(bad))
    rec = record(name)
    if rec["cases"] < policy.AUTO_MIN_CASES:
        why.append(f"people have decided {rec['cases']} of its proposals on {name}; acting alone needs {policy.AUTO_MIN_CASES}")
    elif rec["rate"] < policy.AUTO_MATCH_FLOOR:
        why.append(f"people agreed with {rec['rate']:.0%} of its proposals on {name}; acting alone needs {policy.AUTO_MATCH_FLOOR:.0%}")
    return why


def after_wait(result: dict, message: str, role: str, actor: str) -> dict:
    """A run that is kept waiting for a person: its proposals are recorded, and in auto, when every rule holds for
    every waiting call, the rules answer it now (approver "auto") instead of a person."""
    thread = result["thread_id"]
    pending = [c for c in result.get("tool_calls") or [] if c.get("status") == "pending"]
    m = mode()
    propose(thread, pending, m)
    if m != "auto":
        return result
    why = [w for c in pending for w in reasons(c, result, message, role)]
    if why:
        result["rollout"] = {"mode": "auto", "auto": False, "why": why}
        return result
    answer = guardrails.resume_function()
    if answer is None:
        result["rollout"] = {"mode": "auto", "auto": False, "why": ["no resume function is registered"]}
        return result
    done = answer(thread, True, approver="auto")
    done["rollout"] = {"mode": "auto", "auto": True}
    return done


def main(argv: list[str] | None = None) -> int:
    tools = sorted({t for names in policy.ROLES.values() for t in names if t in policy.NEEDS_APPROVAL})
    print(json.dumps({"mode": mode(), "floor": policy.AUTO_MATCH_FLOOR, "min_cases": policy.AUTO_MIN_CASES,
                      "record": [record(t) for t in tools]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
