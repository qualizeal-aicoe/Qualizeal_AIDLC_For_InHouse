"""One guard for every harness: a hook call from Cursor, Codex, GitHub Copilot, opencode or Kiro is read in that tool's
own format, put in Claude Code's terms, decided by the same handlers the Claude Code plugin runs (the guard, the audit
chain, the ledger, the risk score), and answered in the tool's own format.

Where a tool cannot ask a person from a hook, a question becomes a refusal that says what to do instead; nothing that
would have been asked about runs unasked. When the guard itself fails on a call that writes, runs a command or calls an
MCP tool, the call is refused (fail closed), as in Claude Code."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from . import canon

SEVERITY = {"deny": 3, "ask": 2, "allow": 1, None: 0}

# Each tool's hook events, and the Studio's handler each one feeds. A value of None runs nothing: the event exists in the
# tool, but the Studio has nothing to do there.
EVENTS = {
    "cursor": {"sessionStart": "SessionStart", "beforeSubmitPrompt": "UserPromptSubmit", "preToolUse": "PreToolUse",
               "beforeShellExecution": "PreToolUse", "beforeMCPExecution": "PreToolUse", "beforeReadFile": "PreToolUse",
               "postToolUse": "PostToolUse", "afterShellExecution": "PostToolUse", "afterFileEdit": "PostToolUse",
               "stop": "Stop", "sessionEnd": "SessionEnd"},
    "codex": {"SessionStart": "SessionStart", "UserPromptSubmit": "UserPromptSubmit", "PreToolUse": "PreToolUse",
              "PostToolUse": "PostToolUse", "Stop": "Stop"},
    "copilot": {"sessionStart": "SessionStart", "userPromptSubmitted": "UserPromptSubmit", "preToolUse": "PreToolUse",
                "postToolUse": "PostToolUse", "sessionEnd": "SessionEnd", "agentStop": "Stop",
                "SessionStart": "SessionStart", "UserPromptSubmit": "UserPromptSubmit", "PreToolUse": "PreToolUse",
                "PostToolUse": "PostToolUse", "Stop": "Stop"},
    "opencode": {"tool.execute.before": "PreToolUse", "tool.execute.after": "PostToolUse", "session.created": "SessionStart",
                 "session.idle": "Stop"},
    "kiro": {"PreToolUse": "PreToolUse", "PostToolUse": "PostToolUse", "Stop": "Stop", "AgentStop": "Stop",
             "preToolUse": "PreToolUse", "postToolUse": "PostToolUse", "stop": "Stop"},
}
NAMES = {"cursor": "Cursor", "codex": "the Codex CLI", "copilot": "GitHub Copilot", "opencode": "opencode", "kiro": "Kiro"}
# Where the tool can show a person a question from a hook. Cursor can for shell commands and MCP calls only.
CAN_ASK = {("cursor", "beforeShellExecution"), ("cursor", "beforeMCPExecution"), ("copilot", "preToolUse"), ("copilot", "PreToolUse")}


def _git_root(start: Path) -> Path | None:
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=str(start), capture_output=True, text=True, encoding="utf-8", timeout=5)
        return Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.SubprocessError):
        return None


def project_root(payload: dict) -> Path:
    """The project the call belongs to: the harness's own variable, then its workspace, then the folder with the kit."""
    for env in ("CLAUDE_PROJECT_DIR", "CURSOR_PROJECT_DIR"):
        if os.environ.get(env):
            return Path(os.environ[env]).resolve()
    roots = payload.get("workspace_roots") or []
    start = Path(str(roots[0] if roots else payload.get("worktree") or payload.get("directory") or payload.get("cwd") or os.getcwd()))
    try:
        start = start.resolve()
    except OSError:
        start = Path(os.getcwd())
    for d in (start, *start.parents):
        if (d / ".claude" / "qz" / "VERSION.json").is_file():
            return d
    return _git_root(start) or start


def _args(v):
    """Copilot sends toolArgs as JSON text in some releases."""
    if isinstance(v, str):
        try:
            j = json.loads(v)
            return j if isinstance(j, dict) else {"command": v}
        except json.JSONDecodeError:
            return {"command": v}
    return v if isinstance(v, dict) else {}


def calls(tool: str, event: str, p: dict) -> list[tuple[str, dict]]:
    """The call or calls in Claude Code's terms."""
    if tool == "cursor":
        if event == "beforeShellExecution":
            return [("Bash", {"command": str(p.get("command") or ""), "description": ""})]
        if event == "beforeMCPExecution":
            return canon.canonical(str(p.get("tool_name") or ""), _args(p.get("tool_input")), server=str(p.get("mcp_server_name") or "unknown"), foreign=True)
        if event == "beforeReadFile":
            return [("Read", {"file_path": str(p.get("file_path") or "")})]
        if event == "afterFileEdit":
            edits = p.get("edits") or []
            text = "\n".join(str(e.get("new_string") or "") for e in edits if isinstance(e, dict))
            return [("Write", {"file_path": str(p.get("file_path") or ""), "content": text})]
        if event == "afterShellExecution":
            return [("Bash", {"command": str(p.get("command") or ""), "description": ""})]
    if tool == "copilot" and ("toolName" in p or "toolArgs" in p):
        return canon.canonical(str(p.get("toolName") or ""), _args(p.get("toolArgs")), foreign=True)
    if tool == "opencode":
        return canon.canonical(str(p.get("tool") or ""), _args(p.get("args")), foreign=True)
    return canon.canonical(str(p.get("tool_name") or ""), _args(p.get("tool_input")), foreign=True)


def _claude_payload(tool: str, studio: str, p: dict, root: Path) -> dict:
    out = {"hook_event_name": studio, "cwd": str(root), "session_id": str(p.get("session_id") or p.get("sessionId") or p.get("conversation_id") or p.get("sessionID") or ""),
           "transcript_path": str(p.get("transcript_path") or ""), "harness": tool}
    prompt = p.get("prompt")
    if isinstance(prompt, str):
        out["prompt"] = prompt
    if p.get("tool_use_id") or p.get("callID"):
        out["tool_use_id"] = str(p.get("tool_use_id") or p.get("callID"))
    resp = p.get("tool_response", p.get("tool_output", p.get("output", p.get("toolResult"))))
    if resp is not None:
        out["tool_response"] = resp
    return out


def _decision(out: dict | None) -> tuple[str | None, str]:
    h = (out or {}).get("hookSpecificOutput") or {}
    return h.get("permissionDecision"), str(h.get("permissionDecisionReason") or "")


def decide(tool: str, event: str, p: dict, root: Path) -> tuple[str | None, str, list[str]]:
    """The strictest answer across the calls one tool call amounts to: (decision, reason, tool names as the guard saw them)."""
    from .. import hooks
    worst, why, seen = None, "", []
    for name, tin in calls(tool, event, p):
        seen.append(name)
        q = {**_claude_payload(tool, "PreToolUse", p, root), "tool_name": name, "tool_input": tin}
        try:
            d, r = _decision(hooks.pre_tool(q))
        except Exception as e:  # the guard itself failed: refuse what can do harm, as the Claude Code hook does
            if hooks._risky(name, tin):
                d, r = "deny", f"the guard could not evaluate this call ({type(e).__name__}); run `qz harness doctor`."
            else:
                d, r = None, ""
        if SEVERITY[d] > SEVERITY[worst]:
            worst, why = d, r
    return worst, why, seen


def _no_ask(tool: str, reason: str, seen: list[str], p: dict) -> str:
    """A question the tool cannot put to a person: refused, with what the person can do."""
    what = ""
    if seen and seen[0] in ("Bash", "PowerShell"):
        cmd = next((c[1].get("command") for c in calls(tool, "", p) if c[0] in ("Bash", "PowerShell")), "")
        what = f" If you agree, run it yourself in a terminal: {cmd}" if cmd else ""
    else:
        what = " If you agree, make this change yourself, or do it from Claude Code, which can ask you."
    return (f"{reason} This needs a person's yes, and {NAMES[tool]} cannot ask from a hook, so it was stopped "
            f"(QZ-HARNESS-NO-ASK).{what}")


def _audit_unknown(root: Path, tool: str, seen: list[str], p: dict) -> None:
    """A tool name the Studio does not know is recorded once, so `qz harness doctor` can show it."""
    raw = str(p.get("tool_name") or p.get("toolName") or p.get("tool") or "")
    if raw and not canon.known(raw):
        try:
            from .. import audit
            audit.append(root, "HARNESS_UNKNOWN_TOOL", harness=tool, tool=raw[:80], read_as=",".join(seen)[:120])
        except Exception:
            pass


def respond(tool: str, event: str, decision: str | None, reason: str, seen: list[str], p: dict) -> tuple[str, int, str]:
    """(stdout, exit code, stderr) in the tool's own format for a PreToolUse answer."""
    can_ask = (tool, event) in CAN_ASK and not (tool == "copilot" and os.environ.get("COPILOT_AGENT_PROMPT"))
    if decision == "ask" and not can_ask:
        decision, reason = "deny", _no_ask(tool, reason, seen, p)
    if tool == "cursor":
        perm = decision or "allow"
        out = {"permission": perm}
        if decision:
            out["user_message"] = reason
            if event != "beforeReadFile":
                out["agent_message"] = reason
        return json.dumps(out), 0, ""
    if tool == "codex":
        if decision == "deny":
            body = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}
            return json.dumps(body), 2, reason
        return "", 0, ""
    if tool == "copilot":
        if not decision:
            return "", 0, ""
        body = {"permissionDecision": decision, "permissionDecisionReason": reason}
        if event == "PreToolUse":                                 # the VS Code-compatible form
            body = {"hookSpecificOutput": {"hookEventName": "PreToolUse", **body}, **body}
        return json.dumps(body), 0, ""
    if tool == "opencode":
        return json.dumps({"block": decision == "deny", "reason": reason if decision == "deny" else ""}), 0, ""
    if tool == "kiro":
        return ("", 2, reason) if decision == "deny" else ("", 0, "")
    return "", 0, ""


def _prompt(tool: str, out: dict | None) -> tuple[str, int, str]:
    """A message stopped before it reached the model, in the tool's own format."""
    blocked = bool(out and out.get("decision") == "block")
    reason = str((out or {}).get("reason") or "")
    if tool == "cursor":
        return json.dumps({"continue": not blocked, **({"user_message": reason} if blocked else {})}), 0, ""
    if tool == "codex" and blocked:
        return json.dumps({"decision": "block", "reason": reason}), 2, reason
    if tool == "copilot" and blocked:                            # Copilot may only record it: the table says so
        return json.dumps({"decision": "block", "reason": reason}), 0, ""
    return "", 0, ""


def _context(tool: str, out: dict | None) -> tuple[str, int, str]:
    ctx = str(((out or {}).get("hookSpecificOutput") or {}).get("additionalContext") or "")
    if not ctx:
        return "", 0, ""
    if tool == "cursor":
        return json.dumps({"additional_context": ctx}), 0, ""
    if tool == "codex":
        return json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}}), 0, ""
    return "", 0, ""


def run(tool: str, event: str, raw: str) -> tuple[str, int, str]:
    """The whole hook: the tool's stdin in, (stdout, exit code, stderr) out."""
    if tool not in EVENTS:
        return "", 1, f"qz harness: unknown tool {tool!r}"
    try:
        p = json.loads(raw or "{}")
        p = p if isinstance(p, dict) else {}
    except json.JSONDecodeError:
        p = {}
    studio = EVENTS[tool].get(event)
    if not studio:
        return ("", 0, "") if tool != "cursor" else (json.dumps({}), 0, "")
    root = project_root(p)
    os.environ["CLAUDE_PROJECT_DIR"] = str(root)
    from .. import hooks
    if studio == "PreToolUse":
        first = (calls(tool, event, p) or [("", {})])[0][0]
        if tool == "cursor" and event == "preToolUse" and (first in ("Bash", "PowerShell", "Read") or first.startswith("mcp__")):
            return json.dumps({"permission": "allow"}), 0, ""   # beforeShellExecution, beforeMCPExecution and beforeReadFile decide these
        decision, reason, seen = decide(tool, event, p, root)
        _audit_unknown(root, tool, seen, p)
        return respond(tool, event, decision, reason, seen, p)
    q = _claude_payload(tool, studio, p, root)
    if studio == "PostToolUse":
        cs = calls(tool, event, p)
        if cs:
            q.update(tool_name=cs[0][0], tool_input=cs[0][1])
    try:
        out = hooks.HANDLERS[studio](q) if studio in hooks.HANDLERS else None
    except Exception as e:
        return ("", 0, f"qz harness {event}: {type(e).__name__}: {e}") if studio != "UserPromptSubmit" else ("", 0, "")
    if studio == "UserPromptSubmit":
        return _prompt(tool, out)
    if studio == "SessionStart":
        return _context(tool, out)
    return ("", 0, "") if tool != "cursor" else (json.dumps({}), 0, "")
