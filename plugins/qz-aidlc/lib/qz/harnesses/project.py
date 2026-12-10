"""One source, each tool's own files. `qz harness install <tool>` writes the Studio's layer into a project for Cursor,
the Codex CLI, GitHub Copilot (CLI and VS Code), opencode or Kiro (IDE and CLI):

  rules     the Studio's standing rules in AGENTS.md (a block between markers), and a short note in the tool's own
            rule file on what that tool enforces
  commands  one per lane, from the conductor's lane table, each pointing at the lane's playbook
  agents    the Studio's agents, in the tool's agent format
  hooks     the guard, the audit chain and the ledger, through `qz.py harness hook <tool> <event>`
  mcp       the qz MCP server

Everything is generated from the plugin's own files (the conductor, the lanes, the agents, the policy, the MCP server)
and the kit vendored into `.claude/qz/`, so a teammate who clones the project gets the same guard. What was written is
kept with its hash in `.claude/qz/HARNESS.json`: a later install updates only what the Studio wrote and a person has not
changed since, and an uninstall removes only that."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from ..util import PLUGIN_ROOT, now, qz_dir, read_json, write_json

TOOLS = ("cursor", "codex", "copilot", "opencode", "kiro")
TITLES = {"cursor": "Cursor", "codex": "Codex CLI", "copilot": "GitHub Copilot (CLI and VS Code)", "opencode": "opencode",
          "kiro": "Kiro (IDE and CLI)"}
MANIFEST = ".claude/qz/HARNESS.json"
BEGIN, END = "<!-- qz-aidlc: begin (written by `qz harness install`; edit the Studio, not this block) -->", "<!-- qz-aidlc: end -->"
TOML_BEGIN, TOML_END = "# >>> qz-aidlc: written by `qz harness install codex` >>>", "# <<< qz-aidlc <<<"
UV = ["uv", "run", "--quiet", "--no-project", "--python", ">=3.11,<3.14", "python", "-I", "-B", "-X", "utf8"]
# From any folder inside the project: find its root with git, then run the vendored script. Used where the tool starts a
# process from wherever its session is, with no variable for the project's folder.
FIND = ("import runpy,subprocess,sys;r=subprocess.run(['git','rev-parse','--show-toplevel'],capture_output=True,text=True,encoding='utf-8')"
        ".stdout.strip() or '.';sys.argv=[r+'/.claude/qz/scripts/{script}']+sys.argv[1:];runpy.run_path(sys.argv[0],run_name='__main__')")


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def hook_command(tool: str, event: str, shell: str = "sh") -> str:
    """The command line each tool runs for a hook. Cursor, Copilot and Kiro run project hooks from the project's root;
    Codex runs them where its session is, so its command finds the root with git first: with the shell's `$(...)`, or
    for Windows (shell="windows", Codex's commandWindows) from Python, since cmd does not expand `$(...)`."""
    script = ".claude/qz/scripts/qz.py"
    if tool == "codex":
        script = '"$(git rev-parse --show-toplevel)/.claude/qz/scripts/qz.py"'
        if shell == "windows":
            script = '-c "' + FIND.format(script="qz.py") + '"'
    py = " ".join(f'"{a}"' if any(c in a for c in "<>,") else a for a in UV)
    return f"{py} {script} harness hook {tool} {event}"


def mcp_args(variable: str | None = None) -> list[str]:
    """The qz MCP server's arguments: the vendored server, found by the tool's workspace variable or by git."""
    if variable:
        return UV[1:] + [f"{variable}/.claude/qz/scripts/qz_mcp.py"]
    return UV[1:] + ["-c", FIND.format(script="qz_mcp.py")]


# ---------------------------------------------------------------------------------------------------- the one source
def lanes() -> list[dict]:
    """The conductor's lane table: name, when to use it, and the playbook it points at."""
    text = (PLUGIN_ROOT / "skills" / "qz" / "SKILL.md").read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r"^\| (\w[\w-]*) \| (.+?) \| `(?:\$\{CLAUDE_SKILL_DIR\}|\.claude/qz/skills/qz)/(.+?)` \|$", text, re.M):
        rel = (Path("skills/qz") / m.group(3)).as_posix()
        rel = re.sub(r"skills/qz/\.\./", "skills/", rel)
        out.append({"lane": m.group(1), "when": m.group(2).strip(), "playbook": f".claude/qz/{rel}"})
    return out


def _front(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
    if not m:
        return {}, text
    fm = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        if k.strip() and not line.startswith(" "):
            fm[k.strip()] = v.strip().strip('"')
    return fm, text[m.end():]


def rewrite(text: str, skill_dir: str = "") -> str:
    """The plugin's words for its own places and tools, as they read inside a project in another tool."""
    t = text.replace("${CLAUDE_SKILL_DIR}", skill_dir or ".claude/qz/skills/qz").replace("${CLAUDE_PLUGIN_ROOT}", ".claude/qz")
    t = t.replace("${CLAUDE_PROJECT_DIR}/.claude/qz", ".claude/qz")
    t = re.sub(r"mcp__plugin_qz-aidlc_qz__(\w+)", r"qz/\1", t).replace("mcp__plugin_qz-aidlc_qz__", "qz/")
    t = re.sub(r"`qz-aidlc:(qz[\w-]*)` skill", r"`.claude/qz/skills/\1/SKILL.md`", t)
    t = re.sub(r"qz-aidlc:(qz[\w-]*)", r".claude/qz/skills/\1/SKILL.md", t)
    t = t.replace("/qz-aidlc:", "/")
    return t


def agents() -> list[dict]:
    out = []
    for f in sorted((PLUGIN_ROOT / "agents").glob("*.md")):
        fm, body = _front(f.read_text(encoding="utf-8"))
        tools = [x.strip() for x in fm.get("tools", "").split(",") if x.strip()]
        out.append({"name": fm.get("name", f.stem), "description": fm.get("description", ""), "body": rewrite(body).strip() + "\n",
                    "readonly": bool(tools) and not any(t in tools for t in ("Write", "Edit", "MultiEdit", "Bash", "NotebookEdit", "PowerShell"))})
    return out


def rules_block() -> str:
    """The standing rules, for AGENTS.md: the same rules the Claude Code session starts with."""
    from ..hooks import RULES_BRIEF
    brief = RULES_BRIEF.replace(" Start work with /qz-aidlc:qz.", "").replace(" Start work with /qz.", "")
    rows = "\n".join(f"| {x['lane']} | {x['when']} | `{x['playbook']}` |" for x in lanes())
    return f"""{BEGIN}
## QualiZeal AI-DLC Studio

{brief}

To start QualiZeal work, read `.claude/qz/skills/qz/SKILL.md`, pick the lane from what the person asked, then read
only that lane's playbook and follow it. Each lane is also a command: `qz-<lane>` (for example `qz-deliver`).

| Lane | When | Playbook |
|---|---|---|
{rows}

In these playbooks, `qz/<tool>` is the tool `<tool>` on the `qz` MCP server, and `qz <command>` is
`uv run --no-project python .claude/qz/scripts/qz.py <command>` run from the project's root. A hook checks every tool
call against the QualiZeal policy before it runs; when it refuses one, tell the person what it said and do not try
another way round it. The files under `.claude/qz/` and this tool's hook and MCP files are the guard itself: they
change only when a person runs `qz harness install` or `qz vendor`.
{END}
"""


def tool_note(tool: str) -> str:
    """What this tool enforces and what it only advises, from the enforcement table."""
    from . import table
    return table.note(tool)


# ---------------------------------------------------------------------------------------------------- per tool
def _cmd_text(lane: dict, args: str) -> str:
    return (f"Follow the QualiZeal **{lane['lane']}** lane: {lane['when']}.\n\n"
            f"Read `{lane['playbook']}` and follow it step by step; read the other files it names only when it says to. "
            f"The person's request: {args}\n")


def _agent_md(a: dict, extra: dict) -> str:
    head = "\n".join(f"{k}: {json.dumps(v) if isinstance(v, str) else str(v).lower()}" for k, v in {"name": a["name"], "description": a["description"], **extra}.items())
    return f"---\n{head}\n---\n{a['body']}"


def _toml_str(s: str) -> str:
    if "'''" not in s:
        return "'''\n" + s + "'''"
    return json.dumps(s)


def files_for(tool: str) -> dict[str, dict]:
    """{path: {"text": ..., "merge": None | "json" | "toml" | "block"}} for one tool. A merge entry is folded into the
    file a person may already have; anything else belongs to the Studio alone."""
    out: dict[str, dict] = {"AGENTS.md": {"text": rules_block(), "merge": "block"}}
    ls, ag = lanes(), agents()
    if tool == "cursor":
        hooks = {}
        for ev, closed in (("sessionStart", False), ("beforeSubmitPrompt", False), ("beforeShellExecution", True),
                           ("beforeMCPExecution", True), ("beforeReadFile", False), ("preToolUse", True), ("postToolUse", False),
                           ("stop", False)):
            hooks[ev] = [{"command": hook_command("cursor", ev), "timeout": 120 if ev == "sessionStart" else 30, **({"failClosed": True} if closed else {})}]
        out[".cursor/hooks.json"] = {"json": {"version": 1, "hooks": hooks}, "merge": "json"}
        out[".cursor/mcp.json"] = {"json": {"mcpServers": {"qz": {"command": "uv", "args": mcp_args("${workspaceFolder}"),
                                                                    "env": {"CLAUDE_PROJECT_DIR": "${workspaceFolder}"}}}}, "merge": "json"}
        out[".cursor/rules/qz.mdc"] = {"text": "---\ndescription: QualiZeal AI-DLC Studio in this project\nalwaysApply: true\n---\n" + tool_note("cursor")}
        out[".cursor/commands/qz.md"] = {"text": "Start or resume QualiZeal work: read `.claude/qz/skills/qz/SKILL.md`, pick the lane from the request below, and follow that lane's playbook.\n\nThe request:\n"}
        for x in ls:
            out[f".cursor/commands/qz-{x['lane']}.md"] = {"text": _cmd_text(x, "what follows this command.")}
        for a in ag:
            out[f".cursor/agents/{a['name']}.md"] = {"text": _agent_md(a, {"model": "inherit", **({"readonly": True} if a["readonly"] else {})})}
    elif tool == "codex":
        hooks = {}
        for ev, t in (("SessionStart", 120), ("UserPromptSubmit", 15), ("PreToolUse", 30), ("PostToolUse", 20), ("Stop", 120)):
            hooks[ev] = [{"hooks": [{"type": "command", "command": hook_command("codex", ev), "commandWindows": hook_command("codex", ev, "windows"),
                                     "timeout": t, "statusMessage": "QualiZeal guard"}]}]
        out[".codex/hooks.json"] = {"json": {"hooks": hooks}, "merge": "json"}
        args = ", ".join(json.dumps(a) for a in mcp_args())
        out[".codex/config.toml"] = {"text": f"{TOML_BEGIN}\n[mcp_servers.qz]\ncommand = \"uv\"\nargs = [{args}]\n{TOML_END}\n", "merge": "toml"}
        for x in ls:
            out[f".agents/skills/qz-{x['lane']}/SKILL.md"] = {"text": f"---\nname: qz-{x['lane']}\ndescription: {json.dumps('QualiZeal ' + x['lane'] + ' lane: ' + x['when'])}\n---\n" + _cmd_text(x, "as the person gave it.")}
        for a in ag:
            body = f"name = {json.dumps(a['name'])}\ndescription = {json.dumps(a['description'])}\n"
            if a["readonly"]:
                body += 'sandbox_mode = "read-only"\n'
            out[f".codex/agents/{a['name']}.toml"] = {"text": body + f"developer_instructions = {_toml_str(a['body'])}\n"}
    elif tool == "copilot":
        hooks = {}
        for ev, t in (("sessionStart", 120), ("userPromptSubmitted", 15), ("preToolUse", 30), ("postToolUse", 20), ("sessionEnd", 60)):
            c = hook_command("copilot", ev)
            hooks[ev] = [{"type": "command", "bash": c, "powershell": c, "cwd": ".", "timeoutSec": t}]
        out[".github/hooks/qz.json"] = {"json": {"version": 1, "hooks": hooks}}
        out[".github/mcp.json"] = {"json": {"mcpServers": {"qz": {"type": "local", "command": "uv", "args": mcp_args(), "tools": ["*"]}}}, "merge": "json"}
        out[".vscode/mcp.json"] = {"json": {"servers": {"qz": {"type": "stdio", "command": "uv", "args": mcp_args("${workspaceFolder}"),
                                                                "env": {"CLAUDE_PROJECT_DIR": "${workspaceFolder}"}}}}, "merge": "json"}
        out[".github/instructions/qz.instructions.md"] = {"text": "---\napplyTo: \"**\"\n---\n" + tool_note("copilot")}
        for x in ls:
            out[f".github/prompts/qz-{x['lane']}.prompt.md"] = {"text": f"---\ndescription: {json.dumps('QualiZeal ' + x['lane'] + ' lane')}\nagent: agent\n---\n" + _cmd_text(x, "${input:request:What do you need?}")}
        for a in ag:
            out[f".github/agents/{a['name']}.agent.md"] = {"text": _agent_md(a, {})}
    elif tool == "opencode":
        out["opencode.json"] = {"json": {"$schema": "https://opencode.ai/config.json",
                                         "mcp": {"qz": {"type": "local", "command": ["uv", *mcp_args()], "enabled": True}}}, "merge": "json"}
        out[".opencode/plugins/qz-guard.js"] = {"text": opencode_plugin()}
        for x in ls:
            out[f".opencode/commands/qz-{x['lane']}.md"] = {"text": f"---\ndescription: {json.dumps('QualiZeal ' + x['lane'] + ' lane')}\n---\n" + _cmd_text(x, "$ARGUMENTS")}
        for a in ag:
            out[f".opencode/agents/{a['name']}.md"] = {"text": f"---\ndescription: {json.dumps(a['description'])}\nmode: subagent\n---\n{a['body']}"}
    elif tool == "kiro":
        hooks = [{"name": "qz-guard", "description": "QualiZeal guard: every tool call against the QualiZeal policy", "trigger": "PreToolUse",
                  "matcher": "*", "action": {"type": "command", "command": hook_command("kiro", "PreToolUse")}, "timeout": 30},
                 {"name": "qz-record", "description": "QualiZeal ledger and audit chain after each tool call", "trigger": "PostToolUse",
                  "matcher": "*", "action": {"type": "command", "command": hook_command("kiro", "PostToolUse")}, "timeout": 20},
                 {"name": "qz-stop", "description": "QualiZeal: tokens and time per stage when the agent stops", "trigger": "Stop",
                  "action": {"type": "command", "command": hook_command("kiro", "Stop")}, "timeout": 120}]
        out[".kiro/hooks/qz.json"] = {"json": {"version": "v1", "hooks": hooks}}
        out[".kiro/settings/mcp.json"] = {"json": {"mcpServers": {"qz": {"command": "uv", "args": mcp_args(), "disabled": False}}}, "merge": "json"}
        out[".kiro/steering/qz.md"] = {"text": "---\ninclusion: always\n---\n" + tool_note("kiro")}
        for x in ls:
            out[f".kiro/steering/qz-{x['lane']}.md"] = {"text": "---\ninclusion: manual\n---\n" + _cmd_text(x, "as the person gives it in the chat.")}
        for a in ag:
            out[f".kiro/agents/{a['name']}.json"] = {"json": {"name": a["name"], "description": a["description"], "prompt": a["body"],
                                                              "tools": ["*"] if not a["readonly"] else ["read", "@qz"],
                                                              "resources": ["file://AGENTS.md"]}}
    return out


def opencode_plugin() -> str:
    """The guard for opencode, which runs plugins rather than hook commands: every tool call goes through the same
    adapter, and a refusal throws. Written for opencode 2's plugin API, with opencode 1's beside it."""
    uv = json.dumps(UV + [".claude/qz/scripts/qz.py", "harness", "hook", "opencode", "tool.execute.before"])
    after = json.dumps(UV + [".claude/qz/scripts/qz.py", "harness", "hook", "opencode", "tool.execute.after"])
    return f"""// QualiZeal guard for opencode. Written by `qz harness install opencode`; edit the Studio, not this file.
// Every tool call is checked by the same guard the Studio's Claude Code hooks run; a refusal stops the call.
// If the guard cannot run, a call that writes, runs a command or uses an MCP tool is stopped too (fail closed).
import {{ spawnSync }} from "node:child_process"
import {{ existsSync }} from "node:fs"
import {{ join, dirname }} from "node:path"

const QUIET = new Set(["read", "grep", "glob", "list", "todoread", "todowrite", "skill", "question", "webfetch"])

function root(dir) {{
  let d = dir || process.cwd()
  for (;;) {{
    if (existsSync(join(d, ".claude", "qz", "VERSION.json"))) return d
    const up = dirname(d)
    if (up === d) return dir || process.cwd()
    d = up
  }}
}}

function guard(dir, tool, args, session) {{
  const cwd = root(dir)
  const cmd = {uv}
  const r = spawnSync(cmd[0], cmd.slice(1), {{ cwd, input: JSON.stringify({{ tool, args, sessionID: session, directory: cwd }}),
    encoding: "utf8", timeout: 30000, env: {{ ...process.env, CLAUDE_PROJECT_DIR: cwd }} }})
  if (r.status === 0) {{
    try {{ return JSON.parse(r.stdout || "{{}}") }} catch {{ /* fall through */ }}
  }}
  if (QUIET.has(String(tool).toLowerCase())) return {{ block: false }}
  return {{ block: true, reason: "The QualiZeal guard could not run (" + (r.error ? r.error.message : "exit " + r.status) + "); run `qz harness doctor`." }}
}}

function record(dir, tool, args, session, output) {{
  const cwd = root(dir)
  const cmd = {after}
  spawnSync(cmd[0], cmd.slice(1), {{ cwd, input: JSON.stringify({{ tool, args, sessionID: session, directory: cwd, output: String(output || "").slice(0, 20000) }}),
    encoding: "utf8", timeout: 20000, env: {{ ...process.env, CLAUDE_PROJECT_DIR: cwd }} }})
}}

// opencode 2: Plugin.define({{ id, setup }}), hooks registered on the tool domain.
export default {{
  id: "qz-guard",
  async setup(ctx) {{
    await ctx.tool.hook("execute.before", async (event) => {{
      const v = guard(ctx.directory || ctx.worktree, event.tool, event.input, event.sessionID)
      if (v.block) throw new Error(v.reason)
    }})
  }},
}}

// opencode 1: a named async function returning hooks by key; it also records each call after it runs.
export const QzGuard = async ({{ directory, worktree }}) => ({{
  "tool.execute.before": async (input, output) => {{
    const v = guard(worktree || directory, input.tool, output.args, input.sessionID)
    if (v.block) throw new Error(v.reason)
  }},
  "tool.execute.after": async (input, output) => {{
    record(worktree || directory, input.tool, input.args, input.sessionID, output && output.output)
  }},
}})
"""


# ---------------------------------------------------------------------------------------------------- writing
def _merge_json(old: dict, ours: dict) -> dict:
    """Ours folded into a file a person may already have: our server under their servers, our hooks after theirs."""
    out = json.loads(json.dumps(old))
    for k, v in ours.items():
        if k == "hooks" and isinstance(v, dict):
            hooks = out.setdefault("hooks", {})
            for ev, entries in v.items():
                kept = [e for e in hooks.get(ev, []) if "harness hook" not in json.dumps(e)]
                hooks[ev] = kept + entries
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = {**out[k], **v}
        else:
            out.setdefault(k, v)
    return out


def _unmerge_json(old: dict, ours: dict) -> dict:
    out = json.loads(json.dumps(old))
    for k, v in ours.items():
        if k == "hooks" and isinstance(v, dict):
            for ev in list((out.get("hooks") or {}).keys()):
                out["hooks"][ev] = [e for e in out["hooks"][ev] if "harness hook" not in json.dumps(e)]
                if not out["hooks"][ev]:
                    del out["hooks"][ev]
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            for kk in v:
                out[k].pop(kk, None)
            if not out[k]:
                del out[k]
        elif k == "$schema" or k == "version":
            continue
    if set(out) <= {"$schema", "version", "hooks"} and not out.get("hooks"):
        return {}
    return out


def _block(old: str, ours: str, begin: str, end: str) -> str:
    rx = re.compile(re.escape(begin) + r".*?" + re.escape(end) + r"\n?", re.S)
    if rx.search(old):
        return rx.sub(lambda _: ours, old, count=1)
    return (old.rstrip() + "\n\n" if old.strip() else "") + ours


def render(dest: Path, path: str, spec: dict) -> bytes:
    """The bytes the file should hold, given what is there now."""
    p = dest / path
    if spec.get("merge") == "json":
        old = read_json(p, {}) if p.exists() else {}
        if not isinstance(old, dict):
            raise ValueError(f"{path} is not a JSON object; add the Studio's entries by hand or move the file")
        return (json.dumps(_merge_json(old, spec["json"]), indent=2) + "\n").encode()
    if "json" in spec:
        return (json.dumps(spec["json"], indent=2) + "\n").encode()
    if spec.get("merge") == "block":
        return _block(p.read_text(encoding="utf-8") if p.exists() else "", spec["text"], BEGIN, END).encode()
    if spec.get("merge") == "toml":
        old = p.read_text(encoding="utf-8") if p.exists() else ""
        if re.search(r"^\[mcp_servers\.qz\]", re.sub(re.escape(TOML_BEGIN) + r".*?" + re.escape(TOML_END), "", old, flags=re.S), re.M):
            raise ValueError(f"{path} already defines [mcp_servers.qz]; remove it, then install again")
        return _block(old, spec["text"], TOML_BEGIN, TOML_END).encode()
    return spec["text"].encode()


def _owned(j: dict) -> dict:
    """Our part of a shared JSON file: the objects we add to (servers, hooks), not top-level values such as $schema."""
    return {k: v for k, v in j.items() if isinstance(v, dict)}


def _ours(dest: Path, path: str, spec: dict) -> bytes:
    """What the Studio contributes to a file, as hashed in the manifest: the whole file, or only our part of a shared one."""
    if spec.get("merge") == "json":
        return json.dumps(_owned(spec["json"]), sort_keys=True).encode()
    return (spec.get("text") or json.dumps(spec.get("json"), sort_keys=True)).encode()


def _present(dest: Path, path: str, spec: dict) -> bytes | None:
    """Our part of the file as it stands now, or None when it is gone."""
    p = dest / path
    if not p.exists():
        return None
    if spec.get("merge") == "json":
        cur = read_json(p, {}) or {}
        mine = {}
        for k, v in _owned(spec["json"]).items():
            if k == "hooks":
                mine["hooks"] = {ev: [e for e in (cur.get("hooks") or {}).get(ev, []) if "harness hook" in json.dumps(e)] for ev in v}
            else:
                mine[k] = {kk: (cur.get(k) or {}).get(kk) for kk in v}
        return json.dumps(mine, sort_keys=True).encode()
    text = p.read_text(encoding="utf-8")
    for b, e in ((BEGIN, END), (TOML_BEGIN, TOML_END)):
        if spec.get("merge") in ("block", "toml"):
            m = re.search(re.escape(b) + r".*?" + re.escape(e) + r"\n?", text, re.S)
            if m and b in spec["text"]:
                return m.group(0).encode()
    if spec.get("merge") in ("block", "toml"):
        return None
    if "json" in spec:
        try:
            return json.dumps(json.loads(text), sort_keys=True).encode()
        except json.JSONDecodeError:
            return text.encode()
    return text.encode()


def manifest(dest: Path) -> dict:
    return read_json(dest / MANIFEST, {}) or {"tools": {}}


def _save(dest: Path, m: dict) -> None:
    p = dest / MANIFEST
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(m, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def install(dest: Path, tool: str, force: bool = False, dry_run: bool = False) -> dict:
    """Write one tool's files. A file the Studio wrote that a person has since changed is kept as it is (and named),
    unless `force`."""
    if tool not in TOOLS:
        raise ValueError(f"unknown tool {tool!r}; one of {', '.join(TOOLS)}")
    from ..vendor.cli import apply as vendor
    m = manifest(dest)
    prior = (m.get("tools") or {}).get(tool, {}).get("files", {})
    want = files_for(tool)
    wrote, kept, same = [], [], []
    shared = {p: h for t, v in (m.get("tools") or {}).items() if t != tool for p, h in v.get("files", {}).items()}
    for path, spec in want.items():
        cur = _present(dest, path, spec)
        mine = _ours(dest, path, spec)
        recorded = prior.get(path) or shared.get(path)
        if cur is not None and recorded and _sha(cur) != recorded and _sha(cur) != _sha(mine) and not force:
            kept.append(path)                       # changed by a person since the Studio wrote it
            continue
        if (dest / path).exists() and not spec.get("merge") and not recorded and (cur is None or _sha(cur) != _sha(mine)) and not force:
            kept.append(path)                       # a file of the same name that is not the Studio's
            continue
        data = render(dest, path, spec)
        if (dest / path).exists() and (dest / path).read_bytes() == data:
            same.append(path)
        else:
            wrote.append(path)
            if not dry_run:
                (dest / path).parent.mkdir(parents=True, exist_ok=True)
                (dest / path).write_bytes(data)
    kit = None
    if not dry_run:
        profile = (read_json(dest / ".claude" / "qz" / "VERSION.json", {}) or {}).get("profile")
        kit = vendor(dest, "full" if profile == "full" else "harness")
        stale = [p for p in prior if p not in want and (dest / p).exists() and _sha((dest / p).read_bytes()) == prior[p]]
        for p in stale:
            (dest / p).unlink()
        version = (read_json(PLUGIN_ROOT / ".claude-plugin" / "plugin.json", {}) or {}).get("version", "0")
        if (PLUGIN_ROOT / "templates" / "build").is_dir():   # the kit leaves the starters out: where a whole Studio is, on
            write_json(qz_dir(dest) / "scratch" / "studio.json", {"root": str(PLUGIN_ROOT), "version": version})  # this machine only
        m.setdefault("tools", {})[tool] = {"version": version, "installed": now(),
                                           "files": {p: _sha(_ours(dest, p, s)) for p, s in want.items() if p not in kept}}
        _save(dest, m)
    return {"tool": tool, "wrote": wrote, "unchanged": same, "kept": kept, "kit": kit, "dry_run": dry_run}


def uninstall(dest: Path, tool: str, force: bool = False) -> dict:
    """Remove what the Studio wrote for one tool and a person has not changed; our part of shared files only."""
    m = manifest(dest)
    rec = (m.get("tools") or {}).get(tool)
    if not rec:
        return {"tool": tool, "removed": [], "kept": [], "absent": True}
    want = files_for(tool)
    others = {p for t, v in m["tools"].items() if t != tool for p in v.get("files", {})}
    removed, kept = [], []
    for path, h in rec.get("files", {}).items():
        spec = want.get(path)
        p = dest / path
        if not p.exists():
            continue
        cur = _present(dest, path, spec) if spec else p.read_bytes()
        if cur is not None and _sha(cur) != h and not force:
            kept.append(path)
            continue
        if path in others:                          # another tool still uses it (AGENTS.md): leave it
            continue
        if spec and spec.get("merge") == "json":
            rest = _unmerge_json(read_json(p, {}) or {}, spec["json"])
            if rest:
                p.write_text(json.dumps(rest, indent=2) + "\n", encoding="utf-8")
            else:
                p.unlink()
        elif spec and spec.get("merge") in ("block", "toml"):
            b, e = (BEGIN, END) if spec["merge"] == "block" else (TOML_BEGIN, TOML_END)
            rest = re.sub(re.escape(b) + r".*?" + re.escape(e) + r"\n?", "", p.read_text(encoding="utf-8"), flags=re.S).strip()
            if rest:
                p.write_text(rest + "\n", encoding="utf-8")
            else:
                p.unlink()
        else:
            p.unlink()
        removed.append(path)
        for d in list(p.parents):
            if d == dest or not d.is_dir() or any(d.iterdir()):
                break
            d.rmdir()
    del m["tools"][tool]
    _save(dest, m)
    return {"tool": tool, "removed": removed, "kept": kept, "absent": False}
