"""Shared helpers for the QualiZeal AI-DLC tools. Standard library only."""
from __future__ import annotations

import shutil

import datetime as _dt
import json
import os
import subprocess
from pathlib import Path

PLUGIN_ROOT = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parents[2])
POLICY_FILE = PLUGIN_ROOT / "policy" / "qz-policy.json"
DEFAULTS_FILE = PLUGIN_ROOT / "policy" / "qz-defaults.json"


def user_home() -> Path:
    """The user's home folder, found the way Claude Code finds it: USERPROFILE on Windows, HOME elsewhere. A process
    started with neither (a scheduled task, a bare CI step) gets HOME or the temp folder instead of a crash."""
    try:
        return Path.home()
    except RuntimeError:
        for k in ("USERPROFILE", "HOME"):
            if os.environ.get(k):
                return Path(os.environ[k])
        import tempfile
        return Path(tempfile.gettempdir())


def claude_dir() -> Path:
    """Claude Code's own folder: CLAUDE_CONFIG_DIR when it is set, as Claude Code itself reads it; else ~/.claude."""
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or user_home() / ".claude")


def qz_home() -> Path:
    """The Studio's per-user folder: QZ_HOME when it is set, else ~/.qz."""
    return Path(os.environ.get("QZ_HOME") or user_home() / ".qz")


def studio_candidates(kit: Path = PLUGIN_ROOT) -> list[Path]:
    """Folders that may hold a whole Studio, in the order find_studio tries them."""
    out = [Path(os.environ["QZ_STUDIO_HOME"])] if os.environ.get("QZ_STUDIO_HOME") else []
    if kit.name == "qz" and kit.parent.name == ".claude":                            # a project's own copy of the kit
        proj = kit.parent.parent
        rec = (read_json(proj / ".qz" / "scratch" / "studio.json", {}) or {}).get("root")
        if rec:
            try:
                inside = Path(rec).resolve().is_relative_to(proj.resolve())
            except (OSError, ValueError):
                inside = True
            if not inside:                     # never a folder in the project, which anyone who can commit could fill
                out.append(Path(rec))
    want = (read_json(kit / "VERSION.json", {}) or {}).get("version")
    for base in dict.fromkeys((claude_dir(), user_home() / ".claude")):
        found = [*(base / "plugins" / "cache").glob("*/qz-aidlc/*"), *(base / "plugins" / "cache").glob("*/qz-aidlc"),
                 *(base / "plugins" / "marketplaces").glob("*/plugins/qz-aidlc")]
        out += [c for c in sorted(found) if want and (read_json(c / ".claude-plugin" / "plugin.json", {}) or {}).get("version") == want]
    return out


def find_studio(kit: Path = PLUGIN_ROOT) -> Path | None:
    """The whole Studio a kit takes its templates from: the kit itself when it carries them, else the first candidate
    that is the Studio (by its plugin.json) and holds the starters."""
    if (kit / "templates" / "build").is_dir():
        return kit
    for c in studio_candidates(kit):
        if (c / "templates" / "build").is_dir() and (read_json(c / ".claude-plugin" / "plugin.json", {}) or {}).get("name") == "qz-aidlc":
            return c
    return None


_STUDIO: list[Path] = []


def studio_home() -> Path:
    """Where the Studio's templates (the starters among them), workspace kit and icons are. The plugin carries them.
    A project's own copy of the kit (.claude/qz, from `qz vendor` or `qz harness install`) leaves them out to stay
    small and uses a whole Studio instead: QZ_STUDIO_HOME if it is set, else the Studio that installed the copy (the
    project's .qz/scratch/studio.json), else one of the same version that Claude Code installed. With none, the kit's
    own folder, and the command that needs a template says what to set."""
    if not _STUDIO:
        _STUDIO.append(find_studio() or PLUGIN_ROOT)
    return _STUDIO[0]


NO_STUDIO = ("This copy of the Studio's kit carries no templates or starters, and no whole Studio was found. Set "
             "QZ_STUDIO_HOME to the Studio's plugins/qz-aidlc folder, or install the Studio in Claude Code, then ask again.")


def now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_ts(s: str) -> float:
    return _dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=_dt.timezone.utc).timestamp()


def project_dir(payload: dict | None = None) -> Path:
    p = os.environ.get("CLAUDE_PROJECT_DIR") or (payload or {}).get("cwd") or os.getcwd()
    return Path(p).resolve()


def qz_dir(proj: Path) -> Path:
    d = proj / ".qz"
    d.mkdir(parents=True, exist_ok=True)
    gi = d / ".gitignore"
    if not gi.exists():
        gi.write_text("# QualiZeal local records: keep audit/ and outputs/ in git, ignore scratch\nscratch/\n*.lock\n", encoding="utf-8")
    return d


def read_json(path: Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default


def write_json(path: Path, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def git(proj: Path, *args: str, timeout: float = 4.0) -> str:
    try:
        r = subprocess.run(["git", *args], cwd=str(proj), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def identity(proj: Path) -> dict:
    """Who is working: taken from git config, never typed by the person."""
    return {"name": git(proj, "config", "user.name") or "unknown", "email": git(proj, "config", "user.email") or "unknown"}


def defaults() -> dict:
    return read_json(DEFAULTS_FILE, {}) or {}


def project_config(proj: Path) -> dict:
    cfg = dict(defaults())
    cfg.update(read_json(proj / ".qz" / "config.json", {}) or {})
    return cfg


def ffmpeg_path() -> str | None:
    """The system ffmpeg, or the one the imageio-ffmpeg package carries, so a laptop needs no separate install."""
    import shutil
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def shell_argv(cmd: str) -> tuple[list[str] | str, bool]:
    """How to run a one-line check command (a goal's check, a hillclimb metric) on this machine: bash or sh on macOS
    and Linux; on Windows cmd.exe, never a `bash` that may be WSL's, which runs the command inside Linux."""
    if os.name == "nt":
        return cmd, True
    sh = shutil.which("bash") or shutil.which("sh")
    return ([sh, "-c", cmd], False) if sh else (cmd, True)


def run_text(cmd, **kw):
    """subprocess.run with output decoded as UTF-8 on every machine (Windows defaults to a legacy code page)."""
    kw.setdefault("capture_output", True)
    return subprocess.run(cmd, text=True, encoding="utf-8", errors="replace", **kw)
