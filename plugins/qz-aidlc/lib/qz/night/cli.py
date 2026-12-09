"""`qz night`: the night lane's commands.

    qz night status                          Claude Code, the sign-in the night will use, usage left, sources, pins
    qz night ideas [--json] [--limit 20]     what it would choose from tonight, ranked (nothing is sent anywhere)
    qz night pin "<text>" [--here]           queue something for the next night (--here: only for this repository)
    qz night pins [--drop p3]                the queue
    qz night sources [--personal on|off] [--yes]   your own chats and notes as sources: off until you turn them on
    qz night run ["<first task>"] [--until 07:30 | --for 6h] [--max-tasks 4] [--dry-run] [--github] [--out DIR]
    qz night report [--json] [--date YYYY-MM-DD]
    qz night replay [--seconds 20] [--date YYYY-MM-DD]
    qz night github [--yes] [--force]       put the scheduled night workflow in this repository

Start a night in a terminal of its own and leave the computer awake and plugged in; it is not started from inside a
Claude session, which would end it. Settings: ~/.qz/night.json (yours) over .qz/night.json (the project's); only your
own file can turn your chats and notes on."""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import DEFAULTS
from ..util import claude_dir, identity, qz_home, read_json, run_text, write_json

TEMPLATE = Path(__file__).resolve().parents[3] / "templates" / "github" / "qz-night.yml"


def repo_root(start: Path | None = None) -> Path | None:
    start = start or Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    r = run_text(["git", "-C", str(start), "rev-parse", "--show-toplevel"], timeout=20)
    return Path(r.stdout.strip()).resolve() if r.returncode == 0 and r.stdout.strip() else None


def person_file() -> Path:
    return qz_home() / "night.json"


def config(repo: Path | None) -> dict:
    cfg = dict(DEFAULTS)
    project = read_json(repo / ".qz" / "night.json", {}) if repo else {}
    project = {k: v for k, v in (project or {}).items() if k in DEFAULTS and k not in ("personal", "notes")}
    mine = {k: v for k, v in (read_json(person_file(), {}) or {}).items() if k in DEFAULTS}
    cfg.update(project)
    cfg.update(mine)
    cfg["personal"] = bool(mine.get("personal"))
    return cfg


def out_root(cfg: dict, override: str | None = None) -> Path:
    return Path(os.path.expandvars(str(override or cfg.get("out") or DEFAULTS["out"]))).expanduser()


# ---------------------------------------------------------------- commands
def cmd_status(a) -> int:
    from . import agent, report, sources
    repo = repo_root()
    cfg = config(repo)
    c = agent.Claude(cfg.get("model") or "")
    v = c.version()
    print(f"Claude Code: {v}" if v else "Claude Code: not found. Install it and sign in once before a night.")
    keys = [k for k in agent.NO_KEYS[:5] if os.environ.get(k)]
    pd = agent.plugin_dir()
    print("The Studio's guard: " + ("on, from your installed plugin" if not pd else f"on, loaded for each run from {pd}"))
    try:
        from .. import budget
        hand = budget.in_hand()
        print(f"Sign-in: {budget.mode(budget.usage(), budget.setup_info())} · {budget.hand_text(hand)}")
    except Exception:
        pass
    if keys:
        print(f"{', '.join(keys)} is set here: the night removes it from each run, so the work stays on your subscription.")
    helper = (read_json(claude_dir() / "settings.json", {}) or {}).get("apiKeyHelper")
    if helper:
        print("Your Claude Code settings name an apiKeyHelper: runs would bill that key. Remove it before a night.")
    print(f"Your chats and notes: {'on' if cfg['personal'] else 'off'}"
          + ("" if cfg["personal"] else " (qz night sources --personal on --yes to add them)"))
    pins = [p for p in sources.load_pins() if not p.get("used")]
    print(f"Pins waiting: {len(pins)} · repository: {repo or 'none (only pins and your own sources can be used)'}")
    print(f"Ends at {cfg['wake']} · up to {cfg['max_tasks']} tasks · runs of up to {cfg['run_minutes']} minutes · "
          f"keeps the last {cfg['keep_week_percent']}% of the week · results in {out_root(cfg)}")
    last = report.latest(out_root(cfg))
    if last:
        st = read_json(last / "state.json", {}) or {}
        print(f"Last night: {report.summary(st)} · {last / 'REPORT.md'}")
    return 0


def _gather(repo: Path | None, cfg: dict, personal: bool):
    from . import github, rank, sources
    now = time.time()
    gh = github.context()
    snippets, stats = sources.gather(repo, cfg, now, personal=personal, github=gh, skip_under=out_root(cfg))
    return rank.rank(snippets, now), stats


def cmd_ideas(a) -> int:
    repo = repo_root()
    cfg = config(repo)
    cands, stats = _gather(repo, cfg, cfg["personal"])
    cands = cands[: a.limit]
    if a.json:
        print(json.dumps({"ideas": cands, "read": stats}, indent=2, ensure_ascii=False, default=str))
        return 0
    if not cands:
        print("Nothing to choose from: no pins, idea lines, open board tasks or TODO comments were found.")
    for c in cands:
        print(f"{c['id']:>4}  {c['score']:5.2f}  {', '.join(c['sources']):<22} {c['text'][:110]}")
    read = " · ".join(f"{k} {v}" for k, v in stats["read"].items())
    print(f"\nRead: {read or 'nothing'} · your chats and notes: {'on' if stats['personal'] else 'off'}"
          + (f" · {stats['set_aside']} set aside (spoke to an AI)" if stats["set_aside"] else ""))
    for n in stats["notes"]:
        print(f"  {n}")
    return 0


def cmd_pin(a) -> int:
    from . import sources
    text = " ".join(a.text).strip()
    if not text:
        print('Say what to pin: qz night pin "a script that tidies the test data"')
        return 2
    p = sources.add_pin(text, repo_root() if a.here else None)
    print(f"Pinned {p['id']}: {p['text']}" + (f" (only for {p['repo']})" if p.get("repo") else ""))
    return 0


def cmd_pins(a) -> int:
    from . import sources
    if a.drop:
        ok = sources.drop_pin(a.drop)
        print(f"Dropped {a.drop}." if ok else f"No pin {a.drop}.")
        return 0 if ok else 1
    pins = sources.load_pins()
    if not pins:
        print('No pins. Queue one with: qz night pin "..."')
    for p in pins:
        print(f"{p['id']:>4}  {'used ' + p['used'] if p.get('used') else 'waiting':<16} {p['text'][:100]}")
    return 0


def cmd_sources(a) -> int:
    from . import sources
    cfg = config(repo_root())
    if a.personal is None:
        print("Project sources: always (pins, the board's night channel, idea files, TODO comments, Jira when set, issues in GitHub Actions).")
        print(f"Your chats and notes: {'on' if cfg['personal'] else 'off'}.")
        if cfg["personal"]:
            print("Note folders: " + (", ".join(str(f) for f in sources.note_folders(cfg)) or "none found"))
        return 0
    mine = read_json(person_file(), {}) or {}
    if a.personal == "off":
        mine["personal"] = False
        write_json(person_file(), mine)
        print("Your chats and notes are off. Nights read only project sources.")
        return 0
    if not a.yes:
        print("This lets your nights read, on this computer only: what you asked Claude Code in the last "
              f"{cfg['session_days']} days and how each session ended, and unchecked boxes and Idea/TODO/Next lines in your "
              "Markdown notes (Obsidian vaults, ~/notes, or the folders in ~/.qz/night.json). Secrets, card and ID numbers and "
              "e-mail addresses are removed first; short snippets go to Claude to choose the night's work. Run again with --yes to "
              "turn it on.")
        return 0
    who = identity(repo_root() or Path.cwd())
    mine.update(personal=True, consent={"by": who.get("email"), "at": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
    write_json(person_file(), mine)
    print("Your chats and notes are on for your nights. Turn them off with: qz night sources --personal off")
    return 0


def _keep_awake() -> subprocess.Popen | None:
    """Keep the computer awake while the night runs: caffeinate on macOS, the execution state on Windows."""
    if sys.platform == "darwin" and shutil.which("caffeinate"):
        try:
            return subprocess.Popen(["caffeinate", "-ims", "-w", str(os.getpid())])
        except OSError:
            return None
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)   # continuous, system required
        except Exception:
            pass
    return None


def cmd_run(a) -> int:
    from . import agent, github, run as night_run
    gh = github.context() if a.github else None
    if a.github and not gh:
        print("--github runs only inside GitHub Actions (the qz-night workflow).")
        return 2
    if os.environ.get("CLAUDE_CODE_ENTRYPOINT") and not a.dry_run:      # Claude Code marks the commands it runs
        print("Start the night in a terminal of its own, not inside a Claude session: the session would end it. Copy this line:\n"
              f"  {sys.executable} {Path(sys.argv[0]).resolve()} night run" + (f" --until {a.until}" if a.until else ""))
        return 2
    repo = repo_root()
    cfg = config(repo)
    now = _dt.datetime.now().astimezone()
    if a.duration:
        span = night_run.parse_duration(a.duration)
        if not span:
            print("--for takes hours and minutes, for example 6h or 5h30m.")
            return 2
        deadline = now + span
    elif a.until or not gh:
        deadline = night_run.parse_clock(a.until or str(cfg["wake"]), now)
        if deadline is None:
            print("--until takes a time of day, for example 07:30" + ("" if a.until else f" (the wake time in your settings is {cfg['wake']!r})"))
            return 2
    else:
        deadline = now + _dt.timedelta(hours=5, minutes=30)
    if gh and deadline - now > _dt.timedelta(hours=5, minutes=40):
        deadline = now + _dt.timedelta(hours=5, minutes=40)             # a GitHub-hosted job stops at six hours
    personal = cfg["personal"] and not gh
    if a.dry_run:
        cands, stats = _gather(repo, cfg, personal)
        print(f"A night until {deadline:%a %H:%M} ({(deadline - now).total_seconds() / 3600:.1f} h) would choose from "
              f"{len(cands)} ideas; nothing was sent to Claude.")
        for c in cands[:10]:
            print(f"{c['id']:>4}  {c['score']:5.2f}  {', '.join(c['sources']):<22} {c['text'][:100]}")
        return 0
    claude = agent.Claude(cfg.get("model") or "", agent.plugin_dir())
    if not claude.version():
        print("Claude Code was not found. Install it, sign in once, then start the night again.")
        return 2
    out = out_root(cfg, a.out)
    awake = None if gh else _keep_awake()
    n = night_run.Night(repo=repo, cfg=cfg, out=out, deadline=deadline, prompt=" ".join(a.prompt) or None, github=gh,
                        personal=personal, claude=claude, max_tasks=a.max_tasks)
    print(f"Night until {deadline:%a %H:%M} · results in {n.dir}" + (" · your chats and notes: on" if personal else ""))
    (out / "LATEST").write_text(str(n.dir), encoding="utf-8")          # where the workflow's later steps find it
    try:
        state = n.run()
    except KeyboardInterrupt:
        state = n._finish("you stopped it")
    finally:
        if awake:
            awake.terminate()
    from . import report
    print(f"Morning: {report.summary(state)}. It stopped because {state['why_ended']}.\nReport: {n.dir / 'REPORT.md'}")
    return 0


def cmd_report(a) -> int:
    from . import report
    cfg = config(repo_root())
    night = report.latest(out_root(cfg, a.out), a.date)
    if not night:
        print("No night yet. Start one with: qz night run --until 07:30")
        return 1
    if a.json:
        st = read_json(night / "state.json", {}) or {}
        print(json.dumps({"dir": str(night), "summary": report.summary(st), "ended": st.get("ended"),
                          "decisions": [{"task": t["title"], "assumed": t.get("assumed", 0), "first": t.get("assumed_lines", [])}
                                        for t in st.get("tasks", []) if t.get("assumed")],
                          "report": str(night / "REPORT.md")}, indent=2, ensure_ascii=False))
        return 0
    print((night / "REPORT.md").read_text(encoding="utf-8"))
    return 0


def cmd_replay(a) -> int:
    from . import report
    cfg = config(repo_root())
    night = report.latest(out_root(cfg, a.out), a.date)
    if not night:
        print("No night to replay yet.")
        return 1
    return report.replay(night, a.seconds)


def cmd_github(a) -> int:
    repo = repo_root()
    if not repo:
        print("Run this inside the repository the night should work on.")
        return 2
    dst = repo / ".github" / "workflows" / "qz-night.yml"
    rel = dst.relative_to(repo).as_posix()
    if dst.exists() and not a.force:
        print(f"{rel} is already there. Run again with --force to replace it.")
        return 1
    if not a.yes:
        print(f"This writes {rel}: each night (and from the Run workflow button) Claude works the night lane in GitHub Actions on "
              "your subscription, and the workflow opens one draft pull request per task and a report issue. Run again with "
              "--yes to write it, then follow docs/NIGHT.md in the Studio repository: one secret and one setting, both on the "
              "GitHub website.")
        return 0
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Wrote {rel}. Commit it in a pull request, then add the secret CLAUDE_CODE_OAUTH_TOKEN (from `claude setup-token`) "
          "and allow GitHub Actions to create pull requests (Settings > Actions > General).")
    return 0


def main(name: str, argv: list[str]) -> None:
    ap = argparse.ArgumentParser(prog="qz night", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("status").set_defaults(f=cmd_status)
    i = sp.add_parser("ideas"); i.add_argument("--json", action="store_true"); i.add_argument("--limit", type=int, default=20)
    i.set_defaults(f=cmd_ideas)
    p = sp.add_parser("pin"); p.add_argument("text", nargs="*"); p.add_argument("--here", action="store_true"); p.set_defaults(f=cmd_pin)
    ps = sp.add_parser("pins"); ps.add_argument("--drop"); ps.set_defaults(f=cmd_pins)
    so = sp.add_parser("sources"); so.add_argument("--personal", choices=["on", "off"]); so.add_argument("--yes", action="store_true")
    so.set_defaults(f=cmd_sources)
    r = sp.add_parser("run"); r.add_argument("prompt", nargs="*"); r.add_argument("--until"); r.add_argument("--for", dest="duration")
    r.add_argument("--max-tasks", type=int); r.add_argument("--dry-run", action="store_true"); r.add_argument("--github", action="store_true")
    r.add_argument("--out"); r.set_defaults(f=cmd_run)
    rp = sp.add_parser("report"); rp.add_argument("--json", action="store_true"); rp.add_argument("--date"); rp.add_argument("--out")
    rp.set_defaults(f=cmd_report)
    rl = sp.add_parser("replay"); rl.add_argument("--seconds", type=float, default=20.0); rl.add_argument("--date"); rl.add_argument("--out")
    rl.set_defaults(f=cmd_replay)
    g = sp.add_parser("github"); g.add_argument("--yes", action="store_true"); g.add_argument("--force", action="store_true")
    g.set_defaults(f=cmd_github)
    a = ap.parse_args(argv)
    sys.exit(a.f(a))
