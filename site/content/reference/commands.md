# Every command

Every command, as `/qz-aidlc:qz-help` lists it inside Claude. Type a command, then one line saying what you need;
every command starts a run, so time, tokens and approvals are recorded against it.

!!! tip "Where `qz ...` commands run"
    In Claude Code the lanes run them for you. From a terminal in the folder you cloned, `qz` is
    `uv run -q --no-project --python ">=3.11,<3.14" python -I -X utf8 plugins/qz-aidlc/scripts/qz.py`; inside a
    project the Studio created, `python3 .claude/qz/scripts/qz.py`.

<!-- include: plugins/qz-aidlc/skills/qz-help/commands.md -->

## QualiZeal names

<!-- include: docs/QUICK-GUIDE.md#QualiZeal names -->
