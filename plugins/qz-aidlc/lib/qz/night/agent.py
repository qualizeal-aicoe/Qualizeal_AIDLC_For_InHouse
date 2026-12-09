"""Running Claude Code headless for the night, and reading how a run ended: done, out of time, or at the usage limit.

Each run is `claude -p` in the task's folder with the prompt on standard input and the result as JSON. Edits are
accepted, the tools a build needs are allowed, and pushing, committing, merging, publishing and the GitHub command
line are denied; where this Claude Code has `--permission-prompts none`, anything that would ask a person is refused
instead, so the Studio's guard (loaded from the installed plugin, or with --plugin-dir in GitHub Actions) turns every
question into a no. The run never sees an API key: ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN and the cloud-provider
switches are removed from its environment, so it signs in with the person's subscription (their login, or
CLAUDE_CODE_OAUTH_TOKEN from `claude setup-token`) and a night never turns into a bill.

A limit is read from what Claude says when it stops ("Claude AI usage limit reached", "5-hour limit reached",
"resets 3am (Asia/Kolkata)", "try again in 2 hours", an epoch after a bar). Where it says when the window resets, the
night waits until then; otherwise it waits retry_minutes."""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shlex
import signal
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

ALLOWED = ("Bash", "Read", "Edit", "Write", "Glob", "Grep", "WebSearch", "WebFetch", "TodoWrite")
DENIED = ("Bash(git push *)", "Bash(git * push *)", "Bash(git commit *)", "Bash(git * commit *)", "Bash(git merge *)",
          "Bash(git rebase *)", "Bash(git reset *)", "Bash(git checkout *)", "Bash(git switch *)", "Bash(git worktree *)",
          "Bash(git remote *)", "Bash(gh *)", "Bash(npm publish *)", "Bash(pnpm publish *)", "Bash(yarn publish *)",
          "Bash(twine upload *)", "Bash(docker push *)")
NO_KEYS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX",
           "CLAUDE_CODE_USE_FOUNDRY", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")
LIMIT = [re.compile(p, re.I) for p in (
    r"usage limit", r"hit your (?:[\w-]+ ){0,3}limit", r"\blimit reached", r"\b\d+-hour limit", r"\bweekly limit",
    r"rate[- ]limit(?:ed| exceeded| reached)", r"quota (?:exceeded|exhausted)", r"out of (?:credits|tokens|usage)",
    r"too many requests", r"\b429\b")]
AUTH = [re.compile(p, re.I) for p in (
    r"authentication error", r"not signed in", r"not logged in", r"please run /login", r"invalid api key",
    r"oauth token (?:has )?expired", r"invalid bearer token", r"\b401\b")]
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
EPOCH = re.compile(r"(?:\||resets?_?at\"?\s*[:=]\s*)(\d{10})\b")
WITHIN = re.compile(r"(?:try again in|resets? in|available in|retry in|wait)\s+((?:\d+\s*(?:days?|d|hours?|hrs?|h|minutes?|mins?|m|"
                    r"seconds?|secs?|s)\b[\s,]*(?:and\s+)?)+)", re.I)
PART = re.compile(r"(\d+)\s*(days?|d|hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?|s)\b", re.I)
CLOCK = re.compile(r"(?:resets?|reset at|try again at|available at|until)\s+(?:on\s+)?(?:at\s+)?(?:(" + "|".join(MONTHS) +
                   r")[a-z]*\.?\s+(\d{1,2})(?:,?\s+\d{4})?\s*,?\s*(?:at\s+)?)?(\d{1,2})(?::(\d{2}))?\s*([ap]\.?m\.?)?", re.I)
ZONE = re.compile(r"^\s*\(([A-Za-z]+(?:/[A-Za-z0-9_+-]+)+)\)")


def studio_installed() -> bool:
    """Is the Studio's plugin turned on in this person's Claude Code? Then its hooks (the guard) load in every run."""
    from ..util import claude_dir, read_json
    enabled = (read_json(claude_dir() / "settings.json", {}) or {}).get("enabledPlugins") or {}
    return any(str(k).split("@")[0] == "qz-aidlc" and v for k, v in enabled.items()) if isinstance(enabled, dict) else False


def plugin_dir() -> str | None:
    """Where each run loads the Studio from: QZ_NIGHT_PLUGIN_DIR (GitHub Actions), nothing when the Studio is already
    installed for this person, else this copy of it, so the guard is never missing from a night."""
    if os.environ.get("QZ_NIGHT_PLUGIN_DIR"):
        return os.environ["QZ_NIGHT_PLUGIN_DIR"]
    if studio_installed():
        return None
    from ..util import PLUGIN_ROOT
    return str(PLUGIN_ROOT)


def hit(text: str) -> bool:
    window = (text or "")[-3000:]
    return any(rx.search(window) for rx in LIMIT)


def parse_reset(text: str, now: _dt.datetime) -> _dt.datetime | None:
    """When the usage window opens again, from what Claude said. `now` is timezone-aware; so is the answer."""
    text = (text or "")[-3000:]
    m = list(EPOCH.finditer(text))
    if m:
        return _dt.datetime.fromtimestamp(int(m[-1].group(1)), _dt.timezone.utc).astimezone(now.tzinfo)
    m = list(WITHIN.finditer(text))
    if m:
        total = _dt.timedelta()
        for n, unit in PART.findall(m[-1].group(1)):
            total += {"d": _dt.timedelta(days=int(n)), "h": _dt.timedelta(hours=int(n)),
                      "m": _dt.timedelta(minutes=int(n))}.get(unit[0].lower(), _dt.timedelta(seconds=int(n)))
        if total:
            return now + total
    m = list(CLOCK.finditer(text))
    if not m:
        return None
    c = m[-1]
    hour, minute, ampm = int(c.group(3)), int(c.group(4) or 0), (c.group(5) or "").lower()
    if ampm.startswith("p") and hour < 12:
        hour += 12
    elif ampm.startswith("a") and hour == 12:
        hour = 0
    elif not ampm and c.group(4) is None:          # a bare number is not a time
        return None
    if hour > 23 or minute > 59:
        return None
    tz = now.tzinfo
    z = ZONE.match(text[c.end():])
    if z:
        try:
            from zoneinfo import ZoneInfo
            tz = ZoneInfo(z.group(1))
        except Exception:
            tz = now.tzinfo
    here = now.astimezone(tz)
    if c.group(1):
        month, day = MONTHS.index(c.group(1).lower()[:3]) + 1, int(c.group(2))
        try:
            d = _dt.datetime(here.year, month, day, hour, minute, tzinfo=tz)
        except ValueError:
            return None
        if d.date() < here.date() - _dt.timedelta(days=1):
            d = d.replace(year=here.year + 1)
        return d.astimezone(now.tzinfo)
    d = here.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if d <= here:
        d += _dt.timedelta(days=1)
    return d.astimezone(now.tzinfo)


@dataclass
class Outcome:
    ok: bool
    exit: int = 0
    limit: bool = False
    reset_at: _dt.datetime | None = None
    timed_out: bool = False
    stopped: bool = False
    text: str = ""
    tail: str = ""
    cost: float | None = None
    turns: int | None = None
    error: str = ""
    auth: bool = False
    seconds: float = 0.0
    extra: dict = field(default_factory=dict)


def _result_json(out: str) -> dict | None:
    for line in reversed((out or "").strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if isinstance(d, dict) and ("result" in d or d.get("type") == "result"):
                return d
    try:
        d = json.loads(out)
        return d if isinstance(d, dict) else None
    except ValueError:
        return None


def _stop(proc: subprocess.Popen) -> None:
    """End the run and everything it started."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=30)
        else:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


class Claude:
    """Claude Code as the night's only agent. QZ_NIGHT_CLAUDE names another command (tests use a stand-in)."""

    def __init__(self, model: str = "", plugin_dir: str | None = None, command: list[str] | None = None):
        self.command = command or shlex.split(os.environ.get("QZ_NIGHT_CLAUDE", ""), posix=os.name != "nt") or ["claude"]
        self.model = model or ""
        self.plugin_dir = plugin_dir
        self._help: str | None = None

    def _call(self, *args: str, timeout: float = 30) -> subprocess.CompletedProcess | None:
        try:
            return subprocess.run([*self.command, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=timeout, env=self.env())
        except (OSError, subprocess.SubprocessError):
            return None

    def version(self) -> str | None:
        r = self._call("--version")
        return (r.stdout.strip().splitlines() or [""])[0] if r and r.returncode == 0 else None

    def supports(self, flag: str) -> bool:
        if self._help is None:
            r = self._call("--help")
            self._help = (r.stdout + r.stderr) if r else ""
        return flag in self._help

    def env(self) -> dict:
        e = {k: v for k, v in os.environ.items() if k not in NO_KEYS}
        e["QZ_NIGHT"] = "1"
        return e

    def argv(self, tools: bool = True) -> list[str]:
        a = [*self.command, "-p", "--output-format", "json"]
        if tools:
            a += ["--permission-mode", "acceptEdits", "--allowedTools", *ALLOWED, "--disallowedTools", *DENIED]
        elif self.supports("--tools"):
            a += ["--tools", ""]
        if self.supports("--permission-prompts"):
            a += ["--permission-prompts", "none"]
        if self.supports("--no-session-persistence"):
            a += ["--no-session-persistence"]
        if self.plugin_dir and self.supports("--plugin-dir"):
            a += ["--plugin-dir", self.plugin_dir]
        if self.model:
            a += ["--model", self.model]
        return a

    def run(self, prompt: str, cwd: Path, timeout_s: float, log: Path, now_fn, tick=None, tools: bool = True,
            poll: float = 1.0) -> Outcome:
        """One run. `tick(elapsed_seconds)` is called while it works; returning "stop" ends it (the wake time)."""
        log.parent.mkdir(parents=True, exist_ok=True)
        out_f, err_f = log.with_suffix(".out.json"), log.with_suffix(".err.txt")
        kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        start = time.monotonic()
        stopped = timed_out = False
        with open(out_f, "wb") as fo, open(err_f, "wb") as fe:
            try:
                proc = subprocess.Popen(self.argv(tools), cwd=str(cwd), stdin=subprocess.PIPE, stdout=fo, stderr=fe,
                                        env=self.env(), **kw)
            except OSError as e:
                return Outcome(False, -1, error=f"Claude Code did not start: {e}")
            try:
                proc.stdin.write(prompt.encode("utf-8"))
                proc.stdin.close()
            except OSError:
                pass
            try:
                while True:
                    try:
                        proc.wait(timeout=poll)
                        break
                    except subprocess.TimeoutExpired:
                        pass
                    elapsed = time.monotonic() - start
                    if elapsed > timeout_s:
                        timed_out = True
                    elif tick and tick(elapsed) == "stop":
                        stopped = True
                    if timed_out or stopped:
                        _stop(proc)
                        break
            except KeyboardInterrupt:            # the run is in a session of its own, so Ctrl-C must end it here
                _stop(proc)
                raise
        code = proc.returncode if proc.returncode is not None else -1
        out = out_f.read_text(encoding="utf-8", errors="replace")
        err = err_f.read_text(encoding="utf-8", errors="replace")
        data = _result_json(out) or {}
        text = str(data.get("result") or "")
        failed = bool(data.get("is_error")) or code != 0
        oc = Outcome(ok=not failed and not timed_out and not stopped, exit=code, timed_out=timed_out, stopped=stopped,
                     text=text, tail=(out + "\n" + err)[-3000:], seconds=round(time.monotonic() - start, 1),
                     cost=data.get("total_cost_usd"), turns=data.get("num_turns"))
        if failed and not (timed_out or stopped):
            said = "\n".join(x for x in (text, err[-3000:], "" if data else out[-3000:]) if x)
            if data.get("api_error_status") == 429 or hit(said):
                oc.limit, oc.reset_at = True, parse_reset(said, now_fn())
            else:
                oc.error = (text or err or out).strip()[-400:] or f"exit {code}"
                oc.auth = data.get("api_error_status") == 401 or any(rx.search(said[-2000:]) for rx in AUTH)
        return oc
