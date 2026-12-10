# The Studio in other tools: Cursor, Codex, GitHub Copilot, opencode and Kiro

Prepared by the QualiZeal AI Center of Excellence (AI CoE). For Studio 1.15.0.

AWS AI-DLC runs on seven harnesses: Claude Code, Kiro IDE and CLI, the Codex CLI, Cursor, opencode and GitHub Copilot.
The Studio now runs on the same ones. In Claude Code it is a plugin. Everywhere else, `qz harness install <tool>` writes
the Studio's layer into the project from the same files the plugin is made of: the conductor and its lanes, the agents,
the policy, the guard and the qz MCP server. A teammate who clones the project gets the same guard, because the kit it
runs from is in the project too (`.claude/qz/`).

For delivery work in one of these tools, `qz aidlc engine install --harness <tool>` (`cursor`, `codex`, `copilot`,
`opencode`, `kiro` or `kiro-v2`) installs the AWS AI-DLC release the Studio pins and has AWS set its engine up for
that tool, so AWS's own stage protocol and gates hold there, with the QualiZeal guardrails put back on top.

## Install it

From the folder where the Studio is (the repository you cloned, or the plugin), for a project:

```sh
python3 plugins/qz-aidlc/scripts/qz.py harness install cursor --dest ../my-project    # or codex, copilot, opencode, kiro, all
```

Then, from the project, `python3 .claude/qz/scripts/qz.py harness doctor`. It checks the files, then runs each tool's
hook command exactly as that tool's config file holds it, once with a call the guard must refuse
(`git push --force origin main`) and once with a call it must let through (`git status`), each in the tool's own
payload format, and reads the answer the way the tool would. Every hook runs through uv, so the machine needs uv; it
needs nothing else installed.

A second install changes nothing. A file the Studio wrote that a person has since changed is kept, and named;
`--force` overwrites it. `qz harness uninstall <tool>` removes only what the Studio wrote and nobody changed, and only
the Studio's part of a file it shares with you (your own MCP servers in `.vscode/mcp.json`, your own AGENTS.md text).

## What it writes

| Tool | Rules | Commands (one per lane) | Agents | Hooks (the guard) | MCP server |
|---|---|---|---|---|---|
| Cursor | AGENTS.md block; `.cursor/rules/qz.mdc` | `.cursor/commands/qz-<lane>.md` | `.cursor/agents/` | `.cursor/hooks.json`: beforeShellExecution, beforeMCPExecution, beforeReadFile, preToolUse, beforeSubmitPrompt, postToolUse, sessionStart, stop | `.cursor/mcp.json` |
| Codex CLI | AGENTS.md block | `.agents/skills/qz-<lane>/` | `.codex/agents/*.toml` | `.codex/hooks.json`: PreToolUse, PostToolUse, UserPromptSubmit, SessionStart, Stop | `.codex/config.toml` |
| GitHub Copilot | AGENTS.md block; `.github/instructions/qz.instructions.md` | `.github/prompts/qz-<lane>.prompt.md` | `.github/agents/*.agent.md` | `.github/hooks/qz.json`: preToolUse, postToolUse, userPromptSubmitted, sessionStart, sessionEnd | `.github/mcp.json` (CLI), `.vscode/mcp.json` (VS Code) |
| opencode | AGENTS.md block | `.opencode/commands/qz-<lane>.md` | `.opencode/agents/` | `.opencode/plugins/qz-guard.js` (opencode 2 and 1) | `opencode.json` |
| Kiro | AGENTS.md block; `.kiro/steering/qz.md` | `.kiro/steering/qz-<lane>.md` (manual) | `.kiro/agents/*.json` (CLI) | `.kiro/hooks/qz.json`: PreToolUse, PostToolUse, Stop | `.kiro/settings/mcp.json` |

The AGENTS.md block holds the same standing rules a Claude Code session starts with, and the lane table. Each tool's
own rule file says what that tool enforces and what is only advice, from the table below.

The kit in `.claude/qz/` (about 4 MB: the guard, the MCP server, the lanes' skills and agents) leaves out the
starters and templates, which would add megabytes to every project. `qz build new`, `qz build mobile`,
`qz build solution`, `qz cloud`, the proposal and deck commands and `qz demo` take them from a whole Studio instead:
`QZ_STUDIO_HOME` when it is set (the Studio's `plugins/qz-aidlc` folder), else the Studio that ran the install (noted
in the project's `.qz/scratch/studio.json`, which git ignores, so it holds a path on that machine only), else a Studio
of the same version that Claude Code installed. A starter made this way is the one Claude Code makes, byte for byte,
and the doctor says where the starters come from. A path noted inside the project itself is never used, since anyone
who can commit could put a "Studio" there. With none found, the command says what to set.

## What is enforced, and what is advice

Yes means a hook or plugin runs the Studio's guard before the call and the tool stops the call when the guard says no.
Advice means instructions the model reads and is expected to follow. Claude Code is in the first column for comparison.

| What | Claude Code | Cursor | Codex CLI | Copilot CLI | Copilot in VS Code | opencode | Kiro IDE | Kiro CLI |
|---|---|---|---|---|---|---|---|---|
| Shell commands checked before they run | Yes: deny, ask | Yes: deny, ask | Yes: deny (1) | Yes: deny, ask | Yes: deny, ask (2) | Yes: deny (1) (3) | Yes: deny (1) | Yes: V3: deny (1) (4) |
| File writes checked (protected paths, secrets, framework files) | Yes: deny, ask | Yes: deny (1) | Partly: deny (1) (5) | Yes: deny, ask | Yes: deny, ask (2) | Yes: deny (1) | Yes: deny (1) | Yes: V3: deny (1) (4) |
| Reads of credential and pricing files refused | Yes | Yes | Partly: shell only (6) | Yes | Yes (2) | Yes | Yes | Yes: V3 (4) |
| MCP calls checked (tracker, wiki and source-control writes) | Yes: deny, ask | Yes: deny, ask | Yes: deny (1) | Yes: deny, ask | Yes: deny, ask (2) | Yes: deny (1) (7) | Yes: deny (1) | Yes: V3: deny (1) (4) |
| A message holding a token, card or ID number stopped before the model | Yes | Yes | Yes | No: recorded | No: recorded | No | No (8) | No (8) |
| Secrets taken out of a tool's output before the model reads it | Yes | No | No | No | No | No | No | No |
| Audit chain and run ledger for every call and decision | Yes | Yes | Yes (9) | Yes (10) | Yes (2) | Partly: decisions (11) | Yes | Yes: V3 (4) |
| If the guard itself cannot run | Yes: refused | Yes: refused | Partly: not stated (12) | Yes: refused | Partly: not stated (2) | Yes: refused | No: runs, with a warning | No: runs, with a warning |
| Lanes, stages and gates | Yes | Advice (13) | Advice (13) | Advice (13) | Advice (13) | Advice (13) | Advice (13) | Advice (13) |
| The Studio's agents | Yes | Advice: subagents | Advice: custom agents | Advice: custom agents | Advice: custom agents | Advice: subagents | No | Advice: custom agents |
| Evals, standards and release checks | Yes: the same command line, and CI | Yes: the same command line, and CI | Yes: the same command line, and CI | Yes: the same command line, and CI | Yes: the same command line, and CI | Yes: the same command line, and CI | Yes: the same command line, and CI | Yes: the same command line, and CI |
| Console pane, status line and the report card each turn | Yes | Partly: `qz report` | Partly: `qz report` | Partly: `qz report` | Partly: `qz report` | Partly: `qz report` | Partly: `qz report` | Partly: `qz report` |

(1) The tool cannot ask a person from a hook, so a question becomes a refusal that says what the person can do instead: run the command themselves, make the change themselves, or use Claude Code.
(2) VS Code's agent hooks are in preview.
(3) opencode issue 5894 reports that calls made by subagents skip plugins.
(4) Kiro CLI 2.x reads hooks from agent files only, not from `.kiro/hooks/`; V3 and the IDE read it.
(5) Each file of a patch is checked, and a refusal is returned; a community report says some Codex releases do not honour a hook's refusal of apply_patch.
(6) Codex reads files with shell commands, so the shell check is what refuses `cat .env`.
(7) MCP tools are read from their names (server_tool).
(8) Kiro IDE's prompt hook is not used here; Kiro CLI prompt hooks cannot stop a message.
(9) Once the project is trusted and its hooks are reviewed in /hooks.
(10) Once the folder is trusted.
(11) The guard's decisions; opencode 1 also records each call after it runs.
(12) Codex's documentation does not say what happens when a hook fails; `qz harness doctor` checks that it runs.
(13) Commands, skills, prompt files or steering files point at the lane playbooks; the stage tools work through the qz MCP server, and the guard still refuses what it refuses.

## How the guard runs in each tool

Each tool's hook runs `qz.py harness hook <tool> <event>`. It reads the call in that tool's format, puts it in Claude
Code's terms (Cursor's `Shell` is a shell command, Codex's `apply_patch` is one write per file, Kiro's `fs_write` is a
write even though it carries a `command` field, an opencode MCP tool is `server_tool`), runs the same handlers the
plugin runs (the guard, the risk score, the run ledger, the audit chain), and answers in the tool's own format: Cursor's
`permission`, Codex's exit code 2, Copilot's `permissionDecision`, an error thrown in opencode, Kiro's exit code 2. A
patch that touches three files is three checks, and the strictest answer stands.

Where a tool cannot ask a person from a hook, a question becomes a refusal that says what to do instead (note 1).
Nothing the guard would have asked about runs unasked.

Cursor runs Claude Code's own hooks too, with its own tool names. The Claude Code hook now reads those names, so a
`Shell` call is checked like a `Bash` call instead of slipping through.

The guard protects itself. The kit under `.claude/qz/` and each tool's hook, MCP and Studio files are written only by
`qz harness install` and `qz vendor`; an agent that tries to write, move or delete them, from an editing tool or a
shell, is refused (QZ-GUARD-FILES). An agent cannot run a hook by hand (QZ-SH-HARNESS-HOOK), and uninstalling the guard
from a tool, or overwriting a person's edits with `--force`, waits for a person's yes (QZ-ASK-HARNESS). The doctor fails
when a kit file differs from what was vendored.

## Known traps

- **Cursor and Claude Code hooks together.** Cursor also runs `.claude/settings.json` hooks (third-party hooks, on by
  default). Where both are present the guard may run twice for one call; both read Cursor's names and the stricter
  answer stands.
- **Copilot CLI and Claude Code hooks.** Copilot CLI also reads `.claude/settings.json` hooks. Releases that do not set
  `CLAUDE_PROJECT_DIR` cannot find the script there and refuse every call (copilot-cli issue 4001). The doctor warns
  when this project has both.
- **Codex.** It reads `.codex/` only in a trusted project and runs new or changed hooks only after you review them in
  `/hooks`. Its hooks find the project with git, so the project must be a git repository. On Windows Codex runs each
  hook's `commandWindows`, which finds it from Python, because cmd does not expand the shell's `$(...)`.
- **opencode.** opencode 2 (October 2026) changed the plugin API: the file exports both forms, and opencode 1 also
  records each call after it runs. Calls from subagents are reported to skip plugins (note 3).
- **Kiro.** Kiro CLI 2.x reads hooks from agent files only; the standalone `.kiro/hooks/` file needs Kiro IDE or Kiro
  CLI V3. If the guard cannot run, Kiro shows a warning and runs the call.

## What was run, and what was not

Run here, for 1.12.0: each tool's hook payloads, as its published hook contract describes them, through the adapter
and the guard, with the answer checked in that tool's format; the projection into a project for all five tools, a
second install, a person's edit kept, `--force`, and an uninstall that leaves the team's own files; the doctor running
each tool's configured hook command through uv, refusing the force-push and allowing `git status` in all five; the
opencode plugin checked by Node; the guard's red-team with the new rules; the `langgraph` starter made through a
project's kit with all five tools installed, the same files as the Studio makes, and its 86 tests passing (also a CI
job).

Not run: the tools themselves. None is installed here, and each needs a sign-in. The table is built from each tool's
hook documentation, read on 26 November 2026, and the issues it names; the doctor is how a team checks it on its own
machines.

Sources: Cursor's hooks reference (cursor.com/docs/hooks), the Codex hooks and subagents documentation
(developers.openai.com/codex), GitHub's Copilot hooks reference and Copilot CLI MCP how-to (docs.github.com), VS Code's
agent hooks page (code.visualstudio.com), opencode's plugin, MCP and V1 migration pages (opencode.ai), and Kiro's hooks
documentation (kiro.dev).
