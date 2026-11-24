"""Small models for narrow decisions, pinned, measured, and off until a project turns them on.

policy/qz-models.json names every model the Studio can use, each at a revision with its licence. A model with files
runs in this process on the CPU (ONNX Runtime): `qz models pull` downloads it from Hugging Face, or from a team mirror
laid out the same way (QZ_MODELS_MIRROR), and checks every file against the hashes in the registry before it is
used. A model marked `endpoint` is served by the team (SIE, or any endpoint that speaks the same API) and is never
downloaded here. Nothing leaves the client's network: an endpoint is the team's own, named in .qz/config.json.

A model replaces a rule only where it does better. `qz models measure <task> --backend <b>` runs the task's gold set
through it and through the rules, and keeps the numbers; `qz models enable <task> <b>` refuses unless the last
measurement of that backend, at that revision, beat the rules (more labelled right, none wrong). Below the confidence
floor a model's answer is treated like the rules' would be: the Studio asks a person.

  qz models list [--json]                                 what is pinned, its licence and size, and what is here
  qz models pull <name> [--yes]                           the plan (files, size, licence) and, with --yes, the download
  qz models verify [<name>]                               every file against its hash
  qz models measure midrun|route|glossary|case [--backend laya|sie] [--url U --model M]
  qz models enable <task> <backend> · qz models disable <task> · qz models status"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from .util import PLUGIN_ROOT, now, project_config, project_dir, qz_home, read_json, write_json

REGISTRY = PLUGIN_ROOT / "policy" / "qz-models.json"
TASKS = ("midrun", "route", "glossary", "case")
HF = "https://huggingface.co"


def registry() -> dict:
    return json.loads(REGISTRY.read_text(encoding="utf-8"))["models"]


def home() -> Path:
    d = qz_home() / "models"
    d.mkdir(parents=True, exist_ok=True)
    return d


def path_of(name: str) -> Path:
    m = registry()[name]
    return home() / f"{name}@{m['revision'][:12]}"


def size_mb(m: dict) -> float:
    return round(sum(f["size"] for f in m.get("files") or []) / 1e6, 1)


def _git_oid(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _hash_ok(path: Path, f: dict) -> bool:
    if not path.is_file() or path.stat().st_size != f["size"]:
        return False
    if "sha256" in f:
        h = hashlib.sha256()
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest() == f["sha256"]
    return _git_oid(path.read_bytes()) == f.get("git_oid")


def status(name: str) -> dict:
    m = registry()[name]
    if m.get("runtime") != "onnx":
        return {"name": name, "here": None, "why": f"served by an endpoint ({m['runtime']}), never downloaded here"}
    d = path_of(name)
    have = [f["path"] for f in m["files"] if (d / f["path"]).is_file() and (d / f["path"]).stat().st_size == f["size"]]
    return {"name": name, "here": len(have) == len(m["files"]), "dir": str(d), "files": len(have), "of": len(m["files"])}


def verify(name: str) -> list[str]:
    """The files that are missing or do not match their hash; empty when the model is whole."""
    m = registry()[name]
    d = path_of(name)
    return [f["path"] for f in m.get("files") or [] if not _hash_ok(d / f["path"], f)]


def plan(name: str) -> str:
    m = registry()[name]
    if m.get("runtime") != "onnx":
        raise ValueError(f"{name} is served by an endpoint ({m['repo']} at {m['revision'][:12]}): nothing to download here.")
    base = os.environ.get("QZ_MODELS_MIRROR") or HF
    lines = [f"{name}: {m['repo']} at revision {m['revision'][:12]}, licence {m['licence']}, {size_mb(m):,} MB from {base}:"]
    lines += [f"- {f['path']} ({f['size'] / 1e6:,.1f} MB)" for f in m["files"]]
    lines.append(f"Into {path_of(name)}; every file is checked against its hash before the model is used.")
    return "\n".join(lines)


def pull(name: str, progress=None) -> Path:
    """Download each file at the pinned revision, check it, and only then move it into place."""
    m = registry()[name]
    if m.get("runtime") != "onnx":
        raise ValueError(f"{name} is served by an endpoint, not downloaded.")
    base = (os.environ.get("QZ_MODELS_MIRROR") or HF).rstrip("/")
    d = path_of(name)
    for f in m["files"]:
        dst = d / f["path"]
        if _hash_ok(dst, f):
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        part = dst.with_name(dst.name + ".part")
        url = f"{base}/{m['repo']}/resolve/{m['revision']}/{f['path']}"
        req = urllib.request.Request(url, headers={"User-Agent": "qz-models"})
        with urllib.request.urlopen(req, timeout=60) as r, part.open("wb") as out:
            got = 0
            for chunk in iter(lambda: r.read(1 << 20), b""):
                out.write(chunk)
                got += len(chunk)
                if progress:
                    progress(f["path"], got, f["size"])
        if not _hash_ok(part, f):
            part.unlink(missing_ok=True)
            raise ValueError(f"{f['path']} does not match its pinned hash: nothing was kept. Check the mirror or the network.")
        part.replace(dst)
    write_json(d / "pulled.json", {"name": name, "repo": m["repo"], "revision": m["revision"], "licence": m["licence"], "at": now()})
    return d


# ---------------------------------------------------------------------- measured, then enabled
def _measured_path() -> Path:
    return home() / "measured.json"


def measurements() -> dict:
    return read_json(_measured_path(), {}) or {}


def record(task: str, backend: str, revision: str, result: dict) -> None:
    all_ = measurements()
    all_[f"{task}|{backend}|{revision}"] = {**result, "task": task, "backend": backend, "revision": revision, "at": now()}
    write_json(_measured_path(), all_)


def better(model: dict, rules: dict) -> tuple[bool, str]:
    """A backend replaces the rules only when it is right more often and never wrong where the rules are not."""
    if model["wrong"] > rules["wrong"]:
        return False, f"it was confidently wrong {model['wrong']} time(s) against {rules['wrong']} for the rules"
    if model["right"] <= rules["right"]:
        return False, f"it labelled {model['right']} right against {rules['right']} for the rules"
    return True, f"{model['right']} right against {rules['right']}, {model['wrong']} wrong against {rules['wrong']}"


def enabled(proj: Path, task: str) -> dict | None:
    """The backend a project turned on for a task, or None (the rules)."""
    cfg = (project_config(proj).get("decide") or {}).get(task)
    return cfg if isinstance(cfg, dict) and cfg.get("backend") not in (None, "rules") else None


def enable(proj: Path, task: str, backend: str, url: str = "", model: str = "") -> dict:
    from . import decide
    if task not in TASKS:
        raise ValueError(f"A task is one of {', '.join(TASKS)}.")
    rev = decide.revision_of(backend, model)
    m = measurements().get(f"{task}|{backend}|{rev}")
    if not m:
        raise ValueError(f"No measurement of {backend} ({rev[:12]}) on the {task} gold set yet: run qz models measure {task} --backend {backend} first.")
    res = m.get("fallback_result") or m["backend_result"]
    ok, why = better(res, m["rules_result"])
    if not ok:
        raise ValueError(f"{backend} stays off for {task}: where the rules were unsure, {why} (measured {m['at'][:10]}). The rules remain.")
    cfg_path = Path(proj) / ".qz" / "config.json"
    cfg = read_json(cfg_path, {}) or {}
    cfg.setdefault("decide", {})[task] = {"backend": backend, **({"url": url} if url else {}), **({"model": model} if model else {}), "revision": rev,
                                          "measured": {"at": m["at"][:10], "rules": m["rules_result"], "with_model": res}}
    write_json(cfg_path, cfg)
    return cfg["decide"][task]


def disable(proj: Path, task: str) -> None:
    cfg_path = Path(proj) / ".qz" / "config.json"
    cfg = read_json(cfg_path, {}) or {}
    (cfg.get("decide") or {}).pop(task, None)
    write_json(cfg_path, cfg)


# ---------------------------------------------------------------------- command line
def _bar(path: str, got: int, total: int, last=[0.0]) -> None:
    t = time.time()
    if t - last[0] > 2 or got >= total:
        last[0] = t
        print(f"  {path}: {got / 1e6:,.0f} of {total / 1e6:,.0f} MB", file=sys.stderr)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="qz models", description="Small models: pinned, measured, off until turned on.")
    sp = ap.add_subparsers(dest="cmd", required=True)
    x = sp.add_parser("list"); x.add_argument("--json", action="store_true")
    x = sp.add_parser("pull"); x.add_argument("name"); x.add_argument("--yes", action="store_true")
    x = sp.add_parser("verify"); x.add_argument("name", nargs="?")
    x = sp.add_parser("measure"); x.add_argument("task", choices=TASKS); x.add_argument("--backend", default="laya", choices=["laya", "sie"])
    x.add_argument("--url", default=""); x.add_argument("--model", default=""); x.add_argument("--json", action="store_true")
    x = sp.add_parser("enable"); x.add_argument("task", choices=TASKS); x.add_argument("backend", choices=["laya", "sie"])
    x.add_argument("--url", default=""); x.add_argument("--model", default="")
    x = sp.add_parser("disable"); x.add_argument("task", choices=TASKS)
    sp.add_parser("status")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "list":
            rows = []
            for n, m in registry().items():
                st = status(n)
                rows.append({"name": n, "repo": m["repo"], "revision": m["revision"][:12], "licence": m["licence"], "task": m["task"],
                             "runtime": m["runtime"], "size_mb": size_mb(m) if m.get("files") else None, "here": st["here"]})
            if a.json:
                print(json.dumps(rows, indent=2))
            else:
                for r in rows:
                    here = "" if r["here"] is None else (" · here" if r["here"] else " · not pulled")
                    print(f"- {r['name']} ({r['task']}, {r['runtime']}): {r['repo']}@{r['revision']}, {r['licence']}"
                          + (f", {r['size_mb']:,} MB" if r["size_mb"] else "") + here)
            return 0
        if a.cmd == "pull":
            if not a.yes:
                print(plan(a.name) + "\nRun again with --yes to download.")
                return 0
            d = pull(a.name, _bar)
            print(f"{a.name} is here and every file matches its hash: {d}")
            return 0
        if a.cmd == "verify":
            names = [a.name] if a.name else [n for n, m in registry().items() if m.get("runtime") == "onnx"]
            bad = 0
            for n in names:
                miss = verify(n)
                bad += bool(miss)
                print(f"- {n}: " + ("whole" if not miss else "missing or changed: " + ", ".join(miss)))
            return 1 if bad else 0
        if a.cmd == "measure":
            from . import decide, extract
            if a.task in extract.TASKS:
                return extract.main(["measure", a.task, "--backend", a.backend, "--url", a.url, "--model", a.model] + (["--json"] if a.json else []))
            res = decide.measure(a.task, a.backend, a.url, a.model)
            if a.json:
                print(json.dumps(res, indent=2))
            else:
                b, r, f = res["backend_result"], res["rules_result"], res["fallback_result"]
                ok, why = better(f, r)
                n3 = lambda x: f"{x['right']} right, {x['asked']} asked, {x['wrong']} wrong"
                print(f"{a.task} gold set, {res['cases']} cases, {a.backend} {res['revision'][:12]}, {res['ms_per_case']:,} ms a case on this machine.")
                print(f"  rules alone: {n3(r)}\n  model alone: {n3(b)}\n  model only where the rules are unsure: {n3(f)}")
                print(("It can be turned on (only where the rules are unsure): " if ok else "It stays off: ") + why + ".")
            return 0
        proj = project_dir()
        if a.cmd == "enable":
            c = enable(proj, a.task, a.backend, a.url, a.model)
            print(f"{a.task} now asks {c['backend']} ({c['revision'][:12]}) where the rules are unsure; below the confidence floor it still asks a person.")
            return 0
        if a.cmd == "disable":
            disable(proj, a.task)
            print(f"{a.task} uses the rules again.")
            return 0
        for t in TASKS:
            c = enabled(proj, t)
            print(f"- {t}: " + (f"{c['backend']} ({str(c.get('revision', ''))[:12]})" if c else "the rules"))
        return 0
    except (KeyError, ValueError, OSError) as e:
        sys.exit(str(e.args[0]) if getattr(e, "args", None) else str(e))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
