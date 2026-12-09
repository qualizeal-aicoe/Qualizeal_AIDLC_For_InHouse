"""1.12.0: the Studio's layer in Cursor, the Codex CLI, GitHub Copilot (CLI and VS Code), opencode and Kiro.

Each tool's hook payloads, as its published hook contract describes them, go through the same guard the Claude Code
plugin runs and come back in that tool's own format; one source is projected into each tool's rules, commands, agents,
hooks and MCP files; a second install changes nothing, a person's edits are kept, an uninstall leaves their files; the
doctor runs each tool's configured hook command for real; and the enforcement table in docs/HARNESSES.md is the one the
code prints. The tools themselves do not run here: none is installed, and each needs a sign-in."""
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT / "lib"))
from qz import hooks  # noqa: E402
from qz.harnesses import adapt, canon, project, table  # noqa: E402

PUSH_MAIN = "git push --force origin main"


@pytest.fixture()
def proj(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.delenv("COPILOT_AGENT_PROMPT", raising=False)
    return tmp_path


def run(tool, event, payload):
    out, code, err = adapt.run(tool, event, json.dumps(payload))
    return (json.loads(out) if out.strip() else {}), code, err


# ---------------------------------------------------------------------------------------------- names and inputs
@pytest.mark.parametrize("name,tin,want", [
    ("Shell", {"command": PUSH_MAIN, "cwd": ""}, [("Bash", PUSH_MAIN)]),                       # Cursor
    ("bash", {"command": ["bash", "-lc", "rm -rf /"]}, [("Bash", "rm -rf /")]),                    # Codex, older releases
    ("execute_bash", {"command": "ls"}, [("Bash", "ls")]),                                         # Kiro CLI
    ("fs_write", {"command": "create", "path": ".env", "file_text": "A=1"}, [("Write", ".env")]),  # Kiro: a write, not a shell
    ("edit", {"filePath": "a.ts", "oldString": "a", "newString": "b"}, [("Write", "a.ts")]),      # opencode
    ("view", {"path": "notes.md"}, [("Read", "notes.md")]),                                        # Copilot CLI
    ("Read", {"target_file": ".env"}, [("Read", ".env")]),                                         # a Claude name, other keys
])
def test_each_tools_calls_are_read_in_claude_codes_terms(name, tin, want):
    got = canon.canonical(name, tin, foreign=True)
    assert [(n, i.get("command") or i.get("file_path")) for n, i in got] == want


def test_a_patch_is_one_write_per_file_and_the_aws_tool_reads_as_its_command():
    patch = "*** Begin Patch\n*** Update File: src/a.py\n@@\n-x\n+y = 1\n*** Add File: .env\n+KEY=1\n*** End Patch"
    assert canon.canonical("apply_patch", {"patch": patch}, foreign=True) == [
        ("Write", {"file_path": "src/a.py", "content": "y = 1"}), ("Write", {"file_path": ".env", "content": "KEY=1"})]
    aws = canon.canonical("use_aws", {"service_name": "s3", "operation_name": "delete_bucket", "parameters": {"Bucket": "x"}}, foreign=True)
    assert aws[0][0] == "Bash" and aws[0][1]["command"] == "aws s3 delete-bucket --bucket x"
    assert canon.canonical("@github/create_issue", {})[0][0] == "mcp__github__create_issue"            # Kiro
    assert canon.canonical("github_create_pull_request", {}, foreign=True)[0][0] == "mcp__github__create_pull_request"  # opencode
    assert canon.canonical("Bash", {"command": "ls"}) == [("Bash", {"command": "ls"})]                # Claude Code's own: untouched


def test_the_claude_code_hook_no_longer_lets_cursors_shell_through(proj):
    """Cursor runs Claude Code hooks with its own tool names (Shell); a guard that only knew Bash would allow the call."""
    out = hooks.pre_tool({"tool_name": "Shell", "tool_input": {"command": PUSH_MAIN, "cwd": ""}, "cwd": str(proj)})
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    out = hooks.pre_tool({"tool_name": "apply_patch", "tool_input": {"patch": "*** Begin Patch\n*** Add File: .env\n+K=1\n*** End Patch"}, "cwd": str(proj)})
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"


# ---------------------------------------------------------------------------------------------- each tool's answers
def test_cursor_answers_in_its_own_format(proj):
    j, code, _ = run("cursor", "beforeShellExecution", {"command": PUSH_MAIN, "cwd": "", "workspace_roots": [str(proj)]})
    assert code == 0 and j["permission"] == "deny" and "QZ-SH-GIT-PUSH" in j["user_message"] and j["agent_message"]
    j, _, _ = run("cursor", "beforeShellExecution", {"command": "git push origin feature/x", "cwd": ""})
    assert j["permission"] == "ask"                                       # beforeShellExecution can ask a person
    j, _, _ = run("cursor", "beforeShellExecution", {"command": "git status", "cwd": ""})
    assert j == {"permission": "allow"}
    j, _, _ = run("cursor", "beforeReadFile", {"file_path": str(proj / ".env"), "content": "x"})
    assert j["permission"] == "deny" and "agent_message" not in j
    j, _, _ = run("cursor", "preToolUse", {"tool_name": "Write", "tool_input": {"file_path": str(proj / ".npmrc"), "content": "x"}})
    assert j["permission"] == "deny"
    j, _, _ = run("cursor", "preToolUse", {"tool_name": "Shell", "tool_input": {"command": PUSH_MAIN}})
    assert j == {"permission": "allow"}                                   # beforeShellExecution decides shell calls
    j, _, _ = run("cursor", "preToolUse", {"tool_name": "Write", "tool_input": {"file_path": str(proj / "people.csv"), "content": "card 4111 1111 1111 1111"}})
    assert j["permission"] == "deny" and "QZ-HARNESS-NO-ASK" in j["user_message"]   # preToolUse cannot ask: refused, with what to do


def test_a_message_with_a_key_is_stopped_where_the_tool_can_stop_it(proj):
    key = "sk-ant-api03-" + "A" * 40
    j, _, _ = run("cursor", "beforeSubmitPrompt", {"prompt": f"use this key {key}"})
    assert j["continue"] is False and "secret" in j["user_message"]
    assert "/plugin" not in j["user_message"] and "credproxy store" in j["user_message"]   # Cursor has no /plugin menu
    j, code, err = run("codex", "UserPromptSubmit", {"prompt": f"use this key {key}", "cwd": str(proj)})
    assert code == 2 and j["decision"] == "block" and err
    j, _, _ = run("cursor", "beforeSubmitPrompt", {"prompt": "where is order 1001?"})
    assert j == {"continue": True}


def test_codex_refuses_with_exit_2_and_cannot_be_asked(proj):
    j, code, err = run("codex", "PreToolUse", {"tool_name": "Bash", "tool_input": {"command": "rm -rf /"}, "cwd": str(proj)})
    assert code == 2 and j["hookSpecificOutput"]["permissionDecision"] == "deny" and "QZ-SH-RM-RF" in err
    j, code, err = run("codex", "PreToolUse", {"tool_name": "Bash", "tool_input": {"command": "git push origin feature/x"}, "cwd": str(proj)})
    assert code == 2 and "QZ-HARNESS-NO-ASK" in err and "run it yourself in a terminal: git push origin feature/x" in err
    assert run("codex", "PreToolUse", {"tool_name": "Bash", "tool_input": {"command": "ls"}, "cwd": str(proj)}) == ({}, 0, "")


def test_copilot_asks_a_person_except_in_the_cloud_agent(proj, monkeypatch):
    args = json.dumps({"command": "git push origin feature/y"})
    j, code, _ = run("copilot", "preToolUse", {"toolName": "bash", "toolArgs": args, "cwd": str(proj)})
    assert code == 0 and j["permissionDecision"] == "ask"
    j, _, _ = run("copilot", "PreToolUse", {"tool_name": "bash", "tool_input": {"command": PUSH_MAIN}, "cwd": str(proj)})
    assert j["hookSpecificOutput"]["permissionDecision"] == "deny" == j["permissionDecision"]    # the VS Code-compatible form
    monkeypatch.setenv("COPILOT_AGENT_PROMPT", "a task")                                         # nobody to ask
    j, _, _ = run("copilot", "preToolUse", {"toolName": "bash", "toolArgs": args, "cwd": str(proj)})
    assert j["permissionDecision"] == "deny" and "QZ-HARNESS-NO-ASK" in j["permissionDecisionReason"]


def test_opencode_and_kiro(proj):
    j, _, _ = run("opencode", "tool.execute.before", {"tool": "bash", "args": {"command": "curl http://169.254.169.254/latest/"}, "directory": str(proj)})
    assert j["block"] is True and "QZ-SH-IMDS" in j["reason"]
    j, _, _ = run("opencode", "tool.execute.before", {"tool": "read", "args": {"filePath": "README.md"}, "directory": str(proj)})
    assert j == {"block": False, "reason": ""}
    _, code, err = run("kiro", "PreToolUse", {"hook_event_name": "preToolUse", "tool_name": "fs_write",
                                              "tool_input": {"command": "create", "path": ".npmrc", "file_text": "x"}, "cwd": str(proj)})
    assert code == 2 and "QZ-WR-PATH" in err
    assert run("kiro", "PreToolUse", {"tool_name": "execute_bash", "tool_input": {"command": "echo hi"}, "cwd": str(proj)}) == ({}, 0, "")


def test_every_decision_is_in_the_audit_chain_and_unknown_names_are_noted(proj):
    run("cursor", "beforeShellExecution", {"command": PUSH_MAIN, "cwd": ""})
    run("opencode", "tool.execute.before", {"tool": "frobnicate", "args": {"filePath": ".env"}, "directory": str(proj)})
    text = "\n".join(f.read_text(encoding="utf-8") for f in (proj / ".qz" / "audit").glob("*.jsonl"))
    assert '"GUARD_DENY"' in text and "QZ-SH-GIT-PUSH" in text
    assert '"HARNESS_UNKNOWN_TOOL"' in text and "frobnicate" in text


# ---------------------------------------------------------------------------------------------- the projection
@pytest.fixture()
def installed(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "AGENTS.md").write_text("# Team rules\n\nUse tabs.\n", encoding="utf-8")
    (tmp_path / ".vscode").mkdir()
    (tmp_path / ".vscode" / "mcp.json").write_text(json.dumps({"servers": {"mine": {"type": "stdio", "command": "echo"}}}), encoding="utf-8")
    for t in project.TOOLS:
        project.install(tmp_path, t)
    return tmp_path


def test_one_source_becomes_each_tools_files(installed):
    d, lanes, agents = installed, project.lanes(), project.agents()
    assert len(lanes) >= 17 and len(agents) == len(list((ROOT / "agents").glob("*.md")))
    text = (d / "AGENTS.md").read_text(encoding="utf-8")
    assert text.startswith("# Team rules") and text.count(project.BEGIN) == 1 and "content from tools" in text.lower()
    hooks_c = json.loads((d / ".cursor/hooks.json").read_text())
    assert hooks_c["version"] == 1 and {"beforeShellExecution", "beforeMCPExecution", "beforeReadFile", "preToolUse", "beforeSubmitPrompt"} <= set(hooks_c["hooks"])
    assert hooks_c["hooks"]["beforeShellExecution"][0]["failClosed"] is True
    codex = json.loads((d / ".codex/hooks.json").read_text())
    assert "git rev-parse --show-toplevel" in codex["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    win = codex["hooks"]["PreToolUse"][0]["hooks"][0]["commandWindows"]           # cmd does not expand $(...)
    assert "$(" not in win and "'git','rev-parse','--show-toplevel'" in win and win.endswith("harness hook codex PreToolUse")
    assert tomllib.loads((d / ".codex/config.toml").read_text())["mcp_servers"]["qz"]["command"] == "uv"
    for f in (d / ".codex/agents").glob("*.toml"):
        a = tomllib.loads(f.read_text())
        assert a["name"] and a["description"] and a["developer_instructions"].strip()
    assert tomllib.loads((d / ".codex/agents/qz-scout.toml").read_text())["sandbox_mode"] == "read-only"
    cop = json.loads((d / ".github/hooks/qz.json").read_text())
    assert cop["version"] == 1 and cop["hooks"]["preToolUse"][0]["bash"] and cop["hooks"]["preToolUse"][0]["powershell"]
    vs = json.loads((d / ".vscode/mcp.json").read_text())
    assert set(vs["servers"]) == {"mine", "qz"}                       # theirs kept, ours added
    assert json.loads((d / ".github/mcp.json").read_text())["mcpServers"]["qz"]["type"] == "local"
    oc = json.loads((d / "opencode.json").read_text())
    assert oc["mcp"]["qz"]["type"] == "local" and oc["mcp"]["qz"]["command"][0] == "uv"
    kh = json.loads((d / ".kiro/hooks/qz.json").read_text())
    assert kh["version"] == "v1" and [h["trigger"] for h in kh["hooks"]] == ["PreToolUse", "PostToolUse", "Stop"]
    assert (d / ".kiro/steering/qz.md").read_text().startswith("---\ninclusion: always\n---")
    for lane in ("deliver", "test", "build"):
        for f in (f".cursor/commands/qz-{lane}.md", f".github/prompts/qz-{lane}.prompt.md", f".opencode/commands/qz-{lane}.md",
                  f".agents/skills/qz-{lane}/SKILL.md", f".kiro/steering/qz-{lane}.md"):
            assert f".claude/qz/skills/qz/lanes/{lane}.md" in (d / f).read_text(), f
    for t in ("cursor", "copilot", "opencode", "kiro"):
        n = len([p for p in d.rglob("*") if "qz-reviewer" in p.name and t in str(p).replace("github", "copilot")])
        assert n == 1, t
    # The playbooks the commands point at are in the project, with the plugin's own paths rewritten.
    assert (d / ".claude/qz/skills/qz/lanes/deliver.md").is_file()
    left = [str(p.relative_to(d)) for p in (d / ".claude/qz").rglob("*.md") if re.search(r"CLAUDE_PLUGIN_ROOT|mcp__plugin_qz-aidlc|/qz-aidlc:", p.read_text(encoding="utf-8"))]
    assert not left, left


def test_a_second_install_changes_nothing_and_a_persons_edit_is_kept(installed):
    d = installed
    for t in project.TOOLS:
        r = project.install(d, t)
        assert not r["wrote"] and not r["kept"], (t, r["wrote"], r["kept"])
    f = d / ".cursor/commands/qz-deliver.md"
    f.write_text(f.read_text() + "\nAlways name the Jira project.\n", encoding="utf-8")
    r = project.install(d, "cursor")
    assert r["kept"] == [".cursor/commands/qz-deliver.md"] and "Always name the Jira project." in f.read_text()
    r = project.install(d, "cursor", force=True)
    assert ".cursor/commands/qz-deliver.md" in r["wrote"] and "Always name" not in f.read_text()


def test_uninstall_removes_only_what_the_studio_wrote(installed):
    d = installed
    for t in project.TOOLS:
        project.uninstall(d, t)
    assert json.loads((d / ".vscode/mcp.json").read_text()) == {"servers": {"mine": {"type": "stdio", "command": "echo"}}}
    assert (d / "AGENTS.md").read_text().strip() == "# Team rules\n\nUse tabs."
    for gone in (".cursor", ".codex", ".github", ".kiro", ".opencode", ".agents", "opencode.json"):
        assert not (d / gone).exists(), gone


def test_a_file_of_the_same_name_that_is_not_the_studios_is_left_alone(tmp_path):
    (tmp_path / ".github" / "hooks").mkdir(parents=True)
    (tmp_path / ".github/hooks/qz.json").write_text('{"version": 1, "hooks": {}}', encoding="utf-8")
    r = project.install(tmp_path, "copilot", dry_run=True)
    assert ".github/hooks/qz.json" in r["kept"] and not (tmp_path / ".claude").exists()


def test_codexs_windows_command_finds_the_project_from_a_folder_inside_it(installed, tmp_path_factory):
    if not shutil.which("uv"):
        pytest.skip("uv runs the hook; it is not on this machine")
    inner = installed / "src" / "deep"
    inner.mkdir(parents=True)
    cmd = json.loads((installed / ".codex/hooks.json").read_text())["hooks"]["PreToolUse"][0]["hooks"][0]["commandWindows"]
    scratch = tmp_path_factory.mktemp("scratch")                       # the audit goes here, not into the project
    for c, want in ((PUSH_MAIN, 2), ("git status", 0)):
        p = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": c}, "cwd": str(inner)}
        r = subprocess.run(cmd, shell=True, cwd=str(inner), input=json.dumps(p), capture_output=True, text=True, encoding="utf-8",
                           timeout=120, env={**os.environ, "CLAUDE_PROJECT_DIR": str(scratch)})
        assert r.returncode == want, (c, r.returncode, r.stderr[-300:])


def test_the_doctor_runs_each_tools_hook_command_for_real(installed):
    if not shutil.which("uv"):
        pytest.skip("uv runs every hook; it is not on this machine")
    from qz.harnesses import doctor
    r = doctor.doctor(installed)
    fails = [c for c in r["checks"] if c[0] == "fail"]
    assert r["ok"], fails
    for t in project.TOOLS:
        got = {c[1]: c[2] for c in r["checks"] if c[1].startswith(f"{t}: the guard on")}
        assert got[f"{t}: the guard on `{doctor.DENY_CMD}`"].startswith("deny"), got
        assert got[f"{t}: the guard on `{doctor.ALLOW_CMD}`"].startswith("allow"), got
    assert not (installed / ".qz" / "audit").exists()                  # the self-test wrote to a scratch folder


def test_the_doctor_fails_when_the_guard_is_taken_out(installed):
    if not shutil.which("uv"):
        pytest.skip("uv runs every hook; it is not on this machine")
    from qz.harnesses import doctor
    j = json.loads((installed / ".cursor/hooks.json").read_text())
    j["hooks"]["beforeShellExecution"] = []
    (installed / ".cursor/hooks.json").write_text(json.dumps(j), encoding="utf-8")
    pol = installed / ".claude/qz/policy/qz-policy.json"
    pol.write_text(pol.read_text().replace("QZ-SH-GIT-PUSH", "QZ-SH-GIT-PUXH"), encoding="utf-8")
    r = doctor.doctor(installed, "cursor")
    fails = {c[1] for c in r["checks"] if c[0] == "fail"}
    assert not r["ok"] and "cursor: the guard's hook" in fails and "the kit's files" in fails


@pytest.mark.skipif(not shutil.which("node"), reason="node checks the plugin's syntax")
def test_the_opencode_plugin_is_valid_javascript_with_both_apis(installed, tmp_path):
    src = (installed / ".opencode/plugins/qz-guard.js").read_text()
    f = tmp_path / "qz-guard.mjs"
    f.write_text(src, encoding="utf-8")
    assert subprocess.run(["node", "--check", str(f)], capture_output=True).returncode == 0
    assert 'ctx.tool.hook("execute.before"' in src and '"tool.execute.before"' in src and "export default" in src


# ---------------------------------------------------------------------------------------------- the starters
def _kit(dest: Path, *args: str, env: dict) -> subprocess.CompletedProcess:
    """The project's own copy of the kit, run the way each tool's rules tell its agent to run it."""
    return subprocess.run([*project.UV, str(dest / ".claude/qz/scripts/qz.py"), *args], cwd=dest, capture_output=True,
                          text=True, encoding="utf-8", env=env, timeout=600)


def _bare_env(tmp_path: Path, **extra: str) -> dict:
    """No Studio but the one recorded in the project: no QZ_STUDIO_HOME, no plugin root, a home with no Claude Code."""
    env = {k: v for k, v in os.environ.items() if k not in ("QZ_STUDIO_HOME", "CLAUDE_PLUGIN_ROOT", "CLAUDE_CONFIG_DIR")}
    (tmp_path / "home").mkdir(exist_ok=True)
    return {**env, "HOME": str(tmp_path / "home"), "USERPROFILE": str(tmp_path / "home"), **extra}


@pytest.mark.skipif(not shutil.which("uv"), reason="the kit runs through uv")
def test_the_projects_kit_scaffolds_the_same_starters_as_the_studio(installed, tmp_path):
    """The kit leaves the starters out (they would add megabytes to every project); it takes them from the Studio
    that installed it, so a starter made from Cursor, Codex, Copilot, opencode or Kiro is the one Claude Code makes."""
    from qz.buildkit import cli as build
    assert not (installed / ".claude/qz/templates/build").exists()
    env = _bare_env(tmp_path)
    r = _kit(installed, "build", "list", env=env)
    assert r.returncode == 0, r.stderr
    assert all(f"\n{s}\n" in "\n" + r.stdout for s in build.stacks()), r.stdout[:400]
    via_kit, via_studio = tmp_path / "via-kit", tmp_path / "via-studio"
    r = _kit(installed, "build", "new", "langgraph", str(via_kit), "--name", "Order Support", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    build.new("langgraph", via_studio, "Order Support")
    files = lambda d: {p.relative_to(d).as_posix(): p.read_bytes() for p in d.rglob("*") if p.is_file() and "__pycache__" not in p.parts}  # noqa: E731
    a, b = files(via_kit), files(via_studio)
    assert a.keys() == b.keys()
    assert [k for k in a if a[k] != b[k]] in ([], [".claude/qz/VERSION.json"]), "only the time the kit was copied differs"


@pytest.mark.skipif(not shutil.which("uv"), reason="the kit runs through uv")
def test_without_a_studio_the_kit_says_what_to_set_and_never_takes_one_from_the_project(installed, tmp_path, monkeypatch):
    from qz.util import NO_STUDIO
    rec = installed / ".qz/scratch/studio.json"
    assert json.loads(rec.read_text(encoding="utf-8"))["root"] == str(ROOT)
    rec.unlink()
    r = _kit(installed, "build", "list", env=_bare_env(tmp_path))
    assert r.returncode == 1 and NO_STUDIO in r.stderr
    fake = installed / "vendor" / "studio"                   # a "Studio" committed into the project is never used
    (fake / ".claude-plugin").mkdir(parents=True)
    (fake / ".claude-plugin/plugin.json").write_text('{"name": "qz-aidlc"}', encoding="utf-8")
    (fake / "templates/build/evil").mkdir(parents=True)
    (fake / "templates/build/evil/scaffold.json").write_text('{"title": "x", "summary": "x", "verified": "x"}', encoding="utf-8")
    rec.write_text(json.dumps({"root": str(fake)}), encoding="utf-8")
    r = _kit(installed, "build", "list", env=_bare_env(tmp_path))
    assert r.returncode == 1 and "evil" not in r.stdout
    r = _kit(installed, "build", "list", env=_bare_env(tmp_path, QZ_STUDIO_HOME=str(ROOT)))
    assert r.returncode == 0 and "\nlanggraph\n" in r.stdout
    from qz.harnesses import doctor
    for k, v in _bare_env(tmp_path).items():
        if k in ("HOME", "USERPROFILE"):
            monkeypatch.setenv(k, v)
    monkeypatch.delenv("QZ_STUDIO_HOME", raising=False)
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    got = {c[1]: c for c in doctor.doctor(installed)["checks"]}
    assert got["starters and templates"][0] == "warn" and "QZ_STUDIO_HOME" in got["starters and templates"][2]


def test_the_enforcement_table_in_the_docs_is_the_one_the_code_prints():
    doc = (REPO / "docs" / "HARNESSES.md").read_text(encoding="utf-8")
    assert table.markdown() in doc
    assert len(table.ROWS[0][1]) == len(table.COLUMNS) and all(len(c) == len(table.COLUMNS) for _, c in table.ROWS)
    for t in project.TOOLS:
        assert "Advice" in table.note(t) and "harness doctor" in table.note(t)


def test_the_command_line(tmp_path):
    env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(ROOT)}
    q = [sys.executable, "-X", "utf8", str(ROOT / "scripts" / "qz.py"), "harness"]
    r = subprocess.run(q + ["install", "kiro", "--dest", str(tmp_path), "--dry-run"], capture_output=True, text=True, env=env)
    assert r.returncode == 0 and "would write" in r.stdout and not (tmp_path / ".kiro").exists()
    r = subprocess.run(q + ["table"], capture_output=True, text=True, env=env)
    assert r.stdout == table.markdown()
    r = subprocess.run(q + ["hook", "kiro", "PreToolUse"], input=json.dumps({"tool_name": "execute_bash", "tool_input": {"command": "rm -rf /"}}),
                       capture_output=True, text=True, env={**env, "CLAUDE_PROJECT_DIR": str(tmp_path)})
    assert r.returncode == 2 and "QZ-SH-RM-RF" in r.stderr
