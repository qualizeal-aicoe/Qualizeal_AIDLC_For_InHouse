"""Team decisions across branches: what teammates' open branches change, a team view of the decisions every repository
keeps, and the records of two branches merged entry by entry.

1. Overlaps. Right after an agent edits a file, the functions it changed are compared with the functions teammates'
   open branches change (the remote-tracking branches git already holds; `git fetch` brings new ones). The Studio says
   which branch, whose it is, and whether the two clash line by line: git merge-file decides, on copies in a
   temporary folder, never in the working tree.
2. The team view. Each repository's live decisions and team rules, on one branch (qz/team by default) that nobody
   checks out. It is written with git plumbing only (hash-object, mktree, commit-tree, update-ref), so HEAD, the index
   and the working tree are never touched, and it travels through GitHub like any other branch: pushing it is the
   person's step. A decision can say `reuses: <repo>/<id>`, and the view counts how often each one is reused.
3. Reconciling records. Two branches' .qz/records/<story>.jsonl merge entry by entry, each by a rule for its type:
   constraints add up, a correction wins, a decision is worked out again when something it rests on changed, the
   later finding wins, progress notes stay on their own branch, and anything else waits for a person
   (`qz records questions`). `qz team setup` installs this as git's merge driver for those files.

  qz team setup [--yes]                       the merge driver in this clone (.gitattributes and .git/config)
  qz team overlaps [<path>...] [--json]       which open branches change the functions you changed
  qz team publish                             write this repository's decisions and team rules into the team view
  qz team fetch                               get the team view from the remote (git fetch)
  qz team view [--json] [--out team.html]     the decisions of every repository in the team view
  qz team reconcile <base> <ours> <theirs>    the entry-by-entry merge of three versions of a records file
No server, no account: files and git only. Standard library only."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .util import PLUGIN_ROOT, identity, now, project_config, project_dir, qz_dir, read_json, write_json

BASE_NAMES = {"main", "master", "develop", "trunk", "HEAD"}
TEAM_BRANCH = "qz/team"
MAX_BRANCHES = 30
TIME_BOX_S = 3.0


def _git(proj: Path, *args: str, input: str | bytes | None = None, timeout: float = 15.0, env: dict | None = None) -> tuple[int, str]:
    try:
        r = subprocess.run(["git", *args], cwd=str(proj), input=input.encode() if isinstance(input, str) else input, capture_output=True,
                           timeout=timeout, env={**os.environ, **(env or {})})
        return r.returncode, r.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def _ok(proj: Path, *args: str, **kw) -> str:
    rc, out = _git(proj, *args, **kw)
    return out.strip() if rc == 0 else ""


def is_repo(proj: Path) -> bool:
    return _ok(proj, "rev-parse", "--is-inside-work-tree") == "true"


# ---------------------------------------------------------------------- 1. overlaps
def _hunks(diff: str) -> list[tuple[int, int]]:
    """New-side line ranges of a unified diff with no context (-U0). A pure deletion is the line it sits after."""
    out = []
    for m in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", diff, re.M):
        start, count = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
        out.append((max(start, 1), max(start, 1) + max(count, 1) - 1))
    return out


def functions(rel: str, text: str, ranges: list[tuple[int, int]]) -> set[str] | None:
    """The innermost functions or methods the ranges touch; None when the parser does not read this language."""
    try:
        from .graph import extract
        if Path(rel).suffix.lower() not in extract.LANGS:
            return None
        syms = extract.extract(rel, text)["symbols"]
    except Exception:
        return None
    out = set()
    for a, b in ranges:
        for line in range(a, b + 1):
            inside = [s for s in syms if s["line"] <= line <= s["end"]]
            if inside:
                best = min(inside, key=lambda s: (s["end"] - s["line"], s["kind"] == "class"))
                out.add(best["qual"])
            else:
                out.add("(module level)")
    return out


def _cache_path(proj: Path) -> Path:
    d = qz_dir(proj) / "team"
    d.mkdir(parents=True, exist_ok=True)
    gi = d / ".gitignore"
    if not gi.exists():
        gi.write_text("*\n", encoding="utf-8")
    return d / "cache.json"


def branches(proj: Path) -> list[dict]:
    """Teammates' open branches: remote-tracking branches that are not the base, not this branch's own upstream and
    not already merged into HEAD. Newest first, at most MAX_BRANCHES."""
    up = _ok(proj, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    head = _ok(proj, "rev-parse", "HEAD")
    out = []
    fmt = "%(refname)%09%(objectname)%09%(authorname)%09%(committerdate:unix)"
    for line in _ok(proj, "for-each-ref", "--sort=-committerdate", f"--format={fmt}", "refs/remotes").splitlines():
        parts = line.split("\t")
        if len(parts) != 4:
            continue
        ref, sha, author, ts = parts
        short = ref[len("refs/remotes/"):]
        name = short.split("/", 1)[1] if "/" in short else short
        if name in BASE_NAMES or name == TEAM_BRANCH or short == up or sha == head:
            continue
        out.append({"ref": ref, "branch": short, "sha": sha, "author": author, "ts": int(ts or 0)})
        if len(out) >= MAX_BRANCHES:
            break
    return out


def _branch_info(proj: Path, b: dict, head: str, cache: dict) -> dict:
    key = f"{b['sha']}|{head}"
    if key in cache:
        return cache[key]
    mb = _ok(proj, "merge-base", "HEAD", b["sha"])
    files = _ok(proj, "diff", "--name-only", f"{mb}", b["sha"]).splitlines() if mb else []
    info = {"mb": mb, "files": files, "merged": mb == b["sha"]}
    cache[key] = info
    return info


def _clash(proj: Path, rel: str, base_sha: str, theirs_sha: str) -> bool | None:
    """Would git merge our working copy of rel with theirs without a conflict? Decided on copies, never in place."""
    rc_b, base = _git(proj, "show", f"{base_sha}:{rel}")
    rc_t, theirs = _git(proj, "show", f"{theirs_sha}:{rel}")
    if rc_t != 0:
        return True                                     # they deleted or moved the file we changed
    try:
        ours = (Path(proj) / rel).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    with tempfile.TemporaryDirectory(prefix="qz-team-") as d:
        paths = []
        for name, body in (("ours", ours), ("base", base if rc_b == 0 else ""), ("theirs", theirs)):
            p = Path(d) / name
            p.write_text(body, encoding="utf-8")
            paths.append(str(p))
        rc, _ = _git(proj, "merge-file", "-p", "--quiet", *paths)
    return None if rc < 0 else rc > 0


def overlaps(proj: Path, rel: str) -> list[dict]:
    """Open branches that change the same functions of rel as the working copy does, each with whether they clash."""
    if not is_repo(proj):
        return []
    open_branches = branches(proj)
    if not open_branches:
        return []
    tracked = _git(proj, "ls-files", "--error-unmatch", rel)[0] == 0
    try:
        text = (Path(proj) / rel).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    if tracked:
        ours = functions(rel, text, _hunks(_ok(proj, "diff", "-U0", "HEAD", "--", rel)))
        if ours is not None and not ours:
            return []
    else:
        ours = functions(rel, text, [(1, max(1, text.count("\n") + 1))])
    head = _ok(proj, "rev-parse", "HEAD")
    cpath = _cache_path(proj)
    cache = read_json(cpath, {}) or {}
    size = len(cache)
    t0, out = time.time(), []
    for b in open_branches:
        if time.time() - t0 > TIME_BOX_S:
            break
        info = _branch_info(proj, b, head, cache)
        if info["merged"] or rel not in info["files"]:
            continue
        _, their_text = _git(proj, "show", f"{b['sha']}:{rel}")
        theirs = functions(rel, their_text, _hunks(_ok(proj, "diff", "-U0", info["mb"], b["sha"], "--", rel))) if their_text else set()
        if ours is None or theirs is None:
            common = ["the file"]
        else:
            common = sorted(ours & theirs)
        if not common:
            continue
        out.append({"branch": b["branch"], "author": b["author"], "ts": b["ts"], "functions": common,
                    "clash": _clash(proj, rel, info["mb"], b["sha"]) if info["mb"] else None})
    if len(cache) != size:
        write_json(cpath, dict(list(cache.items())[-200:]) if len(cache) > 400 else cache)
    return out


def _ago(ts: int) -> str:
    s = max(0, int(time.time()) - int(ts or 0))
    m = max(1, s // 60)
    return f"{s // 86400} days ago" if s >= 172800 else f"{s // 3600} hours ago" if s >= 7200 else ("1 minute ago" if m == 1 else f"{m} minutes ago")


def after_edit(proj: Path, led: dict, path: str) -> str | None:
    """For the PostToolUse hook: one line when an open branch also changes the function just edited."""
    from .names import tag
    from .records import rel_path
    rel = rel_path(proj, path)
    if not rel or (project_config(proj).get("team") or {}).get("overlaps") is False:
        return None
    hits = overlaps(proj, rel)
    seen = led.setdefault("team_seen", [])
    new = []
    for h in hits:
        k = f"{h['branch']}|{rel}|{','.join(h['functions'])}"
        if k not in seen:
            seen.append(k)
            new.append(h)
    led["team_seen"] = seen[-100:]
    if not new:
        return None
    lines = []
    for h in new[:3]:
        fn = ", ".join(f"`{f}`" for f in h["functions"][:4]) if h["functions"] != ["the file"] else "this file"
        verdict = ("They clash: git cannot merge the two line by line, so agree the change with them before going further."
                   if h["clash"] else "They merge line by line; check the two changes agree." if h["clash"] is False else "")
        lines.append(f"{tag('qz-team')} {rel}: {fn} also changes on {h['author']}'s open branch {h['branch']} "
                     f"(last commit {_ago(h['ts'])}). {verdict}".strip())
    return "\n".join(lines)


# ---------------------------------------------------------------------- 2. the team view
def _cfg(proj: Path) -> dict:
    c = dict(project_config(proj).get("team") or {})
    remotes = _ok(proj, "remote").split()
    c.setdefault("remote", "origin" if "origin" in remotes else (remotes[0] if remotes else ""))
    c.setdefault("branch", TEAM_BRANCH)
    if not c.get("repo"):
        url = _ok(proj, "remote", "get-url", c["remote"]) if c["remote"] else ""
        name = re.sub(r"\.git$", "", url.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1]) if url else Path(proj).resolve().name
        c["repo"] = re.sub(r"[^A-Za-z0-9._-]+", "-", name) or "repo"
    return c


def _blob(proj: Path, data: str) -> str:
    return _ok(proj, "hash-object", "-w", "--stdin", input=data)


def _tree(proj: Path, entries: list[tuple[str, str, str, str]]) -> str:
    """entries: (mode, type, sha, name). Sorted the way git sorts tree entries."""
    body = "".join(f"{m} {t} {s}\t{n}\n" for m, t, s, n in sorted(entries, key=lambda e: e[3] + ("/" if e[1] == "tree" else "")))
    return _ok(proj, "mktree", input=body)


def _ls(proj: Path, treeish: str) -> list[tuple[str, str, str, str]]:
    out = []
    for line in _ok(proj, "ls-tree", treeish).splitlines():
        meta, _, name = line.partition("\t")
        parts = meta.split()
        if len(parts) == 3:
            out.append((parts[0], parts[1], parts[2], name))
    return out


def _tip(proj: Path, ref: str) -> str:
    return _ok(proj, "rev-parse", "--verify", "--quiet", ref + "^{commit}")


def _base_tips(proj: Path, c: dict) -> tuple[str, str]:
    local = _tip(proj, f"refs/heads/{c['branch']}")
    remote = _tip(proj, f"refs/remotes/{c['remote']}/{c['branch']}") if c["remote"] else ""
    return local, remote


def _ancestor(proj: Path, a: str, b: str) -> bool:
    return _git(proj, "merge-base", "--is-ancestor", a, b)[0] == 0


README = """# Team view

Written by the QualiZeal AI-DLC Studio (`qz team publish`) with git plumbing: nobody checks this branch out. Each
folder under repos/ is one repository's live decisions and team rules, as published from it. `qz team view` reads
them; a decision that says `reuses: <repo>/<id>` counts as a reuse of that decision.
"""


def publish(proj: Path) -> dict:
    """Write this repository's live decisions and team rules into the team view branch. Never touches HEAD, the index
    or the working tree; does not push."""
    from . import decisions, learn
    if not is_repo(proj):
        raise ValueError("Not a git repository: the team view lives on a branch.")
    c = _cfg(proj)
    if c["remote"] and c["remote"] != "origin" and c.get("shared") is not True:
        raise ValueError(f"The team view would go to the shared remote '{c['remote']}', where other repositories read it. Set "
                         "\"team\": {\"shared\": true} in .qz/config.json (a person confirms that change) once everyone on those "
                         "repositories may read this repository's decisions. Never share one across clients.")
    ds = decisions.live(decisions.load(proj))
    team_rules = [r for r in learn.kept(proj) if r.get("scope") == "team"]
    local, remote = _base_tips(proj, c)
    if local and remote and local != remote:
        if _ancestor(proj, remote, local):
            base, parents = local, [local]
        elif _ancestor(proj, local, remote):
            base, parents = remote, [remote]
        else:
            base, parents = remote, [local, remote]       # both moved: start from the team's, keep ours as a parent
    else:
        base = local or remote
        parents = [base] if base else []
    others = [e for e in _ls(proj, f"{base}:repos")] if base else []
    others = [e for e in others if e[3] != c["repo"]]
    dec_entries = []
    index = {"repo": c["repo"], "published": now(), "by": identity(proj)["name"], "decisions": [], "rules": []}
    for d in ds:
        text = (Path(proj) / d.path).read_text(encoding="utf-8")
        dec_entries.append(("100644", "blob", _blob(proj, text), f"{d.id}.md"))
        meta, _ = decisions._front(text)
        reuses = [str(x) for x in decisions._list(meta.get("reuses"))]
        index["decisions"].append({"id": d.id, "title": d.title, "author": d.author, "date": d.date, "touches": d.touches, "reuses": reuses})
    index["rules"] = [{k: r.get(k) for k in ("id", "text", "scope", "kept_by", "kept_at", "check")} for r in team_rules]
    dec_tree = _tree(proj, dec_entries) if dec_entries else ""
    if base and len(parents) == 1:                        # unchanged apart from the time: nothing to publish
        try:
            prev = json.loads(_ok(proj, "show", f"{base}:repos/{c['repo']}/index.json") or "null")
        except json.JSONDecodeError:
            prev = None
        if prev and {**prev, "published": "", "by": ""} == {**index, "published": "", "by": ""} \
                and _ok(proj, "rev-parse", f"{base}:repos/{c['repo']}/decisions") == dec_tree:
            return {"changed": False, "branch": c["branch"], "repo": c["repo"], "decisions": len(ds), "rules": len(team_rules), "commit": base}
    mine = [("100644", "blob", _blob(proj, json.dumps(index, indent=2, ensure_ascii=False) + "\n"), "index.json"),
            ("100644", "blob", _blob(proj, "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in team_rules)), "rules.jsonl")]
    if dec_tree:
        mine.append(("040000", "tree", dec_tree, "decisions"))
    repos = _tree(proj, others + [("040000", "tree", _tree(proj, mine), c["repo"])])
    root = _tree(proj, [("100644", "blob", _blob(proj, README), "README.md"), ("040000", "tree", repos, "repos")])
    who = identity(proj)
    env = {"GIT_AUTHOR_NAME": who["name"], "GIT_AUTHOR_EMAIL": who["email"], "GIT_COMMITTER_NAME": who["name"], "GIT_COMMITTER_EMAIL": who["email"]}
    args = ["commit-tree", root]
    for p in parents:
        args += ["-p", p]
    args += ["-m", f"qz team: {c['repo']} publishes {len(ds)} decision(s) and {len(team_rules)} team rule(s)"]
    commit = _ok(proj, *args, env=env)
    if not commit:
        raise ValueError("git could not write the team view commit.")
    rc, _ = _git(proj, "update-ref", f"refs/heads/{c['branch']}", commit, local or "0" * 40)
    if rc != 0:
        raise ValueError("The team view branch moved while publishing; run it again.")
    return {"changed": True, "branch": c["branch"], "repo": c["repo"], "decisions": len(ds), "rules": len(team_rules), "commit": commit,
            "push": f"git push {c['remote']} {c['branch']}" if c["remote"] else ""}


def fetch(proj: Path) -> bool:
    c = _cfg(proj)
    if not c["remote"]:
        return False
    rc, _ = _git(proj, "fetch", "--quiet", c["remote"], f"+refs/heads/{c['branch']}:refs/remotes/{c['remote']}/{c['branch']}", timeout=60)
    return rc == 0


def read_view(proj: Path) -> dict:
    """Every repository in the team view (local branch and the remote's, the newer publication of each repository)."""
    c = _cfg(proj)
    local, remote = _base_tips(proj, c)
    repos: dict[str, dict] = {}
    for tip in [t for t in (remote, local) if t]:
        for mode, typ, sha, name in _ls(proj, f"{tip}:repos"):
            if typ != "tree":
                continue
            try:
                idx = json.loads(_ok(proj, "show", f"{tip}:repos/{name}/index.json"))
            except json.JSONDecodeError:
                continue
            if name not in repos or idx.get("published", "") > repos[name].get("published", ""):
                repos[name] = idx
    used: dict[str, list[str]] = {}
    for name, idx in repos.items():
        for d in idx.get("decisions", []):
            for r in d.get("reuses") or []:
                used.setdefault(r.strip().lower(), []).append(f"{name}/{d['id']}")
    for name, idx in repos.items():
        for d in idx.get("decisions", []):
            d["reused_by"] = used.get(f"{name}/{d['id']}".lower(), [])
    return {"branch": c["branch"], "this_repo": c["repo"], "repos": dict(sorted(repos.items()))}


def rules(proj: Path) -> list[dict]:
    """Team rules other repositories published, for the rules in force."""
    try:
        v = read_view(proj)
    except Exception:
        return []
    out = []
    for name, idx in v["repos"].items():
        if name == v["this_repo"]:
            continue
        for r in idx.get("rules", []):
            out.append({**r, "status": "kept", "repo": name})
    return out


def view_html(v: dict) -> str:
    from .brand import esc, page
    parts = []
    for name, idx in v["repos"].items():
        rows = "".join(f"<tr><td><b>{esc(d['title'])}</b><br><span class='s'>{esc(d['id'])}</span></td><td>{esc(d.get('author'))}</td>"
                       f"<td>{esc(d.get('date'))}</td><td>{esc(', '.join(d.get('reused_by') or []) or '—')}</td></tr>" for d in idx.get("decisions", []))
        rl = "".join(f"<li>{esc(r['text'])} <span class='s'>({esc(r['id'])}, kept by {esc(r.get('kept_by'))})</span></li>" for r in idx.get("rules", []))
        parts.append(f"<section><h2>{esc(name)}</h2><p class='s'>published {esc(str(idx.get('published', ''))[:16].replace('T', ' '))} by {esc(idx.get('by'))}</p>"
                     f"<table><tr><th>Decision</th><th>By</th><th>Date</th><th>Reused by</th></tr>{rows or '<tr><td colspan=4>No live decisions.</td></tr>'}</table>"
                     + (f"<h3>Team rules</h3><ul>{rl}</ul>" if rl else "") + "</section>")
    return page("Team view", f"branch {esc(v['branch'])}", "".join(parts) or "<p>The team view is empty: run qz team publish.</p>",
                "read from git; nothing here was written by a model")


# ---------------------------------------------------------------------- 3. reconciling records
def _later(a: dict, b: dict) -> dict:
    return a if str(a.get("ts", "")) >= str(b.get("ts", "")) else b


def _corrected(e: dict, merged: dict) -> bool:
    """This version of an entry carries a correction that the merge keeps."""
    c = str(e.get("cause") or (e.get("replaced_by") or {}).get("id") or "")
    return bool(c) and (merged.get(c) or {}).get("type") == "correction"


def reconcile(base: dict, ours: dict, theirs: dict) -> tuple[dict, list[dict]]:
    """Merge three versions of one story's records, entry by entry. Returns (merged, questions). A question is kept
    in the merged records as an entry with a conflict, so nothing is lost while it waits for a person."""
    out, side, pending = {}, {}, []
    for i in sorted(set(base) | set(ours) | set(theirs)):
        b, o, t = base.get(i), ours.get(i), theirs.get(i)
        typ = (o or t or b or {}).get("type")
        if typ == "progress":                         # progress notes stay on the branch that wrote them
            if o is not None:
                out[i], side[i] = o, "ours"
            continue
        if o == t:
            if o is not None:
                out[i], side[i] = o, "both"
            continue
        if o == b:
            if t is not None:
                out[i], side[i] = t, "theirs"
            continue
        if t == b:
            if o is not None:
                out[i], side[i] = o, "ours"
            continue
        pending.append((i, b, o, t, typ))
    questions = []
    for i, b, o, t, typ in pending:                   # both branches changed this entry, differently
        if o is None or t is None:
            why = "one branch removed it and the other changed it"
        elif typ == "constraint":                     # constraints add up: both are kept
            out[i], side[i] = o, "ours"
            j = f"{i}-b"
            out[j], side[j] = {**t, "id": j}, "theirs"
            continue
        elif typ == "finding":                        # the later finding wins
            out[i] = _later(o, t)
            side[i] = "ours" if out[i] is o else "theirs"
            continue
        elif _corrected(o, out) != _corrected(t, out):  # a correction wins
            out[i] = o if _corrected(o, out) else t
            side[i] = "ours" if out[i] is o else "theirs"
            continue
        else:
            why = f"both branches changed this {typ or 'entry'} differently and no rule settles it"
        q = {"id": i, "type": typ or "entry", "conflict": {"why": why, "base": b, "ours": o, "theirs": t}}
        out[i] = {**(o or t or b or {}), **q}
        questions.append(q)
    for i, d in list(out.items()):                    # a decision resting on something that changed is worked out again
        if d.get("type") != "decision" or d.get("status") != "live" or d.get("conflict"):
            continue
        ref = {"ours": ours, "theirs": theirs}.get(side.get(i), base)
        moved = [r for r in d.get("rests_on") or [] if r in out and ref.get(r) != out[r]]
        if moved:
            out[i] = {**d, "status": "revisit", "why": f"what it rests on changed on the other branch ({', '.join(moved)})"}
    return out, questions


def merge_driver(base_file: str, ours_file: str, theirs_file: str, path: str | None = None) -> int:
    """git's merge driver for .qz/records/*.jsonl: writes the merged records over ours_file. Exit 1 leaves the file
    marked conflicted, with the questions inside it for `qz records questions`."""
    from . import records

    def rd(f):
        try:
            return records.parse(Path(f).read_text(encoding="utf-8"))
        except OSError:
            return {}

    merged, questions = reconcile(rd(base_file), rd(ours_file), rd(theirs_file))
    Path(ours_file).write_text(records.dump(merged), encoding="utf-8")
    if questions:
        print(f"qz records: {len(questions)} entr{'y' if len(questions) == 1 else 'ies'} in {path or 'the records'} need a person "
              "(qz records questions)", file=sys.stderr)
        return 1
    return 0


# ---------------------------------------------------------------------- setup
ATTR = ".qz/records/*.jsonl merge=qz-records"


def setup(proj: Path, yes: bool = False) -> list[str]:
    """What the merge driver needs: a .gitattributes line (committed) and the driver in this clone's .git/config."""
    if not is_repo(proj):
        raise ValueError("Not a git repository.")
    plan = []
    ga = Path(proj) / ".gitattributes"
    have = ga.read_text(encoding="utf-8") if ga.is_file() else ""
    if ATTR not in have:
        plan.append(f"add to .gitattributes: {ATTR}")
    script = PLUGIN_ROOT / "scripts" / "qz.py"
    driver = f"\"{sys.executable}\" -I \"{script}\" records merge %O %A %B %P"
    if _ok(proj, "config", "--local", "merge.qz-records.driver") != driver:
        plan.append(f"set in .git/config: merge.qz-records.driver = {driver}")
    if not yes or not plan:
        return plan
    if ATTR not in have:
        ga.write_text(have + ("" if not have or have.endswith("\n") else "\n") + ATTR + "\n", encoding="utf-8")
    _git(proj, "config", "--local", "merge.qz-records.name", "QualiZeal records, entry by entry")
    _git(proj, "config", "--local", "merge.qz-records.driver", driver)
    return plan


# ---------------------------------------------------------------------- command line
def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="qz team", description="Teammates' open branches, the team view, and records merged entry by entry.")
    sp = ap.add_subparsers(dest="cmd", required=True)
    x = sp.add_parser("setup"); x.add_argument("--yes", action="store_true")
    x = sp.add_parser("overlaps"); x.add_argument("paths", nargs="*"); x.add_argument("--json", action="store_true")
    sp.add_parser("publish"); sp.add_parser("fetch")
    x = sp.add_parser("view"); x.add_argument("--json", action="store_true"); x.add_argument("--out")
    x = sp.add_parser("reconcile"); x.add_argument("base"); x.add_argument("ours"); x.add_argument("theirs")
    a = ap.parse_args(argv)
    proj = project_dir()
    try:
        if a.cmd == "setup":
            plan = setup(proj, a.yes)
            if not plan:
                print("Already set: git merges .qz/records/ entry by entry in this clone.")
            elif not a.yes:
                print("This would:\n" + "\n".join(f"- {p}" for p in plan) + "\nRun again with --yes to do it.")
            else:
                print("Done:\n" + "\n".join(f"- {p}" for p in plan) + "\nCommit .gitattributes so teammates get the same merge.")
        elif a.cmd == "overlaps":
            paths = a.paths or _ok(proj, "diff", "--name-only", "HEAD").splitlines()
            res = {p: overlaps(proj, p) for p in paths}
            if a.json:
                print(json.dumps(res, indent=2))
            else:
                any_ = False
                for p, hits in res.items():
                    for h in hits:
                        any_ = True
                        print(f"- {p}: {', '.join(h['functions'])} also on {h['author']}'s {h['branch']} ({_ago(h['ts'])})"
                              + (" · they clash" if h["clash"] else " · no line clash" if h["clash"] is False else ""))
                if not any_:
                    print("No open branch changes the functions you changed (as far as the branches git has fetched show).")
        elif a.cmd == "publish":
            r = publish(proj)
            if not r["changed"]:
                print(f"The team view already has {r['repo']}'s {r['decisions']} decision(s) and {r['rules']} team rule(s).")
            else:
                print(f"Published {r['repo']}: {r['decisions']} decision(s), {r['rules']} team rule(s) on {r['branch']} ({r['commit'][:12]}). "
                      "HEAD, the index and the working tree are unchanged." + (f" To share it: {r['push']}" if r["push"] else ""))
        elif a.cmd == "fetch":
            print("Fetched the team view." if fetch(proj) else "Could not fetch the team view (no remote, or the branch is not there yet).")
        elif a.cmd == "view":
            v = read_view(proj)
            if a.out:
                Path(a.out).write_text(view_html(v), encoding="utf-8")
                print(f"Wrote {a.out}")
            elif a.json:
                print(json.dumps(v, indent=2, ensure_ascii=False))
            else:
                if not v["repos"]:
                    print("The team view is empty: qz team publish puts this repository's decisions there.")
                for name, idx in v["repos"].items():
                    print(f"{name} ({len(idx.get('decisions', []))} decisions, {len(idx.get('rules', []))} team rules):")
                    for d in idx.get("decisions", []):
                        print(f"  - {d['title']} ({d['id']}, {d.get('author')})" + (f" · reused by {', '.join(d['reused_by'])}" if d.get("reused_by") else ""))
        else:
            from . import records

            def rd(f):
                return records.parse(Path(f).read_text(encoding="utf-8"))
            merged, qs = reconcile(rd(a.base), rd(a.ours), rd(a.theirs))
            sys.stdout.write(records.dump(merged))
            return 1 if qs else 0
    except ValueError as e:
        sys.exit(str(e))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
