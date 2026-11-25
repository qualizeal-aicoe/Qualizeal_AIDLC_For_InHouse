"""Every harness names its tools its own way. The guard knows Claude Code's names (Bash, Write, Edit, Read, WebFetch,
mcp__server__tool), so a call from Cursor, Codex, GitHub Copilot, opencode or Kiro is first put in those terms here.

The name decides first (Kiro's fs_write carries a `command` field, yet it writes a file); the shape of the input decides
only for a name nobody listed. A patch that touches three files becomes three writes, and the strictest answer wins.
Standard library only: this runs before every tool call."""
from __future__ import annotations

import re
import shlex

CLAUDE = {"Bash", "PowerShell", "Write", "Edit", "MultiEdit", "NotebookEdit", "Read", "NotebookRead", "Grep", "Glob", "LS",
          "WebFetch", "WebSearch", "Task", "Agent", "TodoWrite", "AskUserQuestion", "Skill", "SlashCommand", "ExitPlanMode",
          "BashOutput", "KillShell", "KillBash", "TaskList", "TaskGet", "TaskUpdate", "TaskCreate", "TaskStop", "Monitor",
          "SendUserMessage", "SendMessage", "ReadNotifications", "ToolSearch", "ListMcpResourcesTool", "ReadMcpResourceTool"}


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


SHELL = {_key(n) for n in ("shell", "bash", "sh", "zsh", "terminal", "run_terminal_cmd", "run_shell_command", "execute_bash",
                           "execute_command", "exec", "exec_command", "local_shell", "run_command", "run_in_terminal",
                           "runInTerminal", "shell_command", "command", "container.exec")}
POWERSHELL = {_key(n) for n in ("powershell", "pwsh", "run_powershell")}
WRITE = {_key(n) for n in ("write", "edit", "multiedit", "multi_edit", "edit_file", "write_file", "create_file", "create",
                           "str_replace", "strreplace", "str_replace_editor", "search_replace", "replace", "fs_write",
                           "fsWrite", "fs_append", "fsAppend", "strReplace", "replace_string_in_file", "insert_edit_into_file",
                           "editFiles", "edit_files", "createFile", "write_to_file", "update_file", "append", "insert",
                           "delete", "delete_file", "deleteFile", "edit_notebook", "notebook_edit", "apply_patch", "patch",
                           "applypatch")}
READ = {_key(n) for n in ("read", "read_file", "readFile", "readFiles", "read_files", "fs_read", "fsRead", "view", "cat",
                          "open_file", "get_file", "readMultipleFiles", "read_multiple_files")}
SEARCH = {_key(n) for n in ("grep", "glob", "ls", "list", "list_dir", "list_directory", "listDirectory", "file_search",
                            "fileSearch", "grep_search", "grepSearch", "codebase_search", "semantic_search", "find", "search")}
FETCH = {_key(n) for n in ("webfetch", "web_fetch", "fetch", "fetch_webpage", "fetchWebpage", "fetch_url", "url_fetch", "browse")}
QUIET = {_key(n) for n in ("todowrite", "todoread", "todo", "task", "agent", "subagent", "think", "plan", "question",
                           "ask", "skill", "web_search", "websearch", "memory", "introspect", "report_intent")}

PATH_KEYS = ("file_path", "filePath", "path", "target_file", "targetFile", "file", "filename", "notebook_path", "fsPath",
             "absolute_path", "absolutePath", "relative_workspace_path", "target", "uri")
TEXT_KEYS = ("content", "new_string", "newString", "new_str", "newStr", "file_text", "fileText", "contents", "text",
             "code_edit", "codeEdit", "replacement", "new_content", "newContent", "new_source", "data", "body", "insert_text")
COMMAND_KEYS = ("command", "cmd", "commands", "script", "shell_command")
SHELLS = {"bash", "sh", "zsh", "dash", "/bin/bash", "/bin/sh", "/usr/bin/bash", "/bin/zsh"}
PATCH_FILE = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+?)\s*$|^\*\*\* Move to: (.+?)\s*$", re.M)


def command_text(v) -> str:
    """A command as one line: Codex once sent ["bash", "-lc", "..."]; others send a string or a list of words."""
    if isinstance(v, (list, tuple)):
        words = [str(x) for x in v]
        if len(words) >= 3 and words[0].rsplit("/", 1)[-1] in {s.rsplit("/", 1)[-1] for s in SHELLS} and words[1] in ("-c", "-lc", "-ic"):
            return words[2]
        return " ".join(shlex.quote(w) for w in words)
    return str(v or "")


def _first(d: dict, keys) -> str:
    for k in keys:
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            return v
    return ""


def _path(d: dict) -> str:
    p = _first(d, PATH_KEYS)
    return re.sub(r"^file://", "", p)


def _text(d: dict) -> str:
    parts = [_first(d, TEXT_KEYS)]
    for e in d.get("edits") or []:
        if isinstance(e, dict):
            parts.append(_first(e, TEXT_KEYS))
    return "\n".join(x for x in parts if x)


def patch_files(patch: str) -> list[tuple[str, str]]:
    """Codex's apply_patch: one (path, added text) per file, in order."""
    out: list[tuple[str, list[str]]] = []
    for line in patch.splitlines():
        m = PATCH_FILE.match(line)
        if m:
            out.append((m.group(1) or m.group(2), []))
        elif out and line.startswith("+") and not line.startswith("+++"):
            out[-1][1].append(line[1:])
    return [(p, "\n".join(t)) for p, t in out]


def _mcp(name: str) -> str | None:
    """MCP tool names: Claude's mcp__s__t, Kiro's @s/t, Cursor's MCP:t, Copilot's s/t; else None."""
    if name.startswith("mcp__"):
        return name
    m = re.match(r"^@([^/]+)/(.+)$", name) or re.match(r"^mcp[:_]([^:_/]+)[:/_](.+)$", name, re.I)
    if m:
        return f"mcp__{m.group(1)}__{m.group(2)}"
    m = re.match(r"^MCP:(.+)$", name)
    if m:
        return f"mcp__unknown__{m.group(1)}"
    return None


def _aws(tin: dict) -> str:
    """Kiro's use_aws as the aws command it amounts to, so the shell rules (production, deletes) read it."""
    words = ["aws", str(tin.get("service_name") or ""), str(tin.get("operation_name") or "").replace("_", "-")]
    for k in ("region", "profile_name"):
        if tin.get(k):
            words += [f"--{k.replace('_name', '')}", str(tin[k])]
    params = tin.get("parameters")
    if isinstance(params, dict):
        for k, v in params.items():
            words += [f"--{re.sub(r'(?<!^)(?=[A-Z])', '-', str(k)).lower().replace('_', '-')}", str(v)]
    return " ".join(shlex.quote(w) for w in words if w)


def canonical(name: str, tin, server: str = "", foreign: bool = False) -> list[tuple[str, dict]]:
    """[(Claude tool name, Claude-shaped input), ...] for one call.

    Claude Code's own calls pass through untouched. `foreign` marks a call from another harness: there even a familiar
    name (Cursor's Read, Codex's Bash) may carry its input under other keys, so the input is put in Claude's terms too.
    `server` is the MCP server's name where the harness says it separately (Cursor's beforeMCPExecution)."""
    name = str(name or "")
    tin = tin if isinstance(tin, dict) else ({"command": tin} if isinstance(tin, str) else {})
    if server:
        return [(f"mcp__{server}__{name}", tin)]
    if name.startswith("mcp__") or (name in CLAUDE and not foreign):
        return [(name, tin)]
    mcp = _mcp(name)
    if mcp:
        return [(mcp, tin)]
    k = _key(name)
    if k in ("useaws", "aws"):
        return [("Bash", {"command": _aws(tin), "description": ""})]
    if k in POWERSHELL:
        return [("PowerShell", {"command": command_text(next((tin[x] for x in COMMAND_KEYS if x in tin), "")), "description": ""})]
    if k in SHELL:
        return [("Bash", {"command": command_text(next((tin[x] for x in COMMAND_KEYS if x in tin), "")), "description": ""})]
    if k in ("applypatch", "patch") or (k in WRITE and isinstance(tin.get("patch") or tin.get("input"), str)
                                        and "*** Begin Patch" in str(tin.get("patch") or tin.get("input"))):
        text = str(tin.get("patch") or tin.get("input") or tin.get("command") or "")
        files = patch_files(text)
        return [("Write", {"file_path": p, "content": t}) for p, t in files] or [("Write", {"file_path": _path(tin), "content": text})]
    if k in WRITE:
        return [("Write", {"file_path": _path(tin), "content": _text(tin)})]
    if k in READ:
        ops = tin.get("operations")
        if isinstance(ops, list) and ops:                 # Kiro's fs_read: several reads in one call
            return [("Read", {"file_path": _path(o)}) for o in ops if isinstance(o, dict)] or [("Read", {"file_path": ""})]
        paths = tin.get("paths") or tin.get("filePaths") or tin.get("file_paths")
        if isinstance(paths, list) and paths:
            return [("Read", {"file_path": str(x)}) for x in paths]
        return [("Read", {"file_path": _path(tin)})]
    if k in SEARCH:
        p = _path(tin) or _first(tin, ("pattern", "glob", "query", "include"))
        return [("Grep", {"path": p, "pattern": _first(tin, ("pattern", "glob", "query"))})]
    if k in FETCH:
        return [("WebFetch", {"url": _first(tin, ("url", "uri", "href")), "prompt": ""})]
    if k in ("task", "agent", "subagent"):
        return [("Task", tin)]
    if k in ("websearch",):
        return [("WebSearch", tin)]
    if k in QUIET or name in CLAUDE:
        return [(name, tin)]
    # A name nobody listed: its input decides.
    if any(isinstance(tin.get(x), (str, list)) and tin.get(x) for x in COMMAND_KEYS) and not _path(tin):
        return [("Bash", {"command": command_text(next(tin[x] for x in COMMAND_KEYS if tin.get(x))), "description": ""})]
    if _path(tin) and _text(tin):
        return [("Write", {"file_path": _path(tin), "content": _text(tin)})]
    if _path(tin):
        return [("Read", {"file_path": _path(tin)})]
    if isinstance(tin.get("url"), str) and re.match(r"https?://", tin["url"]):
        return [("WebFetch", {"url": tin["url"], "prompt": ""})]
    sep = re.match(r"^([A-Za-z0-9]+)[_.:/-]{1,2}(.+)$", name)
    if sep:                                                   # an MCP tool named server_tool, server-tool or server/tool
        return [(f"mcp__{sep.group(1)}__{sep.group(2)}", tin)]
    return [(name, tin)]


def known(name: str) -> bool:
    """True when the name is one the guard reads without guessing from the input's shape."""
    k = _key(str(name or ""))
    return (name in CLAUDE or str(name).startswith("mcp__") or _mcp(str(name)) is not None
            or k in SHELL | POWERSHELL | WRITE | READ | SEARCH | FETCH | QUIET | {"useaws", "aws"})
