---
name: qz-night
description: Overnight work on the Claude usage that would reset unused - what tonight would pick, pins, your own chats and notes as sources, setting it up on a laptop or in GitHub Actions, and the morning report with the decisions it made for you
argument-hint: "[status|ideas|pin <text>|sources|run|github|report]"
disable-model-invocation: true
---
`qz night ...` means `uv run -q --no-project --python ">=3.11,<3.14" python -I -B -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/qz.py" night ...`.

The night is a separate process that runs for hours. It is never started from this conversation: the session would
end it, and `qz night run` refuses to start inside one. Your part is to show the person what a night would do, help
them queue work and set it up, and go through the morning report with them.

| Asked | Do |
|---|---|
| nothing, or `status` | `qz night status`, then `qz night ideas --limit 10`. Two lines: what tonight would choose from, and anything in the way (Claude Code missing or signed out, an apiKeyHelper, the week near its floor) |
| `ideas` | `qz night ideas --limit 20`; name the top three and why they rank there (how often, how recently, where) |
| `pin <text>` | `qz night pin "<text>"`, with `--here` when it is only for this repository |
| `sources`, "my notes", "my chats" | Say what `qz night sources --personal on` reads (the last 21 days of their Claude Code prompts, unchecked boxes and Idea/TODO/Next lines in their Markdown notes) and that it stays on this computer apart from short cleaned snippets sent to choose the work. The person runs it with `--yes` themselves |
| `run`, "tonight", "while I sleep" | Give the one line to paste into a terminal of its own and leave running: the uv line above with `night run --until <wake time>`, written out in full. Say: plugged in and awake (macOS keeps itself awake; on Windows the night asks Windows not to sleep, but a closed lid may still sleep). A first task can follow `run` in quotes |
| `github`, "from my phone" | `qz night github` to show what it writes; `--yes` after the person agrees. Then docs/NIGHT.md, all on the GitHub website: the secret CLAUDE_CODE_OAUTH_TOKEN and the setting that lets Actions open pull requests. Work is queued by labelling an issue `qz-night` |
| `report`, "how did the night go" | `qz night report --json`, then in plain words: what got done and where it is, each decision marked ASSUMED that the person should confirm first, and what to do with each result |

Rules:
- Never run `qz night run` here, and never commit, push or merge a night's work for the person: each result is reviewed like any other change, through the team's pull request and its checks.
- Tasks come from what the person and the project queued; never add one they did not ask for.
- A night runs on the person's subscription only. If they ask to use an API key, explain that the night removes keys from its runs so it never turns into a bill.
