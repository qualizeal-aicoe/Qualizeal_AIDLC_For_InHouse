"""The morning report, the night's event log, and a replay of the night for a screen recording.

REPORT.md is rewritten after every save, so it is ready even if the night ends early: what was picked and why, where
each result is, the decisions Claude made without the person (every answer marked ASSUMED in a SPEC.md), what to do
with each result, and what the night read. events.jsonl keeps every step for `qz night replay`."""
from __future__ import annotations

import datetime as _dt
import json
import re
import time
from pathlib import Path

from ..util import read_json

STATUS = {"done": "done", "in progress": "in progress", "failed": "failed", "picked": "not started", "working": "in progress"}


def event(night: Path, now: _dt.datetime, kind: str, task: str | None = None, **fields) -> None:
    rec = {"t": now.isoformat(timespec="seconds"), "kind": kind, **({"task": task} if task else {}), **fields}
    night.mkdir(parents=True, exist_ok=True)
    with open(night / "events.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")


def _n(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _hm(iso: str | None) -> str:
    if not iso:
        return "?"
    try:
        return _dt.datetime.fromisoformat(iso).strftime("%H:%M")
    except ValueError:
        return "?"


def assumed(cwd: Path, limit: int = 4) -> tuple[int, list[str]]:
    """How many decisions in SPEC.md are marked ASSUMED, and the first few of them."""
    try:
        lines = (cwd / "SPEC.md").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return 0, []
    hits = [re.sub(r"^[\s>*#\-\d.)]+", "", ln).strip() for ln in lines if "ASSUMED" in ln]
    hits = [h for h in hits if h]
    return len(hits), [h[:160] for h in hits[:limit]]


def where(t: dict, github: bool) -> str:
    if github:
        return f"draft pull request from `{t['branch']}`" if t.get("work_commits") else "nothing pushed (no changes)"
    if t.get("branch"):
        return f"branch `{t['branch']}`, worktree `{t['dir']}`"
    return f"`{t['cwd']}`"


def text(state: dict) -> str:
    tasks = state.get("tasks") or []
    count = {s: sum(1 for t in tasks if t.get("status") == s) for s in ("done", "in progress", "failed")}
    ended = state.get("ended")
    head = [f"# Night of {state.get('date')}", "",
            f"{_hm(state.get('started'))} to {_hm(ended) if ended else 'still running'} · {state.get('signin') or 'sign-in not known'}"
            f" · results in `{state.get('dir')}`",
            f"{len(tasks)} task{'s' if len(tasks) != 1 else ''}: {count['done']} done, {count['in progress']} in progress, "
            f"{count['failed']} failed · {_n(state.get('runs', 0), 'Claude run')} · {_n(state.get('limits', 0), 'usage limit')} hit."]
    if state.get("why_ended"):
        head.append(f"It stopped because {state['why_ended']}.")
    out = head + [""]
    if tasks:
        out += ["| Task | Kind | Status | Where | Why it was picked |", "|---|---|---|---|---|"]
        for t in tasks:
            why = str(t.get("why") or "").replace("|", "/")
            out.append(f"| {t['title']} | {t['kind']} | {STATUS.get(t.get('status'), t.get('status'))} | "
                       f"{where(t, bool(state.get('github')))} | {why} |")
        out += ["", "## Decisions it made for you", ""]
        any_assumed = False
        for t in tasks:
            n, first = int(t.get("assumed") or 0), t.get("assumed_lines") or []
            if n:
                any_assumed = True
                out.append(f"{t['title']}: {n} answer{'s' if n != 1 else ''} marked ASSUMED in its SPEC.md. Read "
                           f"{'them' if n != 1 else 'it'} before you keep the work:")
                out += [f"- {x}" for x in first]
                out.append("")
        if not any_assumed:
            out += ["None of the specs marks a decision as ASSUMED. The questions it asked itself are in each GRILL.md.", ""]
        out += ["## What to do with it", ""]
        if state.get("github"):
            out += ["- Each task with changes is a draft pull request. Review it, mark it ready and merge it as you would any other; "
                    "close it to throw the work away.",
                    "- Draft pull requests opened by the workflow do not start other workflows; push a commit or close and reopen "
                    "one to run your checks on it."]
        else:
            out += ["- A folder: open it and try what its DONE.md says. Keep it, or delete the folder.",
                    "- A branch: review it like any other (`git log` on it in your repository), then open a pull request from it, "
                    "or remove the worktree and delete the branch. Nothing was pushed."]
        out += ["- A task still in progress has its NOTES.md: pin it (`qz night pin \"...\"`) and another night picks it up.", ""]
    read = state.get("sources") or {}
    parts = [f"{k} {v}" for k, v in (read.get("read") or {}).items()]
    out += ["## What it read", "",
            (" · ".join(parts) or "nothing") + (" · your chats and notes: on" if read.get("personal") else " · your chats and notes: off")
            + (f" · {read['set_aside']} snippet{'s' if read['set_aside'] != 1 else ''} set aside because "
               f"{'they' if read['set_aside'] != 1 else 'it'} spoke to an AI" if read.get("set_aside") else "")]
    out += [f"- {n}" for n in read.get("notes") or []]
    out += ["", "Made by the QualiZeal AI-DLC Studio's night lane. The agent pushed, merged and sent nothing; every answer "
            "marked ASSUMED is a guess made while you slept."]
    return "\n".join(out).rstrip() + "\n"


def write(night: Path, state: dict) -> Path:
    p = night / "REPORT.md"
    p.write_text(text(state), encoding="utf-8")
    return p


def nights(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return sorted((d for d in root.iterdir() if (d / "state.json").is_file()), key=lambda d: (d / "state.json").stat().st_mtime)


def latest(root: Path, date: str | None = None) -> Path | None:
    found = [d for d in nights(root) if not date or d.name.startswith(date)]
    return found[-1] if found else None


def summary(state: dict) -> str:
    tasks = state.get("tasks") or []
    done = sum(1 for t in tasks if t.get("status") == "done")
    return f"{state.get('date')}: {len(tasks)} tasks, {done} done, {state.get('limits', 0)} limits hit"


GLYPH = {"start": "*", "read": ">", "pick": "+", "run": ">", "spec": "+", "limit": "~", "wait": "~", "save": "v",
         "done": "+", "left": "-", "error": "!", "end": "*"}


def replay(night: Path, seconds: float = 20.0, out=print, sleep=time.sleep) -> int:
    """Play the night back in a few seconds, one line per event, spaced in proportion to the real gaps."""
    try:
        evs = [json.loads(x) for x in (night / "events.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        out(f"No events in {night}.")
        return 1
    if not evs:
        out(f"No events in {night}.")
        return 1
    ts = [_dt.datetime.fromisoformat(e["t"]).timestamp() for e in evs]
    span = max(ts[-1] - ts[0], 1.0)
    for i, e in enumerate(evs):
        if i:
            sleep(max(0.0, (ts[i] - ts[i - 1]) / span * seconds))
        detail = " ".join(f"{k}={v}" for k, v in e.items() if k not in ("t", "kind", "task"))
        out(f"{_hm(e['t'])} {GLYPH.get(e['kind'], '.')} {e['kind']:<6} {e.get('task') or ''} {detail}".rstrip())
    st = read_json(night / "state.json", {}) or {}
    if st:
        out(f"Morning: {summary(st)} · {night / 'REPORT.md'}")
    return 0
