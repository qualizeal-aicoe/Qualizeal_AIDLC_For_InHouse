"""What each tool enforces and what it only advises: one table, printed by `qz harness table`, kept in docs/HARNESSES.md
(a test fails when the two differ) and summarised in each tool's rule file.

Yes means a hook or plugin runs the Studio's guard before the call, and the tool stops the call when the guard says
no. Advice means instructions the model reads and is expected to follow. The table says no more than the tests and the
tools' published hook contracts show; where a tool's own issue tracker reports a gap, a note says so."""
from __future__ import annotations

COLUMNS = ("Claude Code", "Cursor", "Codex CLI", "Copilot CLI", "Copilot in VS Code", "opencode", "Kiro IDE", "Kiro CLI")
KEYS = ("claude", "cursor", "codex", "copilot", "vscode", "opencode", "kiro-ide", "kiro-cli")

NOTES = {
    1: "The tool cannot ask a person from a hook, so a question becomes a refusal that says what the person can do instead: "
       "run the command themselves, make the change themselves, or use Claude Code.",
    2: "VS Code's agent hooks are in preview.",
    3: "opencode issue 5894 reports that calls made by subagents skip plugins.",
    4: "Kiro CLI 2.x reads hooks from agent files only, not from `.kiro/hooks/`; V3 and the IDE read it.",
    5: "Each file of a patch is checked, and a refusal is returned; a community report says some Codex releases do not "
       "honour a hook's refusal of apply_patch.",
    6: "Codex reads files with shell commands, so the shell check is what refuses `cat .env`.",
    7: "MCP tools are read from their names (server_tool).",
    8: "Kiro IDE's prompt hook is not used here; Kiro CLI prompt hooks cannot stop a message.",
    9: "Once the project is trusted and its hooks are reviewed in /hooks.",
    10: "Once the folder is trusted.",
    11: "The guard's decisions; opencode 1 also records each call after it runs.",
    12: "Codex's documentation does not say what happens when a hook fails; `qz harness doctor` checks that it runs.",
    13: "Commands, skills, prompt files or steering files point at the lane playbooks; the stage tools work through the qz "
        "MCP server, and the guard still refuses what it refuses.",
}

Y, P, A, N = "enforced", "partial", "advice", "no"
ROWS = [
    ("Shell commands checked before they run", [
        (Y, "deny, ask"), (Y, "deny, ask"), (Y, "deny", 1), (Y, "deny, ask"), (Y, "deny, ask", 2), (Y, "deny", 1, 3), (Y, "deny", 1), (Y, "V3: deny", 1, 4)]),
    ("File writes checked (protected paths, secrets, framework files)", [
        (Y, "deny, ask"), (Y, "deny", 1), (P, "deny", 1, 5), (Y, "deny, ask"), (Y, "deny, ask", 2), (Y, "deny", 1), (Y, "deny", 1), (Y, "V3: deny", 1, 4)]),
    ("Reads of credential and pricing files refused", [
        (Y, ""), (Y, ""), (P, "shell only", 6), (Y, ""), (Y, "", 2), (Y, ""), (Y, ""), (Y, "V3", 4)]),
    ("MCP calls checked (tracker, wiki and source-control writes)", [
        (Y, "deny, ask"), (Y, "deny, ask"), (Y, "deny", 1), (Y, "deny, ask"), (Y, "deny, ask", 2), (Y, "deny", 1, 7), (Y, "deny", 1), (Y, "V3: deny", 1, 4)]),
    ("A message holding a token, card or ID number stopped before the model", [
        (Y, ""), (Y, ""), (Y, ""), (N, "recorded"), (N, "recorded"), (N, ""), (N, "", 8), (N, "", 8)]),
    ("Secrets taken out of a tool's output before the model reads it", [
        (Y, ""), (N, ""), (N, ""), (N, ""), (N, ""), (N, ""), (N, ""), (N, "")]),
    ("Audit chain and run ledger for every call and decision", [
        (Y, ""), (Y, ""), (Y, "", 9), (Y, "", 10), (Y, "", 2), (P, "decisions", 11), (Y, ""), (Y, "V3", 4)]),
    ("If the guard itself cannot run", [
        (Y, "refused"), (Y, "refused"), (P, "not stated", 12), (Y, "refused"), (P, "not stated", 2), (Y, "refused"),
        (N, "runs, with a warning"), (N, "runs, with a warning")]),
    ("Lanes, stages and gates", [
        (Y, "")] + [(A, "", 13)] * 7),
    ("The Studio's agents", [
        (Y, ""), (A, "subagents"), (A, "custom agents"), (A, "custom agents"), (A, "custom agents"), (A, "subagents"), (N, ""), (A, "custom agents")]),
    ("Evals, standards and release checks", [
        (Y, "the same command line, and CI")] * 8),
    ("Console pane, status line and the report card each turn", [
        (Y, "")] + [(P, "`qz report`")] * 7),
]
SETUP = {
    "cursor": "Project hooks load from `.cursor/hooks.json` with no further step; Cursor reloads them when the file changes.",
    "codex": "Codex loads the project's `.codex/` only once you trust the project, and new or changed hooks only after you review them in `/hooks`.",
    "copilot": "Copilot CLI loads the repository's hooks and MCP servers after you confirm folder trust; VS Code reads `.github/hooks/` while its hooks are in preview.",
    "opencode": "The guard is a plugin in `.opencode/plugins/`, written for opencode 2 and 1; opencode loads it at start.",
    "kiro": "The hooks use the standalone `.kiro/hooks/` format that Kiro IDE and Kiro CLI V3 read; Kiro CLI 2.x does not.",
}
WORD = {Y: "Yes", P: "Partly", A: "Advice", N: "No"}


def _cell(c: tuple) -> str:
    lv, txt, *notes = c
    return WORD[lv] + (f": {txt}" if txt else "") + "".join(f" ({n})" for n in notes)


def markdown() -> str:
    lines = ["| What | " + " | ".join(COLUMNS) + " |", "|---|" + "---|" * len(COLUMNS)]
    for what, cells in ROWS:
        lines.append(f"| {what} | " + " | ".join(_cell(c) for c in cells) + " |")
    lines.append("")
    lines += [f"({n}) {t}" for n, t in NOTES.items()]
    return "\n".join(lines) + "\n"


def note(tool: str) -> str:
    """The rule file's text for one tool: what is enforced here, what is advice, and how the hooks get loaded."""
    cols = {"cursor": ["cursor"], "codex": ["codex"], "copilot": ["copilot", "vscode"], "opencode": ["opencode"], "kiro": ["kiro-ide", "kiro-cli"]}[tool]
    idx = [KEYS.index(c) for c in cols]
    enforced, other, used = [], [], []
    for what, cells in ROWS:
        for i in idx:
            lv, txt, *notes = cells[i]
            used += [n for n in notes if n not in used]
            line = f"- {what}" + (f" ({COLUMNS[i]})" if len(idx) > 1 else "") + (f": {txt}" if txt else "") + "".join(f" ({n})" for n in notes)
            (enforced if lv == Y else other).append(line + ("" if lv == Y else f" [{WORD[lv].lower()}]"))
    return ("# QualiZeal AI-DLC Studio here\n\nThe Studio's rules and lanes are in AGENTS.md. In this tool:\n\n"
            "Checked by the QualiZeal guard before the call runs:\n" + "\n".join(enforced) +
            "\n\nAdvice, or not available here (Claude Code does these):\n" + "\n".join(other) + "\n\n" +
            "\n".join(f"({n}) {NOTES[n]}" for n in sorted(used)) +
            f"\n\n{SETUP[tool]} `python3 .claude/qz/scripts/qz.py harness doctor` checks it all.\n")
