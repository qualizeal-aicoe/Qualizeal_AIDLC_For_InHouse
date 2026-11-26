"""AWS AI-DLC's engine, kept current. The Studio pins the release its workspaces run (policy/qz-aidlc-pin.json): the
version, its date, the SHA-256 of the release's checksum list and of its two installers, each as the release's own
checksums.txt lists them.

`qz aidlc engine install` installs exactly that release with AWS's own installer (install.sh, or install.ps1 on
Windows), which the Studio first checks against the pinned SHA-256 and which checks every file it downloads against
the release's checksums (and its signed attestation, where the GitHub CLI can verify it). AWS's `aidlc config
--harness claude` then sets the workspace up, and the QualiZeal guardrails are put back on top: the QZ lines in
aidlc/spaces/*/memory/org.md and the QualiZeal names of AWS's agents. It runs downloaded code, so the guard asks the
person first. The Studio's own copy of the engine (workspace-kit, older) is what `qz aidlc setup` lays out with no
network; `status` says when a workspace runs it.

`qz aidlc engine check` lists AWS's release tags (git ls-remote), takes the newest stable release, and when it is
newer than the pin reads its notes (the CHANGELOG at that tag): the compatibility line, the scripts it breaks, and
each change that touches what the Studio builds on (Claude Code, the /aidlc command, AI-DLC's state and memory
files, its hooks and doctor, the plans and harnesses). A weekly CI job runs it. An upgrade is one reviewed change:
`qz aidlc engine upgrade <version> --from DIR` rewrites the pin from that release's own files, after checking each
against the release's checksum list.

  qz aidlc engine status [FOLDER] [--json]
  qz aidlc engine check [--tags FILE] [--notes FILE] [--json] [--gate]
  qz aidlc engine install [FOLDER] [--from DIR] [--harness claude|kiro|kiro-v2|codex|cursor|opencode|copilot]
  qz aidlc engine upgrade <version> --from DIR
  qz aidlc engine guardrails [FOLDER]"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from .util import PLUGIN_ROOT, now, read_json, studio_home, write_json

PIN = PLUGIN_ROOT / "policy" / "qz-aidlc-pin.json"
REPO = "https://github.com/awslabs/aidlc-workflows"
STABLE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
TOUCH = re.compile(r"Claude Code|/aidlc\b|aidlc config|aidlc update|--harness|aidlc-state|state file|org\.md|team\.md|project\.md|memory|"
                   r"\bhooks?\b|settings\.json|aidlc doctor|Guard Policy|\b(express|bugfix|feature|enterprise|mvp|poc|refactor|infra|"
                   r"security-patch|workshop|classic)\b plan|plan question|harness", re.I)
HARNESSES = ("claude", "kiro", "kiro-v2", "codex", "cursor", "opencode", "copilot")   # AWS's `aidlc config --harness` names
QZ_BLOCK = re.compile(r"^<!-- QualiZeal[^\n]*-->\n(?:- \*\*QZ [^\n]*\n)+", re.M)


def pin() -> dict:
    return read_json(PIN, {}) or {}


def _v(tag: str) -> tuple[int, int, int] | None:
    m = STABLE.match(tag.strip())
    return tuple(int(x) for x in m.groups()) if m else None


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def listed(checksums: str) -> dict[str, str]:
    """The release's checksums.txt: file name -> SHA-256."""
    return {name.strip(): h for h, name in (ln.split(None, 1) for ln in checksums.splitlines() if re.match(r"^[0-9a-f]{64}\s+\S", ln))}


# ---------------------------------------------------------------- the workspace's engine

def installed(folder: Path) -> dict:
    """What engine a workspace runs: the version AWS's tooling stamped, and from where."""
    folder = Path(folder)
    stamp = read_json(folder / ".claude" / "tools" / "data" / "aidlc-stamp.json", {}) or {}
    v = stamp.get("frameworkVersion")
    kit = (read_json(studio_home() / "workspace-kit" / ".claude" / "tools" / "data" / "aidlc-stamp.json", {}) or {}).get("frameworkVersion")
    cli = shutil.which("aidlc")
    return {"version": v, "copy": bool(v) and v == kit and not (folder / ".aidlc").exists(), "cli": cli, "kit_copy": kit}


def status(folder: Path) -> dict:
    p, e = pin(), installed(folder)
    if not e["version"]:
        state = "no AWS AI-DLC engine in this folder"
    elif e["version"] == p.get("version"):
        state = "the pinned release"
    elif _v(e["version"]) and _v(p.get("version", "")) and _v(e["version"]) < _v(p["version"]):
        state = "older than the pin" + (" (the Studio's offline copy)" if e["copy"] else "")
    else:
        state = "newer than the pin: upgrade the pin with qz aidlc engine upgrade, after reading its notes"
    return {"pin": p.get("version"), "pin_date": p.get("date"), "workspace": e["version"], "state": state, "cli": e["cli"],
            "ok": e["version"] == p.get("version")}


# ---------------------------------------------------------------- upstream

def tags(text: str | None = None, timeout: int = 20) -> list[str]:
    """AWS's release tags, from `git ls-remote --tags` (or its recorded output)."""
    if text is None:
        r = subprocess.run(["git", "ls-remote", "--tags", REPO], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        if r.returncode != 0:
            raise RuntimeError(f"git ls-remote failed: {r.stderr.strip()[:200]}")
        text = r.stdout
    out = []
    for ln in text.splitlines():
        parts = ln.split()
        if len(parts) == 2 and parts[1].startswith("refs/tags/") and not parts[1].endswith("^{}"):
            out.append(parts[1][len("refs/tags/"):])
    return out


def newest(tag_list: list[str]) -> str | None:
    stable = sorted((t for t in tag_list if _v(t)), key=_v)
    return stable[-1].lstrip("v") if stable else None


def notes(changelog: str, version: str) -> dict:
    """One release's section of AWS's CHANGELOG: its compatibility line, the scripts it breaks, its changes, and the
    ones that touch what the Studio builds on."""
    m = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)", changelog, re.S | re.M)
    if not m:
        return {"found": False}
    body = m.group(1)
    head = ""
    items, touch = [], []
    for ln in body.splitlines():
        if ln.startswith("### "):
            head = ln[4:].strip()
        elif ln.startswith("* "):
            items.append(ln)
            if TOUCH.search(ln):
                touch.append({"section": head, "text": re.sub(r"\s+", " ", ln[2:]).strip()[:300]})
    comp = re.search(r"^Compatibility:\s*(.+)$", body, re.M)
    scripts = re.search(r"^Scripts are affected if they:\s*(.+)$", body, re.M)
    date = re.search(rf"^## \[{re.escape(version)}\] - (\S+)", changelog, re.M)
    return {"found": True, "date": date.group(1) if date else None, "compatibility": comp.group(1).strip() if comp else None,
            "scripts": scripts.group(1).strip()[:600] if scripts else None, "changes": len(items), "touch_us": touch}


def _get(url: str, timeout: int = 30) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout) as r:                  # nosec: a fixed https URL on AWS's repository
        return r.read()


def check(tag_text: str | None = None, changelog: str | None = None) -> dict:
    p = pin()
    latest = newest(tags(tag_text))
    out = {"pin": p.get("version"), "latest": latest, "checked": now(), "newer": False}
    if latest and p.get("version") and _v(latest) > _v(p["version"]):
        out["newer"] = True
        if changelog is None:
            changelog = _get(f"https://raw.githubusercontent.com/awslabs/aidlc-workflows/v{latest}/CHANGELOG.md").decode("utf-8", "replace")
        out["notes"] = notes(changelog, latest)
    return out


# ---------------------------------------------------------------- the pin, and an upgrade

def from_release(folder: Path, version: str) -> dict:
    """A pin from one release's own files (checksums.txt, version.json, install.sh, install.ps1), each checked against
    the release's checksum list."""
    folder = Path(folder)
    cs = (folder / "checksums.txt").read_text(encoding="utf-8")
    sums = listed(cs)
    meta = read_json(folder / "version.json", {}) or {}
    if meta.get("version") != version:
        raise ValueError(f"version.json says {meta.get('version')!r}, not {version}")
    for name in ("version.json", "install.sh", "install.ps1"):
        if name not in sums:
            raise ValueError(f"the release's checksums.txt does not list {name}")
        if sha256(folder / name) != sums[name]:
            raise ValueError(f"{name} does not match the release's checksums.txt: not the file AWS published")
    return {"repository": "awslabs/aidlc-workflows", "version": version, "tag": f"v{version}", "date": meta.get("date"),
            "source_digest": meta.get("sourceDigest"), "checksums_sha256": sha256(folder / "checksums.txt"),
            "installers": {"sh": {"file": "install.sh", "sha256": sums["install.sh"]}, "ps1": {"file": "install.ps1", "sha256": sums["install.ps1"]}},
            "harness": "claude", "pinned": now().split(".")[0].rstrip("Z") + "Z"}


def upgrade(version: str, folder: Path) -> dict:
    old = pin()
    new = {**from_release(folder, version), "previous": old.get("version"), "$comment": old.get("$comment")}
    new = {k: v for k, v in new.items() if v is not None}
    PIN.write_text(json.dumps({"$comment": new.pop("$comment", ""), **new}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"from": old.get("version"), "to": version, "pin": str(PIN)}


# ---------------------------------------------------------------- install, and the guardrails on top

def guardrails(folder: Path) -> dict:
    """Put the QualiZeal lines back in each space's org.md (under the heading they belong to, where AWS's files no
    longer hold them) and show AWS's agents under their QualiZeal names."""
    folder = Path(folder)
    kit = (studio_home() / "workspace-kit" / "aidlc" / "spaces" / "default" / "memory" / "org.md").read_text(encoding="utf-8")
    blocks = []
    for m in QZ_BLOCK.finditer(kit):
        heading = ([h for h in re.findall(r"^## .+$", kit[: m.start()], re.M)] or ["## Mandated"])[-1]
        blocks.append((heading, m.group(0)))
    added = 0
    for org in sorted(folder.glob("aidlc/spaces/*/memory/org.md")):
        text = org.read_text(encoding="utf-8")
        for heading, block in blocks:
            first = block.splitlines()[1]
            if first in text:
                continue
            i = text.find(heading + "\n")
            if i < 0:
                text = text.rstrip("\n") + f"\n\n{heading}\n\n{block}"
            else:
                j = i + len(heading) + 1
                text = text[:j] + "\n" + block + text[j:]
            added += 1
        org.write_text(text, encoding="utf-8")
    from .names import apply_roster
    named = apply_roster(folder)
    return {"org_lines_added": added, "agents_named": named}


def install(folder: Path, source: Path | None = None, harness: str | None = None) -> dict:
    """AWS's installer for the pinned release, checked first; AWS's own setup of the workspace for one harness (Claude
    Code unless named); the guardrails."""
    p = pin()
    harness = harness or p.get("harness", "claude")
    if harness not in HARNESSES:
        return {"ok": False, "why": f"AWS AI-DLC has no harness {harness!r}: one of {', '.join(HARNESSES)}"}
    folder = Path(folder).resolve()
    which = "ps1" if os.name == "nt" else "sh"
    spec = p["installers"][which]
    with tempfile.TemporaryDirectory(prefix="qz-aidlc-") as tmp:
        script = Path(tmp) / spec["file"]
        if source:
            shutil.copy(Path(source) / spec["file"], script)
        else:
            script.write_bytes(_get(f"{REPO}/releases/download/{p['tag']}/{spec['file']}"))
        if sha256(script) != spec["sha256"]:
            return {"ok": False, "why": f"{spec['file']} is not the one the pin names (SHA-256 differs): nothing was run"}
        args = ["--version", p["version"], "--yes"] + (["--from", str(Path(source).resolve())] if source else [])
        # No execution-policy override: where an administrator's policy refuses the script, that is theirs to change.
        cmd = (["powershell", "-NoProfile", "-File", str(script), *args] if which == "ps1" else ["sh", str(script), *args])
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        if r.returncode != 0:
            return {"ok": False, "why": f"AWS's installer stopped (exit {r.returncode}): {(r.stdout + r.stderr).strip()[-400:]}"}
    aidlc = shutil.which("aidlc") or next((str(x) for x in (Path.home() / ".local" / "bin" / "aidlc", Path.home() / ".local" / "bin" / "aidlc.exe") if x.exists()), None)
    if not aidlc:
        return {"ok": False, "why": "AWS's installer finished but the aidlc command is not on PATH; open a new terminal and run it again"}
    r = subprocess.run([aidlc, "config", "--harness", harness, "--yes"], cwd=folder, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900)
    if r.returncode == 5:      # AWS 2.11.5 on: a project set up with a newer AI-DLC than this computer has is left as it is
        g = guardrails(folder)
        return {"ok": False, "newer_workspace": True, **g, "status": status(folder),
                "why": f"this workspace was set up with a newer AWS AI-DLC than the pinned {p['version']}, so AWS's setup changed nothing "
                       f"(exit 5: {(r.stdout + r.stderr).strip()[-300:]}). The QualiZeal guardrails were put back. Read that release's "
                       "notes with qz aidlc engine check, then upgrade the pin if it is the one to run."}
    if r.returncode != 0:
        return {"ok": False, "why": f"aidlc config stopped (exit {r.returncode}): {(r.stdout + r.stderr).strip()[-400:]}"}
    g = guardrails(folder)
    return {"ok": True, "version": p["version"], "harness": harness, **g, "status": status(folder)}


def cached_check(proj: Path, days: int = 7) -> dict:
    """The upstream check at most once a week per project (kept in .qz/scratch, which git ignores); 10 seconds at most."""
    import datetime as dt
    from .util import parse_ts
    f = Path(proj) / ".qz" / "scratch" / "aidlc-upstream.json"
    old = read_json(f, {}) or {}
    try:
        fresh = old.get("checked") and (dt.datetime.now(dt.timezone.utc).timestamp() - parse_ts(old["checked"])) < days * 86400
    except ValueError:
        fresh = False
    if fresh and old.get("pin") == pin().get("version"):
        return old
    try:
        latest = newest(tags(timeout=10))
        p = pin().get("version")
        r = {"pin": p, "latest": latest, "checked": now(), "newer": bool(latest and p and _v(latest) > _v(p))}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {str(e)[:120]}"}
    write_json(f, r)
    return r


def markdown_check(r: dict) -> str:
    if not r.get("newer"):
        return f"AWS AI-DLC: the pin, {r['pin']}, is the newest stable release ({r['latest']})."
    n = r.get("notes") or {}
    out = [f"AWS AI-DLC {r['latest']} is out" + (f" ({n.get('date')})" if n.get("date") else "") + f"; the Studio pins {r['pin']}."]
    if n.get("compatibility"):
        out.append(f"Compatibility: {n['compatibility']}.")
    if n.get("scripts"):
        out.append(f"Scripts are affected if they: {n['scripts']}")
    if n.get("found"):
        out.append(f"{n['changes']} changes; {len(n['touch_us'])} touch what the Studio builds on:")
        out += [f"- {t['section']}: {t['text']}" for t in n["touch_us"][:25]]
        out.append(f"To upgrade (one reviewed change): download the release's checksums.txt, version.json, install.sh and install.ps1, "
                   f"then qz aidlc engine upgrade {r['latest']} --from <that folder>.")
    else:
        out.append("Its notes were not found in the CHANGELOG at that tag.")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="qz aidlc engine", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("status")
    x.add_argument("folder", nargs="?", default=".")
    x.add_argument("--json", action="store_true")
    x = sub.add_parser("check")
    x.add_argument("--tags")
    x.add_argument("--notes")
    x.add_argument("--json", action="store_true")
    x.add_argument("--gate", action="store_true", help="exit 1 when a newer stable release is out")
    x = sub.add_parser("install")
    x.add_argument("folder", nargs="?", default=".")
    x.add_argument("--from", dest="source")
    x.add_argument("--harness", choices=HARNESSES, help="the tool AWS's engine is set up for (default: Claude Code)")
    x = sub.add_parser("upgrade")
    x.add_argument("version")
    x.add_argument("--from", dest="source", required=True)
    x = sub.add_parser("guardrails")
    x.add_argument("folder", nargs="?", default=".")
    a = ap.parse_args(argv)
    if a.cmd == "status":
        s = status(Path(a.folder))
        print(json.dumps(s, indent=2) if a.json else f"AWS AI-DLC: pinned {s['pin']} ({s['pin_date']}); this workspace runs "
              f"{s['workspace'] or 'none'}: {s['state']}." + ("" if s["ok"] else " Install the pinned release: qz aidlc engine install."))
        return 0
    if a.cmd == "check":
        try:
            r = check(Path(a.tags).read_text(encoding="utf-8") if a.tags else None, Path(a.notes).read_text(encoding="utf-8") if a.notes else None)
        except Exception as e:                                # no network: said, never read as up to date
            print(f"AWS AI-DLC: not checked ({type(e).__name__}: {e}).")
            return 3
        print(json.dumps(r, indent=2) if a.json else markdown_check(r))
        return 1 if a.gate and r["newer"] else 0
    if a.cmd == "upgrade":
        try:
            r = upgrade(a.version, Path(a.source))
        except (OSError, ValueError) as e:
            print(f"Not upgraded: {e}", file=sys.stderr)
            return 2
        print(f"Pinned AWS AI-DLC {r['to']} (was {r['from']}) in {Path(r['pin']).name}. Review the change, then "
              "`qz aidlc engine install` in each workspace and `qz aidlc engine guardrails` if AWS's files changed.")
        return 0
    if a.cmd == "guardrails":
        r = guardrails(Path(a.folder))
        print(f"QualiZeal guardrails: {r['org_lines_added']} block(s) put back in org.md; {r['agents_named']} agent name(s) set.")
        return 0
    r = install(Path(a.folder), Path(a.source) if a.source else None, a.harness)
    if not r["ok"]:
        print(f"Not installed: {r['why']}", file=sys.stderr)
        return 2
    print(f"AWS AI-DLC {r['version']} installed by AWS's installer and set up here for {r['harness']}; guardrails: "
          f"{r['org_lines_added']} block(s) put back.")
    return 0
