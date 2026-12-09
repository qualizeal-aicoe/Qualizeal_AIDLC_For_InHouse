"""The night in GitHub Actions: what to push, and the draft pull requests and report to open, for the workflow to do.

The agent never pushes. After the night ends, this writes publish.json beside REPORT.md: one entry per task that
changed something, with its branch (always under qz-night/), a title and a pull-request body (why it was picked, what
it was asked to make, its status, the decisions marked ASSUMED, and its SPEC.md and DONE.md). The workflow's last
step pushes those branches with the workflow's own token, opens each as a draft pull request, and posts REPORT.md as
an issue, so a person reviews it all from the GitHub app."""
from __future__ import annotations

import os
import re
from pathlib import Path

from ..util import write_json

BODY_LIMIT = 60_000
BRANCH = re.compile(r"^qz-night/\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*$")


def context() -> dict | None:
    """The repository, token, base branch and run link, which the workflow passes by name, in GitHub Actions only."""
    if os.environ.get("GITHUB_ACTIONS") != "true" or not os.environ.get("QZ_NIGHT_REPO"):
        return None
    return {"repo": os.environ["QZ_NIGHT_REPO"], "token": os.environ.get("QZ_NIGHT_GITHUB_TOKEN", ""),
            "base": os.environ.get("QZ_NIGHT_BASE") or "main", "run_url": os.environ.get("QZ_NIGHT_RUN_URL", "")}


def _read(p: Path, limit: int = 12_000) -> str:
    try:
        t = p.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""
    return t if len(t) <= limit else t[:limit] + "\n\n[cut here; the full file is on the branch]"


def body(t: dict, state: dict, gh: dict) -> str:
    cwd = Path(t["cwd"])
    status = {"done": "done", "in progress": "in progress", "failed": "failed"}.get(t.get("status"), "not started")
    issues = sorted({r for r in t.get("refs") or [] if re.match(r"^#\d+$", r)})
    parts = [f"Made overnight on {state['date']} by the QualiZeal AI-DLC Studio's night lane. This is a draft: review it "
             "before anything is merged.", "",
             f"**Status:** {status}", f"**Why it was picked:** {t.get('why') or '-'}",
             f"**What it was asked to make:** {t.get('brief') or '-'}"]
    if issues:
        parts.append(f"**From:** {', '.join(issues)}")
    if t.get("assumed"):
        parts += ["", f"**Decisions made without you ({t['assumed']}, marked ASSUMED in SPEC.md):**"]
        parts += [f"- {x}" for x in t.get("assumed_lines") or []]
    for name in ("DONE.md", "SPEC.md", "NOTES.md"):
        text = _read(cwd / name)
        if text:
            parts += ["", f"<details><summary>{name}</summary>", "", text, "", "</details>"]
    parts += ["", f"The agent pushed and merged nothing: the workflow pushed this branch after the night ended ({gh.get('run_url', '')})."]
    out = "\n".join(parts)
    return out if len(out) <= BODY_LIMIT else out[:BODY_LIMIT - 60] + "\n\n[cut to fit a pull request]"


def plan(night: Path, state: dict, gh: dict) -> Path:
    items = []
    for t in state.get("tasks") or []:
        branch = t.get("branch") or ""
        if not t.get("work_commits") or not BRANCH.match(branch):
            continue
        f = night / f"pr-{t['id']}.md"
        f.write_text(body(t, state, gh), encoding="utf-8")
        items.append({"branch": branch, "title": f"Night: {t['title']}"[:120], "body": str(f), "task": t["id"],
                      "status": t.get("status")})
    out = night / "publish.json"
    write_json(out, {"base": gh.get("base") or "main", "items": items, "report": str(night / "REPORT.md")})
    return out
