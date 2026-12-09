"""Proof of what was reviewed. When a person approves a gate (`qz gate approve`), the Studio records a receipt: the
commit the work stood on, and the SHA-256 of each file the approval covers, which is each file that changed since the
run began, committed or not, outside .qz/ (a deleted file is recorded as deleted). The receipt goes to the audit
chain on this machine and to docs/reviews/receipts.jsonl, which is committed with the work, so a teammate or CI can
check it too. `qz attest` takes a commit and says, for each file it changed, whether the bytes that landed are bytes
a receipt approved.

  qz attest [COMMIT] [--base REV] [--json] [--gate]      COMMIT defaults to HEAD, REV to its first parent

Each file is APPROVED (a receipt holds exactly these bytes, or this deletion), CHANGED AFTER APPROVAL (receipts name
the file with other bytes), NOT REVIEWED (no receipt names it) or UNTRUSTED (only a receipt that was altered names
it). Integrity comes from the bytes alone. Authenticity does not: the audit chain shows an edit, a deletion or a
reorder of one of its lines, and a committed receipt carries its own digest, so an edit that does not recompute it
is refused, but neither shows who wrote a line. Who approved is the git identity recorded at the approval, and who
committed a receipt is in git's history. A broken chain, or an altered committed receipt, fails the attestation."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from . import audit
from .util import git, project_dir

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
LIMIT = 5000                      # files in one receipt; more are counted, not listed
RECEIPTS = "docs/reviews/receipts.jsonl"


def _ours(path: str) -> bool:
    return bool(path) and not path.startswith(".qz/") and path != RECEIPTS


def _top(proj: Path) -> Path:
    """The repository's top folder: git names every path from there."""
    return Path(git(proj, "rev-parse", "--show-toplevel") or proj)


def _digest(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def _lines(out: str) -> list[str]:
    return [x.strip() for x in out.splitlines() if x.strip()]


def _sha(data: bytes | None) -> str | None:
    return hashlib.sha256(data).hexdigest() if data is not None else None


def fingerprint(files: dict[str, str | None]) -> str:
    return hashlib.sha256("".join(f"{p}\0{s or '-'}\n" for p, s in sorted(files.items())).encode("utf-8")).hexdigest()


def as_stored(top: Path, paths: list[str]) -> dict[str, bytes]:
    """Each file's bytes as `git add` would store them. Git can keep LF in the repository and write CRLF to the work
    tree (core.autocrlf, as Git for Windows sets it, or .gitattributes), so a receipt hashes the stored form: an
    approval made on any machine then matches the commit on every machine. If git cannot say, the bytes on disk."""
    raw = {p: (top / p).read_bytes() for p in paths}
    if not paths:
        return raw
    try:
        h = subprocess.run(["git", "hash-object", "-w", "--stdin-paths"], cwd=str(top), input="\n".join(paths) + "\n",
                           capture_output=True, text=True, encoding="utf-8", timeout=120)
        oids = h.stdout.split() if h.returncode == 0 else []
        if len(oids) != len(paths):
            return raw
        c = subprocess.run(["git", "cat-file", "--batch"], cwd=str(top), input=("\n".join(oids) + "\n").encode("ascii"),
                           capture_output=True, timeout=120)
        if c.returncode != 0:
            return raw
        out, buf, i = {}, c.stdout, 0
        for p in paths:                                                # each: "<oid> blob <size>\n<bytes>\n"
            nl = buf.index(b"\n", i)
            head = buf[i:nl].split()
            if len(head) != 3 or head[1] != b"blob":
                return raw
            size = int(head[2])
            out[p] = buf[nl + 1:nl + 1 + size]
            i = nl + 2 + size
        return out
    except (OSError, subprocess.SubprocessError, ValueError):
        return raw


def covered(proj: Path, base: str = "") -> dict[str, str | None]:
    """The files an approval covers: each changed since BASE (or every file, with no base), committed or not, hashed as
    git stores it."""
    top = _top(proj)
    changed = _lines(git(top, "diff", "--name-only", base, timeout=60)) if base else _lines(git(top, "ls-files", timeout=60))
    changed += _lines(git(top, "ls-files", "--others", "--exclude-standard", timeout=60))
    paths = sorted({p for p in changed if _ours(p)})
    stored = as_stored(top, [p for p in paths if (top / p).is_file()])
    return {p: _sha(stored[p]) if p in stored else None for p in paths}


def receipt(proj: Path, led: dict, gate: str, by: str) -> dict:
    """Record what this approval covers: in the audit chain beside the approval itself, and in the receipts file that
    is committed with the work."""
    files = covered(proj, led.get("base") or "")
    listed = dict(sorted(files.items())[:LIMIT])
    body = {"run": led.get("run_id"), "gate": gate, "by": by, "commit": git(proj, "rev-parse", "HEAD"), "base": led.get("base") or "",
            "files": listed, "count": len(files), "fingerprint": fingerprint(listed)}
    rec = audit.append(proj, "REVIEW_RECEIPT", **body)
    kept = None
    if git(proj, "rev-parse", "--show-toplevel"):
        line = {"seq": rec["seq"], "ts": rec["ts"], **body}
        f = _top(proj) / RECEIPTS
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps({**line, "digest": _digest(line)}, ensure_ascii=False) + "\n")
        kept = RECEIPTS
    return {"seq": rec["seq"], "files": len(files), "listed": len(listed), "fingerprint": body["fingerprint"], "kept": kept}


def receipts(proj: Path, commit: str | None = None) -> dict:
    """The receipts on this machine's audit chain, and those committed by COMMIT, each committed one checked against
    its own digest."""
    intact, chain = audit.verify(proj)
    f = audit.chain_file(proj)
    local, committed, altered = [], [], []
    for line in f.read_text(encoding="utf-8").splitlines() if f.exists() else []:
        if '"REVIEW_RECEIPT"' in line:
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("event") == "REVIEW_RECEIPT" and isinstance(rec.get("files"), dict):
                local.append(rec)
    blob = _blob(_top(proj), commit, RECEIPTS) if commit else None
    for n, line in enumerate((blob or b"").decode("utf-8", "replace").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            altered.append({"line": n, "files": {}})
            continue
        body = {k: v for k, v in rec.items() if k != "digest"} if isinstance(rec, dict) else {}
        ok = isinstance(rec, dict) and rec.get("digest") == _digest(body) and isinstance(rec.get("files"), dict)
        (committed if ok else altered).append({**(rec if isinstance(rec, dict) else {}), "line": n})
    return {"intact": intact, "chain": chain, "local": local, "committed": committed, "altered": altered}


def _blob(proj: Path, commit: str, path: str) -> bytes | None:
    r = subprocess.run(["git", "cat-file", "blob", f"{commit}:{path}"], cwd=str(proj), capture_output=True, timeout=60)
    return r.stdout if r.returncode == 0 else None


def landed(proj: Path, commit: str = "HEAD", base: str | None = None) -> tuple[str, str, dict[str, str | None]]:
    """What a commit changed, and the SHA-256 of each file as it landed (None: deleted)."""
    sha = git(proj, "rev-parse", "--verify", f"{commit}^{{commit}}")
    if not sha:
        raise ValueError(f"no commit {commit!r} in this repository")
    if base is None:
        base = git(proj, "rev-parse", "--verify", f"{sha}^1") or EMPTY_TREE
    elif not git(proj, "rev-parse", "--verify", f"{base}^{{tree}}"):
        raise ValueError(f"no commit {base!r} in this repository")
    paths = [p for p in _lines(git(proj, "diff", "--name-only", "--no-renames", base, sha, timeout=60)) if _ours(p)]
    return sha, base, {p: _sha(_blob(proj, sha, p)) for p in paths}


def attest(proj: Path, commit: str = "HEAD", base: str | None = None) -> dict:
    top = _top(proj)
    sha, base, files = landed(top, commit, base)
    r = receipts(proj, sha)
    trusted = ([{**x, "source": "audit chain"} for x in r["local"]] if r["intact"] else []) + [{**x, "source": "repository"} for x in r["committed"]]
    distrusted = ([] if r["intact"] else r["local"]) + r["altered"]
    rows = []
    for path, now_sha in sorted(files.items()):
        named = [x for x in trusted if path in x["files"]]
        match = [x for x in named if x["files"][path] == now_sha]
        doubt = [x for x in distrusted if path in (x.get("files") or {})]
        x = (match or named or doubt or [None])[-1]
        status = "approved" if match else "changed after approval" if named else "untrusted" if doubt else "not reviewed"
        rows.append({"path": path, "sha256": now_sha, "status": status, "gate": x and x.get("gate"), "by": x and x.get("by"),
                     "when": x and x.get("ts"), "receipt": x and x.get("seq"), "source": x and x.get("source"),
                     "approved_sha256": x and (x.get("files") or {}).get(path)})
    ok = bool(rows) and r["intact"] and not r["altered"] and all(x["status"] == "approved" for x in rows)
    basis = ("receipts from this machine's audit chain (.qz/audit, which git does not track), which shows an edit, a deletion or a "
             f"reorder of a line, and from {RECEIPTS} as committed, where a line edited without its digest is refused. Neither shows "
             "who wrote a line: who approved is the git identity recorded at the approval, and who committed a receipt is in git's history")
    approved = sum(x["status"] == "approved" for x in rows)
    verdict = ("NO FILE CHANGED" if not rows else "NOT TRUSTED: THE AUDIT CHAIN IS BROKEN" if not r["intact"]
               else "NOT TRUSTED: A COMMITTED RECEIPT WAS ALTERED" if r["altered"] else f"{approved} OF {len(rows)} FILES APPROVED AS THEY LANDED")
    return {"commit": sha, "base": base, "ok": ok, "chain": r["chain"], "chain_intact": r["intact"],
            "receipts": {"audit chain": len(r["local"]), "repository": len(r["committed"]), "altered": len(r["altered"])},
            "files": rows, "basis": basis, "verdict": verdict}


def markdown(x: dict) -> str:
    n = x["receipts"]
    out = [f"# Attest {x['commit'][:12]}: {x['verdict']}", "", f"Against {x['base'][:12]}. Audit chain: {x['chain']}. Receipts: "
           f"{n['audit chain']} on this machine, {n['repository']} committed" + (f", {n['altered']} altered" if n["altered"] else "") + ".", ""]
    if x["files"]:
        out += ["| File | Result | Approved at | By | When | From |", "|---|---|---|---|---|---|"]
        out += [f"| {r['path']} | {r['status'].upper()} | {r['gate'] or '-'} | {r['by'] or '-'} | {r['when'] or '-'} | {r['source'] or '-'} |"
                for r in x["files"]]
    out += ["", f"What this rests on: {x['basis']}."]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="qz attest", description=__doc__.split("\n\n")[0])
    ap.add_argument("commit", nargs="?", default="HEAD")
    ap.add_argument("--base", help="compare with this commit instead of COMMIT's first parent")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--gate", action="store_true", help="exit 1 unless every file the commit changed is approved as it landed")
    a = ap.parse_args(argv)
    try:
        x = attest(project_dir(), a.commit, a.base)
    except ValueError as e:
        print(f"Not attested: {e}", file=sys.stderr)
        return 2
    print(json.dumps(x, indent=2) if a.json else markdown(x), end="\n" if a.json else "")
    return 1 if a.gate and not x["ok"] else 0


if __name__ == "__main__":
    sys.exit(main())

