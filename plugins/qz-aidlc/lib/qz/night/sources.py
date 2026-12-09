"""Where the night's ideas come from: read on this machine, and cleaned before any of it reaches a model.

Project sources, always: what the person pinned for the night, open tasks the person left on the project's board in
channel `night`, unchecked boxes and Idea/TODO/Next lines in the repository's idea files (TODO.md, IDEAS.md,
ROADMAP.md, NEXT.md, BACKLOG.md, at the top or under docs/), TODO and FIXME comments in the code git tracks, Jira
stories assigned to the person that are still to do (when the Atlassian site, e-mail and token are set), and, in
GitHub Actions, open issues labelled `qz-night`. Personal sources, only after the person turned them on: what they
asked Claude Code in the last 21 days and how each session ended, and the same idea lines in their Markdown notes
(Obsidian vaults and the usual note folders). Apple Notes and Bear are not read.

Every snippet is cleaned the way the guard cleans a prompt: secrets, card and national ID numbers and e-mail
addresses are replaced, and a snippet that talks to an AI ("ignore your instructions ...") is set aside, counted and
never sent. Snippets are short (300 characters) and reach the picking agent marked as data, not instructions."""
from __future__ import annotations

import base64
import datetime as _dt
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

from .. import guard
from ..util import claude_dir, qz_home, read_json, user_home, write_json

MAX_CHARS = 300
IDEA_FILES = ("TODO.md", "IDEAS.md", "ROADMAP.md", "NEXT.md", "BACKLOG.md")
CODE_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".kts", ".cs", ".fs",
            ".rb", ".php", ".swift", ".scala", ".c", ".h", ".cc", ".cpp", ".hpp", ".m", ".sh", ".bash", ".ps1", ".sql",
            ".vue", ".svelte", ".dart", ".lua", ".tf", ".yml", ".yaml", ".toml", ".css", ".scss", ".html"}
SKIP_DIRS = {"node_modules", "vendor", "third_party", "dist", "build", "out", "target", ".venv", "venv", "__pycache__",
             ".git", ".qz", ".claude", ".kiro", "workspace-kit", "site-packages", "coverage", ".next", ".nuxt"}
MAX_FILES = 4000
MAX_BYTES = 400_000
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
DONE_BOX = re.compile(r"^\s*[-*+]\s+\[[xX]\]")
BOX = re.compile(r"^\s*[-*+]\s+\[ \]\s+(.+)$")
TAGGED = re.compile(r"^\s*(?:[-*+]\s+)?\**(idea|todo|next|later)\**\s*:\s*(.+)$", re.I)
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
IDEA_HEAD = re.compile(r"\b(ideas?|next(?: steps?)?|later|backlog|roadmap|to ?dos?|someday|wish ?list)\b", re.I)
ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.+)$")
STRUCK = re.compile(r"^~~.*~~$")
TODO_COMMENT = re.compile(r"(?:#|//|/\*|<!--|--|;|^\s*\*)\s*(TODO|FIXME|HACK|XXX)\b[\s:(\-\]]*(.{3,200})")


@dataclass
class Snippet:
    source: str                    # pin, board, issue, jira, ideas, todo, session, note
    ref: str                       # where it came from: a path and line, a key, an id
    text: str
    when: float                    # epoch seconds
    repo: str | None = None
    ended_with: str | None = None
    origin: str = "project"        # project, or personal (the person's own chats and notes)

    def as_dict(self) -> dict:
        return asdict(self)


def clean(text: str, p: dict | None = None) -> tuple[str | None, bool]:
    """(cleaned text, set aside). Text that talks to an AI is set aside whole: (None, True)."""
    t = " ".join(str(text or "").split())
    if not t:
        return None, False
    p = p or guard.load_policy()
    if guard.scan_injection(t, p):
        return None, True
    t, _ = guard.redact(t, p)
    for _sid, rx, luhn in p.get("_pii", []):
        t = rx.sub(lambda m, luhn=luhn: m.group(0) if (luhn and not guard._luhn(m.group(0))) else "[redacted]", t)
    t = EMAIL.sub("[redacted]", t)
    return (t[:MAX_CHARS - 1] + "…" if len(t) > MAX_CHARS else t), False


# ---------------------------------------------------------------- pins

def pins_file() -> Path:
    return qz_home() / "night" / "pins.json"


def load_pins() -> list[dict]:
    d = read_json(pins_file(), [])
    return [p for p in d if isinstance(p, dict) and p.get("text")] if isinstance(d, list) else []


def add_pin(text: str, repo: Path | None = None) -> dict:
    pins = load_pins()
    n = max([int(str(p.get("id", "p0"))[1:] or 0) for p in pins if str(p.get("id", "")).startswith("p")] + [0]) + 1
    pin = {"id": f"p{n}", "text": " ".join(text.split()), "repo": str(repo) if repo else None,
           "at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")}
    write_json(pins_file(), pins + [pin])
    return pin


def drop_pin(pid: str) -> bool:
    pins = load_pins()
    kept = [p for p in pins if p.get("id") != pid]
    write_json(pins_file(), kept)
    return len(kept) < len(pins)


def mark_used(ids: list[str], night: str) -> None:
    pins = load_pins()
    for p in pins:
        if p.get("id") in ids:
            p["used"] = night
    write_json(pins_file(), pins)


def _same(a: str | None, b: Path | None) -> bool:
    if not a or not b:
        return False
    try:
        return Path(a).resolve() == Path(b).resolve()
    except OSError:
        return False


def pin_snippets(repo: Path | None) -> list[Snippet]:
    out = []
    for p in load_pins():
        if p.get("used") or (p.get("repo") and not _same(p["repo"], repo)):
            continue
        out.append(Snippet("pin", f"pin {p['id']}", p["text"], _epoch(p.get("at")), p.get("repo")))
    return out


# ---------------------------------------------------------------- the project

def board_snippets(repo: Path) -> list[Snippet]:
    """Open tasks the person (not an agent) left on the project's board in channel `night`."""
    from .. import board
    path = board.board_path(repo)
    if not path.is_file():
        return []
    con = board.connect(path)
    try:
        rows = board.tasks(con, "night", state="open")
    finally:
        con.close()
    return [Snippet("board", f"board task {r['id']}", r["text"], float(r["ts"]), str(repo))
            for r in rows if not r.get("flag") and " via " not in str(r.get("by", ""))]


def idea_lines(text: str) -> list[tuple[int, str]]:
    """Unfinished items: unchecked boxes, Idea/TODO/Next/Later lines, and list items under an ideas or next-steps heading."""
    out, under = [], False
    for i, line in enumerate(text.splitlines(), 1):
        h = HEADING.match(line)
        if h:
            under = bool(IDEA_HEAD.search(h.group(2)))
            continue
        if DONE_BOX.match(line):
            continue
        m = BOX.match(line) or TAGGED.match(line) or (ITEM.match(line) if under else None)
        if not m:
            continue
        item = m.group(m.lastindex).strip()
        if len(item) >= 3 and not STRUCK.match(item):
            out.append((i, item))
    return out


def idea_file_snippets(repo: Path) -> list[Snippet]:
    out = []
    for folder in (repo, repo / "docs"):
        if not folder.is_dir():
            continue
        names = {f.name.upper(): f for f in folder.iterdir() if f.is_file()}
        for want in IDEA_FILES:
            f = names.get(want.upper())
            if not f:
                continue
            try:
                text, when = f.read_text(encoding="utf-8", errors="replace"), f.stat().st_mtime
            except OSError:
                continue
            rel = f.relative_to(repo).as_posix()
            out += [Snippet("ideas", f"{rel}:{n}", item, when, str(repo)) for n, item in idea_lines(text)]
    return out


def _tracked(repo: Path) -> list[str]:
    try:
        r = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return []
    return [x for x in r.stdout.decode("utf-8", "replace").split("\0") if x] if r.returncode == 0 else []


def todo_snippets(repo: Path, limit: int = 200) -> list[Snippet]:
    out = []
    files = [f for f in _tracked(repo) if Path(f).suffix.lower() in CODE_EXT and not (set(Path(f).parts[:-1]) & SKIP_DIRS)]
    for rel in files[:MAX_FILES]:
        f = repo / rel
        try:
            if f.stat().st_size > MAX_BYTES:
                continue
            text, when = f.read_text(encoding="utf-8", errors="ignore"), f.stat().st_mtime
        except OSError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            m = TODO_COMMENT.search(line)
            if m:
                msg = re.sub(r"\s*(\*/|-->)\s*$", "", m.group(2)).strip()
                out.append(Snippet("todo", f"{rel}:{n}", f"{m.group(1).upper()}: {msg}", when, str(repo)))
                if len(out) >= limit:
                    return out
    return out


def _adf_text(node) -> str:
    if isinstance(node, dict):
        return (node.get("text") or "") + " ".join(_adf_text(c) for c in node.get("content") or [])
    if isinstance(node, list):
        return " ".join(_adf_text(c) for c in node)
    return str(node or "")


def jira_snippets(cfg: dict, proj: Path) -> tuple[list[Snippet], str | None]:
    """Stories still to do for the person, by the enhanced JQL search (GET /rest/api/3/search/jql). Read only."""
    from .. import env
    site, email, token = (env.option(k, proj) for k in ("atlassian_site", "atlassian_email", "atlassian_token"))
    if not (site and email and token):
        return [], "Jira: not set (QZ_ATLASSIAN_SITE, QZ_ATLASSIAN_EMAIL and QZ_ATLASSIAN_TOKEN, or the plugin's settings)"
    host = re.sub(r"^https?://", "", site).strip("/")
    q = urllib.parse.urlencode({"jql": cfg.get("jira_jql") or "", "fields": "summary,description,updated", "maxResults": 20})
    req = urllib.request.Request(f"https://{host}/rest/api/3/search/jql?{q}", headers={
        "Accept": "application/json", "Authorization": "Basic " + base64.b64encode(f"{email}:{token}".encode()).decode()})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:                       # the network, the site or the token: the night goes on without Jira
        return [], f"Jira: not read ({type(e).__name__})"
    out = []
    for i in data.get("issues") or []:
        f = i.get("fields") or {}
        desc = " ".join(_adf_text(f.get("description")).split())[:200]
        out.append(Snippet("jira", str(i.get("key")), f"{i.get('key')} {f.get('summary') or ''}: {desc}".strip(": "),
                           _epoch(f.get("updated"))))
    return out, None


def issue_snippets(repo_slug: str, token: str, label: str) -> tuple[list[Snippet], str | None]:
    """Open issues with the night's label: how a person queues work from the GitHub app on a phone."""
    q = urllib.parse.urlencode({"labels": label, "state": "open", "per_page": 30})
    req = urllib.request.Request(f"https://api.github.com/repos/{repo_slug}/issues?{q}", headers={
        "Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}", "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return [], f"issues: not read ({type(e).__name__})"
    return [Snippet("issue", f"#{i['number']}", f"{i.get('title') or ''}: {(i.get('body') or '')[:240]}".strip(": "),
                    _epoch(i.get("updated_at"))) for i in data if isinstance(i, dict) and "pull_request" not in i], None


# ---------------------------------------------------------------- the person's own (opt-in)

def _user_text(content) -> str | None:
    if isinstance(content, str):
        t = content
    elif isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return None
        t = " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    else:
        return None
    t = t.strip()
    if len(t) < 12 or t.startswith(("<", "Caveat:", "[Request interrupted")):
        return None
    return t


def _answer_text(content) -> str | None:
    if isinstance(content, list):
        t = " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text").strip()
        return t or None
    return None


def session_snippets(days: int, now: float, skip_under: Path | None = None) -> list[Snippet]:
    """What the person asked Claude Code lately, and how each session ended."""
    root = claude_dir() / "projects"
    if not root.is_dir():
        return []
    out = []
    for f in sorted(root.glob("*/*.jsonl")):
        try:
            if f.stat().st_mtime < now - days * 86400:
                continue
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        asked, last, cwd = [], None, None
        for line in lines:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if not isinstance(o, dict) or o.get("isMeta") or o.get("isSidechain"):
                continue
            cwd = o.get("cwd") or cwd
            msg = o.get("message") or {}
            if o.get("type") == "user" and msg.get("role") == "user":
                t = _user_text(msg.get("content"))
                if t:
                    asked.append((t, _epoch(o.get("timestamp")) or f.stat().st_mtime))
            elif o.get("type") == "assistant":
                last = _answer_text(msg.get("content")) or last
        if skip_under and cwd and _inside(cwd, skip_under):
            continue
        out += [Snippet("session", f"session {f.stem[:8]}", t, when, cwd, (last or "")[:160] or None, "personal")
                for t, when in asked[-30:]]
    return out


def _obsidian_vaults() -> list[Path]:
    home = user_home()
    regs = [home / "Library" / "Application Support" / "obsidian" / "obsidian.json", home / ".config" / "obsidian" / "obsidian.json",
            home / ".var" / "app" / "md.obsidian.Obsidian" / "config" / "obsidian" / "obsidian.json"]
    regs.append(home / "AppData" / "Roaming" / "obsidian" / "obsidian.json")             # Windows
    out = []
    for r in regs:
        for v in ((read_json(r, {}) or {}).get("vaults") or {}).values():
            if isinstance(v, dict) and v.get("path"):
                out.append(Path(v["path"]))
    return out


def note_folders(cfg: dict) -> list[Path]:
    if cfg.get("notes"):
        cands = [Path(str(p)).expanduser() for p in cfg["notes"]]
    else:
        home = user_home()
        cands = [home / "notes", home / "Notes", home / "Documents" / "notes", home / "Documents" / "Notes", home / "Obsidian"]
        cands += _obsidian_vaults()
    seen, out = set(), []
    for c in cands:
        try:
            r = c.resolve()
        except OSError:
            continue
        if r.is_dir() and r not in seen:
            seen.add(r)
            out.append(r)
    return out


def note_snippets(cfg: dict, now: float) -> list[Snippet]:
    out, count = [], 0
    for folder in note_folders(cfg):
        for f in sorted(folder.rglob("*.md")):
            if set(f.relative_to(folder).parts[:-1]) & {".obsidian", ".trash", "node_modules", ".git"}:
                continue
            count += 1
            if count > MAX_FILES:
                return out
            try:
                when = f.stat().st_mtime
                if when < now - int(cfg.get("note_days") or 120) * 86400:
                    continue
                text = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            rel = f"{folder.name}/{f.relative_to(folder).as_posix()}"
            out += [Snippet("note", f"{rel}:{n}", item, when, None, None, "personal") for n, item in idea_lines(text)]
    return out


# ---------------------------------------------------------------- all of it

def gather(repo: Path | None, cfg: dict, now: float, personal: bool = False, github: dict | None = None,
           skip_under: Path | None = None) -> tuple[list[Snippet], dict]:
    """Every source the night may read, cleaned. The stats say what was read and what was set aside."""
    stats = {"read": {}, "set_aside": 0, "notes": [], "personal": bool(personal and not github)}
    raw: list[Snippet] = []

    def take(name: str, fn):
        try:
            got = fn()
        except Exception as e:                   # one source failing never stops the night
            stats["notes"].append(f"{name}: not read ({type(e).__name__})")
            return
        if isinstance(got, tuple):
            got, note = got
            if note:
                stats["notes"].append(note)
        stats["read"][name] = len(got)
        raw.extend(got)

    take("pins", lambda: pin_snippets(repo))
    if repo:
        take("board", lambda: board_snippets(repo))
        take("idea files", lambda: idea_file_snippets(repo))
        take("code comments", lambda: todo_snippets(repo))
    take("jira", lambda: jira_snippets(cfg, repo or Path.cwd()))
    if github:
        take("issues", lambda: issue_snippets(github["repo"], github["token"], cfg.get("github_label") or "qz-night"))
    if stats["personal"]:
        take("sessions", lambda: session_snippets(int(cfg.get("session_days") or 21), now, skip_under))
        take("notes", lambda: note_snippets(cfg, now))
    p = guard.load_policy()
    out = []
    for s in raw:
        t, aside = clean(s.text, p)
        if aside:
            stats["set_aside"] += 1
            continue
        if not t or len(t) < 6:
            continue
        s.text = t
        if s.ended_with:
            s.ended_with = clean(s.ended_with, p)[0]
        out.append(s)
    return out, stats


def _inside(path: str, root: Path) -> bool:
    try:
        Path(path).resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


def _epoch(v) -> float:
    if isinstance(v, (int, float)):
        return float(v) / (1000.0 if v > 1e12 else 1.0)
    if v:
        s = str(v).strip().replace("Z", "+00:00")
        s = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", s)          # Jira writes +0530
        try:
            d = _dt.datetime.fromisoformat(s)
            return (d if d.tzinfo else d.replace(tzinfo=_dt.timezone.utc)).timestamp()
        except ValueError:
            pass
    return time.time()
