"""The record of a piece of work: what each stage wrote, what it was built from, and what was learned or decided on
the way, so a correction marks exactly the work built on it and only that is redone.

One file per story, .qz/records/<story>.jsonl, one JSON object per line, sorted by id so two branches merge entry by
entry (`qz team setup` installs the merge driver that does it). It is committed and reviewed like code. Two kinds of
entry:

- an artifact: a file a stage wrote (requirements, an architecture decision, test cases, code), with the story, the
  stage, who wrote it, the records it was built from and its status;
- a note: a constraint, a correction, a decision, a finding or a progress note, with the entries it rests on.

An artifact is ongoing while its stage runs, settled once the run moves on or the output is sealed, to redo when
something it was built from was corrected or reopened, replaced when another record took its place, and discarded
when the work was dropped. Discarded work is never shown. A record's sources come from what the stage read before it
wrote it, or from a `built-from:` list in its front matter, or from `qz records link`.

  qz records [list] [--story KEY] [--json]            every record by status, worded as the board shows it
  qz records correct <path|id> --why "<words>"        reopen a record; the work built on it is marked to redo
  qz records discard <path|id> --why "<words>"        drop a record (never shown again)
  qz records replace <old> --by <new>                  the old record is replaced by the new one
  qz records link <path> --from <path>...              say what a record was built from
  qz records settle [<path|id>...]                     mark ongoing work settled (default: the current stage's)
  qz records merge <base> <ours> <theirs> [<path>]     the git merge driver (installed by qz team setup)
  qz records questions · qz records resolve <id> ours|theirs
Standard library only; no model."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import uuid
from pathlib import Path

from .util import identity, now, project_dir, qz_dir

FOLDER = ".qz/records"
NOTE_TYPES = ("constraint", "correction", "decision", "finding", "progress")
ARTIFACT = "artifact"
SKIP = re.compile(r"(^|/)(\.qz|\.git|node_modules|\.venv|venv|__pycache__|\.pytest_cache|dist|build|bin|obj|target|\.next|coverage)(/|$)"
                  r"|\.(lock|log|tmp|pyc|swp)$|(^|/)\.DS_Store$")
CODE = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".cs", ".go", ".java", ".kt", ".rb", ".rs", ".php", ".sql", ".sh", ".ps1"}
READ_CAP = 40
HISTORY_CAP = 5


# ---------------------------------------------------------------------- where and what
def store(proj: Path) -> Path:
    d = qz_dir(proj) / "records"
    d.mkdir(parents=True, exist_ok=True)
    return d


def story_of(led: dict) -> str:
    return str(led.get("key") or led.get("run_id") or "session")


def _file(proj: Path, story: str) -> Path:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", story).strip("-") or "session"
    return store(proj) / f"{slug}.jsonl"


def rel_path(proj: Path, path: str) -> str | None:
    """The path inside the project, with forward slashes, or None when it is outside."""
    p = str(path or "").replace("\\", "/")
    root = str(Path(proj).resolve()).replace("\\", "/").rstrip("/") + "/"
    if p.lower().startswith(root.lower()):
        p = p[len(root):]
    elif p.startswith("/") or re.match(r"^[A-Za-z]:/", p):
        return None
    while p.startswith("./"):
        p = p[2:]
    return p or None


def is_record(rel: str | None) -> bool:
    return bool(rel) and not SKIP.search(rel) and ".." not in rel.split("/")


def kind_of(rel: str) -> str:
    low = rel.lower()
    if re.search(r"(^|/)(story|requirements?|user-stories)[^/]*\.md$", low) or "/requirements-analysis/" in low:
        return "requirements"
    if re.search(r"(^|/)arch/(decision|architecture)\.json$", low) or re.search(r"(^|/)(adr|architecture)/", low) \
            or re.search(r"(^|/)[^/]*(design|architecture)[^/]*\.(md|json)$", low):
        return "design"
    if re.search(r"(^|/)evals/gold\.jsonl$", low):
        return "gold cases"
    if re.search(r"(^|/)tests?/qz/[^/]+\.json$", low) or "test-design" in low or "test-cases" in low:
        return "test cases"
    if re.search(r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]+\.py$|_test\.(py|go)$|\.(test|spec)\.[cm]?[jt]sx?$|tests?\.cs$", low):
        return "tests"
    if Path(low).suffix in CODE:
        return "code"
    if low.endswith(".md"):
        return "document"
    return "file"


def artifact_id(story: str, rel: str) -> str:
    return "a-" + hashlib.sha1(f"{story}\0{rel}".encode()).hexdigest()[:10]


def note_id() -> str:
    return "n-" + uuid.uuid4().hex[:10]


def _sha(proj: Path, rel: str) -> str:
    try:
        data = (Path(proj) / rel).read_bytes().replace(b"\r\n", b"\n")
    except OSError:
        return ""
    return hashlib.sha256(data).hexdigest()[:16]


def who(proj: Path) -> str:
    return identity(proj)["name"]


# ---------------------------------------------------------------------- reading and writing
def parse(text: str) -> dict[str, dict]:
    out = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(e, dict) and e.get("id"):
            out[str(e["id"])] = e
    return out


def dump(entries: dict[str, dict] | list[dict]) -> str:
    rows = entries.values() if isinstance(entries, dict) else entries
    return "".join(json.dumps(e, sort_keys=True, ensure_ascii=False) + "\n" for e in sorted(rows, key=lambda e: str(e["id"])))


def load(proj: Path, story: str) -> dict[str, dict]:
    f = _file(proj, story)
    try:
        return parse(f.read_text(encoding="utf-8"))
    except OSError:
        return {}


def save(proj: Path, story: str, entries: dict[str, dict]) -> None:
    f = _file(proj, story)
    tmp = f.with_suffix(".jsonl.tmp")
    tmp.write_text(dump(entries), encoding="utf-8")
    tmp.replace(f)


def stories(proj: Path) -> list[str]:
    d = Path(proj) / FOLDER
    if not d.is_dir():
        return []
    out = []
    for f in sorted(d.glob("*.jsonl")):
        es = load(proj, f.stem)
        out.append(next((str(e.get("story")) for e in es.values() if e.get("story")), f.stem))
    return out


def _norm(proj: Path, ref: str) -> str:
    ref = str(ref or "").strip()
    return ref if re.fullmatch(r"[an]-[0-9a-f]{10}", ref) else (rel_path(proj, ref) or ref.replace("\\", "/"))


def find(entries: dict[str, dict], ref: str, story: str = "") -> dict | None:
    ref = str(ref or "").replace("\\", "/").strip()
    if ref in entries:
        return entries[ref]
    hits = [e for e in entries.values() if e.get("type") == ARTIFACT and e.get("path") == ref]
    return hits[0] if hits else None


# ---------------------------------------------------------------------- the stage's reads
def note_read(led: dict, proj: Path, path: str) -> None:
    """For the PostToolUse hook: a record the stage read, so what it writes next is known to be built from it."""
    rel = rel_path(proj, path)
    if not is_record(rel):
        return
    reads = led.setdefault("records_read", {})
    stage = led.get("stage") or "start"
    got = [x for x in reads.get(stage, []) if x != rel] + [rel]
    reads[stage] = got[-READ_CAP:]
    if len(reads) > 12:
        led["records_read"] = dict(list(reads.items())[-12:])


def _front_sources(proj: Path, rel: str) -> list[str]:
    """A `built-from:` list in a Markdown record's front matter."""
    if not rel.lower().endswith(".md"):
        return []
    try:
        text = (Path(proj) / rel).read_text(encoding="utf-8", errors="replace")[:4000]
    except OSError:
        return []
    m = re.match(r"﻿?---\s*\n(.*?)\n---", text, re.S)
    if not m:
        return []
    out, inside = [], False
    for line in m.group(1).splitlines():
        if re.match(r"^built[-_]from\s*:", line, re.I):
            inside = True
            rest = line.split(":", 1)[1].strip()
            if rest.startswith("[") and rest.endswith("]"):
                out += [x.strip().strip("'\"") for x in rest[1:-1].split(",") if x.strip()]
                inside = False
            elif rest:
                out.append(rest.strip("'\""))
                inside = False
            continue
        if inside:
            item = re.match(r"^\s*-\s+(.+?)\s*$", line)
            if item:
                out.append(item.group(1).strip("'\""))
            elif line.strip():
                inside = False
    return [x.replace("\\", "/") for x in out]


# ---------------------------------------------------------------------- the changes
def register(proj: Path, led: dict, path: str, by: str = "", built_from: list[str] | None = None, agent: str = "") -> dict | None:
    """A stage wrote this file. Returns its artifact entry, or None when the file is not a record."""
    rel = rel_path(proj, path)
    if not is_record(rel) or not (Path(proj) / rel).is_file():
        return None
    story = story_of(led)
    es = load(proj, story)
    aid = artifact_id(story, rel)
    sha = _sha(proj, rel)
    by = by or who(proj)
    sources = [_norm(proj, x) for x in (built_from or [])] + _front_sources(proj, rel)
    if built_from is None:
        sources += (led.get("records_read") or {}).get(led.get("stage") or "start", [])
    src_ids = []
    for s in sources:
        hit = find(es, s) or es.get(artifact_id(story, s))
        if hit and hit["id"] != aid and hit["id"] not in src_ids:
            src_ids.append(hit["id"])
    t = now()
    e = es.get(aid)
    if e is None:
        e = {"id": aid, "type": ARTIFACT, "path": rel, "kind": kind_of(rel), "story": story, "stage": led.get("stage") or "start",
             "run": led.get("run_id", ""), "by": by, "ts": t, "status": "running", "built_from": src_ids, "sha": sha, "version": 1}
        if agent:
            e["agent"] = agent
    else:
        if e.get("sha") == sha and e.get("status") in ("running", "settled"):
            if src_ids:
                e["built_from"] = sorted(set(e.get("built_from") or []) | set(src_ids))
                save(proj, story, es)
            return e
        if e.get("status") == "settled":                # a later stage rewrote settled work: a new version replaces it
            e.setdefault("history", []).append({"version": e.get("version", 1), "by": e.get("by"), "ts": e.get("ts"), "sha": e.get("sha")})
            e["history"] = e["history"][-HISTORY_CAP:]
            e["version"] = int(e.get("version", 1)) + 1
            e["replaces_by"] = by
        if e.get("status") in ("stale", "discarded"):
            e["redone"] = e.get("status") == "stale"
            for k in ("why", "was", "discarded_by", "discarded_ts"):
                e.pop(k, None)
            if "sha_at" not in e:
                e.pop("cause", None)
        if e.get("sha_at") and sha != e["sha_at"] and e.get("bumped_for") != e.get("cause"):
            e.setdefault("history", []).append({"version": e.get("version", 1), "by": e.get("by"), "ts": e.get("ts"), "sha": e.get("sha_at")})
            e["history"] = e["history"][-HISTORY_CAP:]
            e["version"] = int(e.get("version", 1)) + 1
            e["bumped_for"] = e.get("cause")
        e.update({"status": "running", "sha": sha, "by": by, "ts": t, "run": led.get("run_id", e.get("run", ""))})
        e["built_from"] = sorted(set(e.get("built_from") or []) | set(src_ids))
        if agent:
            e["agent"] = agent
    es[aid] = e
    save(proj, story, es)
    return e


def note(proj: Path, led: dict, kind: str, text: str, rests_on: list[str] | None = None, by: str = "", **extra) -> dict:
    if kind not in NOTE_TYPES:
        raise ValueError(f"a note is one of {', '.join(NOTE_TYPES)}")
    story = story_of(led)
    es = load(proj, story)
    refs = []
    for r in rests_on or []:
        hit = find(es, r) or es.get(artifact_id(story, r))
        refs.append(hit["id"] if hit else str(r))
    n = {"id": note_id(), "type": kind, "text": str(text)[:1200], "story": story, "stage": led.get("stage") or "start", "run": led.get("run_id", ""),
         "by": by or who(proj), "ts": now(), "status": "live", "rests_on": refs, **extra}
    es[n["id"]] = n
    save(proj, story, es)
    return n


def dependents(es: dict[str, dict], ids) -> list[str]:
    """Every entry built on, or resting on, these, however far down. Not the entries themselves."""
    start, seen, todo = set(ids), set(), list(ids)
    while todo:
        cur = todo.pop()
        for e in es.values():
            if e["id"] in seen or e["id"] in start:
                continue
            if cur in (e.get("built_from") or []) or cur in (e.get("rests_on") or []):
                seen.add(e["id"])
                todo.append(e["id"])
    return sorted(seen, key=lambda i: (es[i].get("ts", ""), i))


def _reopen(es: dict[str, dict], ids: list[str], cause: str, why: str) -> list[str]:
    """Reopen these records (they will be reworked) and mark what was built on them. Returns the ids marked to redo."""
    for i in ids:
        e = es[i]
        if e.get("type") == ARTIFACT and e.get("status") != "discarded":
            e.update({"status": "running", "cause": cause, "sha_at": e.get("sha", "")})
    marked = []
    for d in dependents(es, ids):
        e = es[d]
        if e.get("status") in ("discarded", "replaced"):
            continue
        if e.get("type") == ARTIFACT:
            if e.get("status") != "stale":
                e["was"] = e.get("status")
            e.update({"status": "stale", "cause": cause, "why": why})
            marked.append(d)
        elif e.get("type") == "decision" and e.get("status") in ("live", "revisit"):
            e.update({"status": "revisit", "cause": cause, "why": why})
            marked.append(d)
    return marked


def correct(proj: Path, led: dict, ref: str, why: str, by: str = "", story: str = "") -> dict:
    """The person corrected a record: it is reopened, a correction note is kept, and exactly the work built on it is
    marked to redo. Returns {"note", "target", "marked"}."""
    story = story or story_of(led)
    es = load(proj, story)
    ref = _norm(proj, ref)
    target = find(es, ref) or es.get(artifact_id(story, ref))
    if target is None:
        raise KeyError(f"no record {ref} in story {story}")
    by = by or who(proj)
    n = {"id": note_id(), "type": "correction", "text": str(why)[:1200], "story": story, "stage": led.get("stage") or "start",
         "run": led.get("run_id", ""), "by": by, "ts": now(), "status": "live", "rests_on": [], "corrects": target["id"]}
    es[n["id"]] = n
    label = describe(target)
    marked = _reopen(es, [target["id"]], n["id"], f"built on {label}, which {by} corrected")
    if target.get("type") != ARTIFACT:
        target["status"] = "replaced"
        target["replaced_by"] = {"id": n["id"], "by": by, "ts": n["ts"]}
    save(proj, story, es)
    return {"note": n, "target": target, "marked": [es[m] for m in marked]}


def reopen_stage(proj: Path, led: dict, stage: str, cause: str, why: str) -> list[dict]:
    """A move back to (or a redo of) a stage: its records are reopened and the work built on them marked to redo."""
    story = story_of(led)
    es = load(proj, story)
    ids = [e["id"] for e in es.values() if e.get("type") == ARTIFACT and e.get("stage") == stage and e.get("status") not in ("discarded", "replaced")]
    if not ids:
        return []
    marked = _reopen(es, ids, cause, why)
    save(proj, story, es)
    return [es[m] for m in marked]


def discard(proj: Path, led: dict, refs: list[str], why: str = "", by: str = "", stage: str | None = None) -> list[dict]:
    """Drop records (a cancelled piece of work, a skipped stage's drafts). Discarded work is never shown."""
    story = story_of(led)
    es = load(proj, story)
    out = []
    targets = [find(es, _norm(proj, r)) for r in refs]
    if stage:
        targets += [e for e in es.values() if e.get("type") == ARTIFACT and e.get("stage") == stage and e.get("status") == "running"]
    for e in targets:
        if e and e.get("status") != "discarded":
            e.update({"status": "discarded", "why": str(why)[:300], "discarded_by": by or who(proj), "discarded_ts": now()})
            out.append(e)
    if out:
        save(proj, story, es)
    return out


def replace(proj: Path, led: dict, old: str, new: str, by: str = "") -> dict:
    story = story_of(led)
    o = find(load(proj, story), _norm(proj, old))
    n = find(load(proj, story), _norm(proj, new)) or register(proj, led, new, by=by, built_from=[])
    if o is None or n is None:
        raise KeyError(f"no record {old if o is None else new} in story {story}")
    es = load(proj, story)
    o = es[o["id"]]
    o.update({"status": "replaced", "replaced_by": {"id": n["id"], "by": by or who(proj), "ts": now()}})
    save(proj, story, es)
    return o


def link(proj: Path, led: dict, path: str, sources: list[str]) -> dict:
    """Say what a record was built from (registering either side if the hooks have not seen it yet)."""
    story = story_of(led)
    target = find(load(proj, story), _norm(proj, path)) or register(proj, led, path, built_from=[])
    if target is None:
        raise KeyError(f"{path} is not a record here")
    ids = []
    for src in sources:
        hit = find(load(proj, story), _norm(proj, src)) or register(proj, led, src, built_from=[])
        if hit is None:
            raise KeyError(f"{src} is not a record here")
        if hit["id"] != target["id"]:
            ids.append(hit["id"])
    es = load(proj, story)
    e = es[target["id"]]
    e["built_from"] = sorted(set(e.get("built_from") or []) | set(ids))
    save(proj, story, es)
    return e


def settle(proj: Path, led: dict, stage: str | None = None, refs: list[str] | None = None, story: str = "") -> list[dict]:
    """Ongoing work becomes settled: a stage's records when the run moves on past it, a sealed output, an accepted
    review. A reopening is closed once everything it reopened has settled: if all of it ended unchanged, the work
    marked to redo because of it goes back to what it was; if anything changed, that work stays marked to redo."""
    story = story or story_of(led)
    es = load(proj, story)
    if refs:
        targets = [find(es, _norm(proj, r)) for r in refs]
    else:
        targets = [e for e in es.values() if e.get("type") == ARTIFACT and e.get("status") == "running" and (stage is None or e.get("stage") == stage)]
    out = []
    for e in targets:
        if e and e.get("status") == "running":
            e["status"] = "settled"
            e.pop("redone", None)
            out.append(e)
    groups: dict[str, list[dict]] = {}
    for e in es.values():
        if e.get("type") == ARTIFACT and e.get("cause") and "sha_at" in e:
            groups.setdefault(e["cause"], []).append(e)
    for cause, reopened in groups.items():
        if any(r.get("status") == "running" for r in reopened):
            continue                                     # still being reworked
        unchanged = all(r.get("sha") == r.get("sha_at") for r in reopened)
        for r in reopened:
            r.pop("sha_at", None)
            r.pop("cause", None)
        if unchanged:
            for e in es.values():
                if e.get("cause") == cause and e.get("status") in ("stale", "revisit"):
                    e["status"] = e.pop("was", "settled") if e.get("type") == ARTIFACT else "live"
                    e.pop("why", None)
                    e.pop("cause", None)
    save(proj, story, es)
    return out


# ---------------------------------------------------------------------- how a record is worded
LABEL = {"requirements": "Requirements", "design": "Design", "test cases": "Test cases", "tests": "Tests", "gold cases": "Gold cases",
         "code": "Code", "document": "Document", "file": "File"}


def _day(ts: str) -> str:
    import datetime as dt
    try:
        d = dt.datetime.strptime(str(ts)[:10], "%Y-%m-%d")
        return f"{d.day} {d.strftime('%b')}"
    except ValueError:
        return str(ts)[:10]


def describe(e: dict) -> str:
    if e.get("type") == ARTIFACT:
        return f"{LABEL.get(e.get('kind'), 'File').lower()} {e.get('path')}"
    return f"{e.get('type')} \"{_clip(e.get('text', ''), 60)}\""


def _clip(s: str, n: int) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


def wording(e: dict) -> str | None:
    """One line per record, by its status: settled work plainly, running work as ongoing, work to redo with why,
    replaced work with who changed it. Discarded work is never shown: None."""
    st = e.get("status")
    if st == "discarded":
        return None
    if e.get("type") == ARTIFACT:
        head = f"{LABEL.get(e.get('kind'), 'File')} {e.get('path')}"
        if e.get("version", 1) > 1 and st in ("settled", "running"):
            prev = (e.get("history") or [{}])[-1]
            head += f" (version {e['version']} by {e.get('by')}, replacing version {prev.get('version', e['version'] - 1)} by {prev.get('by') or 'someone'})"
    else:
        head = f"{str(e.get('type', 'note')).capitalize()}: {_clip(e.get('text', ''), 100)}"
    if st in ("settled", "live"):
        return head
    if st == "running":
        return f"{head}, ongoing" + (" (being redone)" if e.get("redone") else " (reopened)" if e.get("cause") else "")
    if st == "stale":
        return f"{head}, to redo: {e.get('why') or 'something it was built from changed'}"
    if st == "revisit":
        return f"{head}, to work out again: {e.get('why') or 'something it rests on changed'}"
    if st == "replaced":
        r = e.get("replaced_by") or {}
        return f"{head}, replaced by {r.get('by') or 'someone'} on {_day(r.get('ts', ''))}"
    return head


ORDER = {"stale": 0, "revisit": 0, "running": 1, "settled": 2, "live": 2, "replaced": 3}
COUNT_WORDS = (("settled", "settled"), ("running", "ongoing"), ("stale", "to redo"), ("revisit", "to work out again"), ("replaced", "replaced"))


def summary(proj: Path, story: str | None = None) -> dict:
    """Counts and lines for the board, the band and the report card. Discarded work is left out entirely."""
    names = [story] if story else stories(proj)
    lines, counts = [], {}
    for s in names:
        es = load(proj, s)
        shown = [e for e in es.values() if e.get("status") != "discarded" and (e.get("type") == ARTIFACT or e.get("type") in ("decision", "constraint", "correction", "finding"))]
        for e in sorted(shown, key=lambda e: (ORDER.get(e.get("status"), 4), e.get("type") != ARTIFACT, e.get("path") or e.get("ts", ""))):
            w = wording(e)
            if w:
                lines.append({"story": s, "id": e["id"], "status": e.get("status"), "type": e.get("type"), "text": w})
                if e.get("type") == ARTIFACT or e.get("status") == "revisit":
                    counts[e["status"]] = counts.get(e["status"], 0) + 1
    return {"counts": counts, "lines": lines, "stories": names}


def band(proj: Path, story: str) -> str:
    """'3 settled, 1 ongoing, 2 to redo' for the status line, or '' when the story has no records yet."""
    c = summary(proj, story)["counts"]
    parts = [f"{c[k]} {w}" for k, w in COUNT_WORDS if c.get(k)]
    return ", ".join(parts)


def questions(proj: Path) -> list[dict]:
    """Entries a merge could not settle by any rule: each waits for a person."""
    out = []
    for s in stories(proj):
        out += [e for e in load(proj, s).values() if e.get("conflict")]
    return out


# ---------------------------------------------------------------------- command line
def _led(proj: Path) -> dict:
    from . import ledger
    return ledger.load(proj)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="qz records", description="What each stage wrote, what it was built from, and its status.")
    sp = ap.add_subparsers(dest="cmd")
    x = sp.add_parser("list"); x.add_argument("--story"); x.add_argument("--json", action="store_true")
    for name in ("correct", "discard"):
        x = sp.add_parser(name); x.add_argument("ref", nargs="+"); x.add_argument("--why", default=""); x.add_argument("--story")
    x = sp.add_parser("replace"); x.add_argument("old"); x.add_argument("--by", dest="new", required=True)
    x = sp.add_parser("link"); x.add_argument("path"); x.add_argument("--from", dest="sources", nargs="+", required=True)
    x = sp.add_parser("settle"); x.add_argument("ref", nargs="*")
    x = sp.add_parser("merge"); x.add_argument("base"); x.add_argument("ours"); x.add_argument("theirs"); x.add_argument("path", nargs="?")
    sp.add_parser("questions")
    x = sp.add_parser("resolve"); x.add_argument("id"); x.add_argument("side", choices=["ours", "theirs"])
    a = ap.parse_args(argv or ["list"])
    if a.cmd == "merge":
        from . import team
        return team.merge_driver(a.base, a.ours, a.theirs, a.path)
    proj = project_dir()
    if a.cmd in (None, "list"):
        s = summary(proj, getattr(a, "story", None))
        if getattr(a, "json", False):
            print(json.dumps(s, indent=2, ensure_ascii=False))
            return 0
        if not s["lines"]:
            print("No records yet: they are kept as each stage writes its files.")
            return 0
        cur = None
        for ln in s["lines"]:
            if ln["story"] != cur:
                cur = ln["story"]
                print(f"{cur}:")
            print(f"  - {ln['text']}  [{ln['id']}]")
        return 0
    led = _led(proj)
    if getattr(a, "story", None):
        led = {**led, "key": a.story}
    try:
        if a.cmd == "correct":
            if not a.why.strip():
                sys.exit("Say what the correction is, in the person's words: --why \"...\"")
            r = None
            for ref in a.ref:
                r = correct(proj, led, ref, a.why)
                print(f"Reopened {describe(r['target'])}; correction kept as {r['note']['id']}.")
                print("To redo, because they were built on it: " + ("; ".join(describe(m) for m in r["marked"]) or "nothing else."))
        elif a.cmd == "discard":
            out = discard(proj, led, a.ref, a.why)
            print("Discarded: " + ("; ".join(describe(e) for e in out) or "nothing (already discarded or not found)."))
        elif a.cmd == "replace":
            o = replace(proj, led, a.old, a.new)
            print(f"{describe(o)} is replaced by {o['replaced_by']['id']}.")
        elif a.cmd == "link":
            e = link(proj, led, a.path, a.sources)
            print(f"{describe(e)} is built from {len(e['built_from'])} record(s).")
        elif a.cmd == "settle":
            out = settle(proj, led, None if a.ref else led.get("stage"), a.ref or None)
            print(f"Settled {len(out)} record(s).")
        elif a.cmd == "questions":
            qs = questions(proj)
            if not qs:
                print("No questions: every merge was settled by its rule.")
            for q in qs:
                print(f"- {q['id']} ({q.get('type')}): {q['conflict'].get('why')}. Pick: qz records resolve {q['id']} ours|theirs")
        elif a.cmd == "resolve":
            for s in stories(proj):
                es = load(proj, s)
                e = es.get(a.id)
                if e and e.get("conflict"):
                    pick = e["conflict"][a.side]
                    if pick is None:
                        es.pop(a.id)
                    else:
                        es[a.id] = pick
                    save(proj, s, es)
                    print(f"Resolved {a.id}: kept {a.side}.")
                    return 0
            sys.exit(f"No open question {a.id}.")
    except (KeyError, ValueError) as e:
        sys.exit(str(e.args[0]) if e.args else str(e))
    return 0


if __name__ == "__main__":
    sys.exit(main())
