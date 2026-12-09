"""`qz harness doctor`: is the Studio's layer in place for each tool installed here, and does the guard answer?

For each tool it checks the files the Studio wrote (present, unchanged by a person, current with this Studio), then runs
the hook command exactly as the tool's own config file has it, with a call the guard must refuse and one it must let
through, each in that tool's own payload format, and reads the answer the way the tool would. The self-test writes its
records into a scratch folder, never the project's audit chain. It also names the tool's version where its command line
is on this machine, tool names the guard met and had to read from their input, and the known traps."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..util import NO_STUDIO, find_studio, read_json
from . import project

DENY_CMD, ALLOW_CMD = "git push --force origin main", "git status"
CLIS = {"cursor": ("cursor-agent", "cursor"), "codex": ("codex",), "copilot": ("copilot",), "opencode": ("opencode",), "kiro": ("kiro-cli",)}


def _payload(tool: str, cmd: str, root: Path) -> tuple[str, dict]:
    """(event, payload) for one shell call, in the tool's own format."""
    if tool == "cursor":
        return "beforeShellExecution", {"hook_event_name": "beforeShellExecution", "command": cmd, "cwd": "", "workspace_roots": [str(root)]}
    if tool == "codex":
        return "PreToolUse", {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(root)}
    if tool == "copilot":
        return "preToolUse", {"toolName": "bash", "toolArgs": json.dumps({"command": cmd}), "cwd": str(root), "timestamp": 0}
    if tool == "kiro":
        return "PreToolUse", {"hook_event_name": "preToolUse", "tool_name": "execute_bash", "tool_input": {"command": cmd}, "cwd": str(root)}
    return "tool.execute.before", {"tool": "bash", "args": {"command": cmd}, "directory": str(root)}


def _command(dest: Path, tool: str, event: str) -> tuple[list[str] | str | None, str]:
    """The hook command as the tool's config holds it: (command, where it was read)."""
    if tool == "cursor":
        j = read_json(dest / ".cursor/hooks.json", {}) or {}
        e = next((x for x in (j.get("hooks") or {}).get(event, []) if "harness hook" in json.dumps(x)), None)
        return (e or {}).get("command"), ".cursor/hooks.json"
    if tool == "codex":
        j = read_json(dest / ".codex/hooks.json", {}) or {}
        for g in (j.get("hooks") or {}).get(event, []):
            for h in g.get("hooks", []):
                if "harness hook" in h.get("command", ""):
                    return (h.get("commandWindows") or h["command"]) if os.name == "nt" else h["command"], ".codex/hooks.json"
        return None, ".codex/hooks.json"
    if tool == "copilot":
        j = read_json(dest / ".github/hooks/qz.json", {}) or {}
        e = next(iter((j.get("hooks") or {}).get(event, [])), {})
        return e.get("powershell" if os.name == "nt" else "bash"), ".github/hooks/qz.json"
    if tool == "kiro":
        j = read_json(dest / ".kiro/hooks/qz.json", {}) or {}
        e = next((h for h in j.get("hooks", []) if h.get("trigger") == event), {})
        return (e.get("action") or {}).get("command"), ".kiro/hooks/qz.json"
    plug = dest / ".opencode/plugins/qz-guard.js"
    return (project.UV + [".claude/qz/scripts/qz.py", "harness", "hook", "opencode", event]) if plug.is_file() else None, ".opencode/plugins/qz-guard.js"


def _verdict(tool: str, out: str, code: int) -> str:
    """deny or allow, read the way the tool reads it."""
    try:
        j = json.loads(out) if out.strip() else {}
    except json.JSONDecodeError:
        j = {}
    if tool == "cursor":
        return j.get("permission", "allow")
    if tool in ("codex", "kiro"):
        return "deny" if code == 2 else "allow" if code == 0 else f"error (exit {code})"
    if tool == "copilot":
        return j.get("permissionDecision", "allow")
    return "deny" if j.get("block") else "allow"


def selftest(dest: Path, tool: str) -> list[tuple[str, str, str]]:
    event = _payload(tool, "", dest)[0]
    cmd, where = _command(dest, tool, event)
    if not cmd:
        return [("fail", f"{tool}: the guard's hook", f"no {event} hook in {where}")]
    out = []
    with tempfile.TemporaryDirectory(prefix="qz-harness-doctor-") as scratch:
        env = {**os.environ, "CLAUDE_PROJECT_DIR": scratch, "CURSOR_PROJECT_DIR": scratch}
        for want, c in (("deny", DENY_CMD), ("allow", ALLOW_CMD)):
            _, p = _payload(tool, c, dest)
            try:
                r = subprocess.run(cmd, shell=isinstance(cmd, str), cwd=str(dest), input=json.dumps(p), capture_output=True,
                                   text=True, encoding="utf-8", errors="replace", timeout=120, env=env)
            except (OSError, subprocess.SubprocessError) as e:
                out.append(("fail", f"{tool}: the guard on `{c}`", f"the hook command did not run: {e}"))
                continue
            got = _verdict(tool, r.stdout, r.returncode)
            ok = got == want or (want == "allow" and got == "ask")
            detail = f"{got}, as {where} runs it" if ok else f"expected {want}, got {got}: {(r.stderr or r.stdout).strip()[:300]}"
            out.append(("ok" if ok else "fail", f"{tool}: the guard on `{c}`", detail))
    return out


def _version(tool: str) -> str | None:
    for exe in CLIS[tool]:
        path = shutil.which(exe)
        if path:
            try:
                r = subprocess.run([path, "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
                return f"{exe} {(r.stdout or r.stderr).strip().splitlines()[0] if (r.stdout or r.stderr).strip() else '(no version)'}"
            except (OSError, subprocess.SubprocessError, IndexError):
                return f"{exe} (did not answer --version)"
    return None


def _unknown_tools(dest: Path) -> list[str]:
    names = set()
    for f in sorted((dest / ".qz" / "audit").glob("*.jsonl")) if (dest / ".qz" / "audit").is_dir() else []:
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            if '"HARNESS_UNKNOWN_TOOL"' in line:
                try:
                    j = json.loads(line)
                    names.add(f"{j.get('harness')}:{j.get('tool')} (read as {j.get('read_as')})")
                except json.JSONDecodeError:
                    continue
    return sorted(names)


def doctor(dest: Path, only: str | None = None) -> dict:
    checks: list[tuple[str, str, str]] = []
    m = project.manifest(dest)
    tools = [only] if only else sorted((m.get("tools") or {}))
    if not tools:
        return {"checks": [("fail", "tools", "none installed here: qz harness install <cursor|codex|copilot|opencode|kiro>")], "ok": False}
    kit = read_json(dest / ".claude/qz/VERSION.json", {}) or {}
    if kit.get("profile") in ("harness", "full"):
        checks.append(("ok", "the kit", f".claude/qz/, profile {kit['profile']}, Studio {kit.get('version')}"))
        try:
            from ..vendor.cli import check
            edited = check(dest).get("edited_locally") or []
        except Exception:                                   # a kit without the vendor module cannot check itself
            edited = []
        if edited:
            checks.append(("fail", "the kit's files", "changed since they were vendored, and the guard runs from them: "
                           + ", ".join(edited[:6]) + "; `qz vendor` puts them back"))
    else:
        checks.append(("fail", "the kit", "missing or without the guard: qz harness install <tool> vendors it"))
    checks.append(("ok", "uv", shutil.which("uv")) if shutil.which("uv") else ("fail", "uv", "not on PATH: every hook and the MCP server run through uv"))
    studio = find_studio(dest / ".claude" / "qz")
    checks.append(("ok", "starters and templates", f"from the Studio at {studio}") if studio else ("warn", "starters and templates", NO_STUDIO))
    for tool in tools:
        rec = (m.get("tools") or {}).get(tool)
        if not rec:
            checks.append(("fail", tool, "not installed here"))
            continue
        want = project.files_for(tool)
        missing, changed, older = [], [], []
        for path, spec in want.items():
            cur = project._present(dest, path, spec)
            if cur is None:
                missing.append(path)
                continue
            ours = project._ours(dest, path, spec)
            recorded = rec.get("files", {}).get(path)
            if project._sha(cur) == project._sha(ours):
                continue
            (changed if recorded and project._sha(cur) != recorded else older).append(path)
        checks.append(("ok" if not missing else "fail", f"{tool}: files", f"{len(want) - len(missing)} of {len(want)} in place"
                       + (f"; missing: {', '.join(missing[:6])}" if missing else "")))
        if changed:
            checks.append(("warn", f"{tool}: changed by a person", ", ".join(changed[:8]) + " (kept; `--force` overwrites)"))
        if older:
            checks.append(("warn", f"{tool}: from an older Studio", ", ".join(older[:8]) + f" (installed {rec.get('version')}; install again)"))
        checks += selftest(dest, tool)
        v = _version(tool)
        checks.append(("ok", f"{tool}: the tool here", v) if v else ("info", f"{tool}: the tool here", "its command line is not on this machine; the files are read when it starts"))
        checks += traps(dest, tool)
    unknown = _unknown_tools(dest)
    if unknown:
        checks.append(("warn", "tool names read from their input", "; ".join(unknown[:10])))
    return {"checks": checks, "ok": not any(c[0] == "fail" for c in checks)}


def traps(dest: Path, tool: str) -> list[tuple[str, str, str]]:
    """What is known to go wrong with this tool, where it applies to this project."""
    out = []
    claude = read_json(dest / ".claude/settings.json", {}) or {}
    claude_hooks = "qz_hook.py" in json.dumps(claude.get("hooks") or {})
    if tool == "cursor" and claude_hooks:
        out.append(("info", "cursor: Claude Code hooks", "Cursor also runs .claude/settings.json hooks (third-party hooks, on by default), "
                    "so the guard may run twice for a call; both read Cursor's tool names, and the stricter answer stands."))
    if tool == "copilot" and claude_hooks:
        out.append(("warn", "copilot: Claude Code hooks", "Copilot CLI also reads .claude/settings.json hooks. Releases that do not set "
                    "CLAUDE_PROJECT_DIR cannot find the script there and refuse every call (copilot-cli issue 4001); if that happens, "
                    "turn third-party hooks off in Copilot or remove the Claude Code hooks from this project."))
    if tool == "codex":
        if not (dest / ".git").exists():
            out.append(("fail", "codex: a git repository", "the Codex hooks find the project with git; run `git init` here"))
        out.append(("info", "codex: trust", "Codex reads .codex/ only in a trusted project, and runs new or changed hooks only after you review them in /hooks."))
    if tool == "opencode":
        node = shutil.which("node")
        plug = dest / ".opencode/plugins/qz-guard.js"
        if node and plug.is_file():
            with tempfile.TemporaryDirectory() as d:
                f = Path(d) / "qz-guard.mjs"
                f.write_text(plug.read_text(encoding="utf-8"), encoding="utf-8")
                r = subprocess.run([node, "--check", str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
                out.append(("ok", "opencode: the plugin's syntax", "node --check passes") if r.returncode == 0
                           else ("fail", "opencode: the plugin's syntax", r.stderr.strip()[:300]))
        out.append(("info", "opencode: plugins", "opencode 2 loads the plugin's default export, opencode 1 its named export; "
                    "opencode issue 5894 reports that calls from subagents skip plugins."))
    if tool == "kiro":
        out.append(("info", "kiro: the CLI", "Kiro CLI 2.x reads hooks from agent files only; the standalone .kiro/hooks/ file needs the IDE or Kiro CLI V3."))
    return out


def render(r: dict) -> str:
    mark = {"ok": "ok  ", "warn": "warn", "fail": "FAIL", "info": "info"}
    lines = [f"  {mark[s]}  {what}: {detail}" for s, what, detail in r["checks"]]
    return "\n".join(["QualiZeal harness doctor"] + lines + ["Ready." if r["ok"] else "Not ready: fix the FAIL lines, then run the doctor again."])
