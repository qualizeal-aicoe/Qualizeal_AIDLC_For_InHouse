"""QualiZeal accounts only. Studio work is done, committed and read with QualiZeal's own accounts.

- A mail address is allowed only on a QualiZeal domain (`identity.mailDomains` in the policy). Git's e-mail may also
  be a GitHub no-reply address: that names a GitHub account, not a mailbox.
- Which GitHub account a push uses is not something the Studio can tell apart: a QualiZeal account and a personal
  one are both user accounts on GitHub. That control lives in QualiZeal's GitHub organisation (members only, no
  forking of private repositories), which the admin rollout pack lists.
- Gmail and Google Calendar connector tools are refused by the policy's `mcp.denyTools` (QZ-MCP-PERSONAL-MAIL).

There is no exception switch in this copy: it refuses for everyone. Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

from . import shellscan
from .util import claude_dir, user_home

NOREPLY = re.compile(r"^[A-Za-z0-9._+-]+@users\.noreply\.github\.com$", re.I)
ADDRESS = re.compile(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

MAIL_MSG = ("Studio work uses QualiZeal accounts only. {what} is {addr}, which is not a QualiZeal address. "
            "Use your @{domain} address; personal accounts are not allowed for QualiZeal work.")


def domains(p: dict) -> list[str]:
    return [d.lower().lstrip("@") for d in (p.get("identity", {}).get("mailDomains") or ["qualizeal.com"])]


def mail_ok(addr: str, p: dict, git: bool = False) -> bool:
    a = (addr or "").strip().strip("<>\"'").lower()
    if git and NOREPLY.match(a):
        return True
    host = a.rsplit("@", 1)[-1] if "@" in a else ""
    return any(host == d or host.endswith("." + d) for d in domains(p))


def claude_account() -> str | None:
    """The address Claude Code is signed in with, when it records one (a session on an API key records none)."""
    for f in (claude_dir().parent / ".claude.json", claude_dir() / ".claude.json", user_home() / ".claude.json"):
        try:
            acct = json.loads(f.read_text(encoding="utf-8")).get("oauthAccount") or {}
        except (OSError, ValueError, AttributeError):
            continue
        if acct.get("emailAddress"):
            return str(acct["emailAddress"])
    return None


def _git(args: list[str], cwd: str | Path | None) -> str:
    try:
        r = subprocess.run(["git", *args], cwd=str(cwd) if cwd else None, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=5)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def git_email(cwd: str | Path | None = None) -> str:
    return _git(["config", "user.email"], cwd)


# ---------------------------------------------------------------- the guard's checks
def _argv(q) -> list[str]:
    return [w.text for w in q.words]


def check_shell(cmd: str, p: dict, cwd: str | Path | None = None):
    """(action, rule, message) for the first part of the line that breaks the rule, else None."""
    try:
        sc = shellscan.scan(cmd)
    except Exception:  # noqa: BLE001 - the main guard already decides on lines it cannot read
        return None
    for q in sc.parts:
        a = _argv(q)
        if not a:
            continue
        prog = os.path.basename(a[0]).lower().removesuffix(".exe")
        d = _git_line(a[1:], p, cwd, _assigned(q)) if prog == "git" else None
        if d:
            return d
    return None


def _assigned(q) -> list[str]:
    """The e-mails set for this one command by NAME=value words before it (GIT_AUTHOR_EMAIL=... git commit)."""
    out = []
    for x in q.assigns or []:
        k, _, v = (x if isinstance(x, str) else getattr(x, "text", str(x))).partition("=")
        if k in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL", "EMAIL"):
            out.append(v.strip("\"'"))
    return out


def _git_line(a: list[str], p: dict, cwd, assigned: list[str] = ()):
    here = cwd
    configs = [f"user.email={v}" for v in assigned]
    while a and a[0] in ("-C", "-c") and len(a) > 1:
        if a[0] == "-C":
            here = a[1] if os.path.isabs(a[1]) or not cwd else os.path.join(str(cwd), a[1])
        else:
            configs.append(a[1])
        a = a[2:]
    given = ""
    for c in configs:
        k, _, v = c.partition("=")
        if k.lower() in ("user.email", "author.email", "committer.email"):
            if not mail_ok(v, p, git=True):
                return ("deny", "QZ-ID-GIT-EMAIL", MAIL_MSG.format(what="The git e-mail on this line", addr=v, domain=domains(p)[0]))
            given = v
    if not a:
        return None
    sub, rest = a[0], a[1:]
    if sub == "config":
        vals = [x for x in rest if not x.startswith("-")]
        if vals and vals[0] in ("set", "--add"):          # git 2.46+: git config set user.email ...
            vals = vals[1:]
        if len(vals) >= 2 and vals[0].lower() in ("user.email", "author.email", "committer.email") and not mail_ok(vals[1], p, git=True):
            return ("deny", "QZ-ID-GIT-EMAIL", MAIL_MSG.format(what="The git e-mail being set", addr=vals[1], domain=domains(p)[0]))
        return None
    if sub == "commit":
        for i, x in enumerate(rest):           # --author "Name <e-mail>" or --author=...; a trailer in the message is not an author
            who = x[len("--author="):] if x.startswith("--author=") else (rest[i + 1] if x == "--author" and i + 1 < len(rest) else "")
            m = ADDRESS.search(who)
            if m and not mail_ok(m.group(0), p, git=True):
                return ("deny", "QZ-ID-GIT-EMAIL", MAIL_MSG.format(what="The commit's author", addr=m.group(0), domain=domains(p)[0]))
        mine = given or (git_email(here) if here else "")   # no folder given: nothing to read
        if mine and not mail_ok(mine, p, git=True):
            return ("deny", "QZ-ID-GIT-EMAIL", MAIL_MSG.format(what="Your git e-mail", addr=mine, domain=domains(p)[0]))
        return None
    return None


# ---------------------------------------------------------------- the doctor
def report(p: dict, proj: Path | None = None) -> list[tuple[str, str, str]]:
    """(level, line, fix) for the doctor: the Claude account and git's e-mail."""
    out = []
    d = domains(p)[0]
    acct = claude_account()
    if acct is None:
        out.append(("INFO", "Claude account: none recorded (an API key, or not signed in yet); the daily plan checks the Microsoft account itself", ""))
    elif mail_ok(acct, p):
        out.append(("PASS", f"Claude is signed in with a QualiZeal account (@{acct.rsplit('@', 1)[-1].lower()})", ""))
    else:
        out.append(("FAIL", f"Claude is signed in with a personal account (@{acct.rsplit('@', 1)[-1].lower()}): the Studio works only with QualiZeal accounts",
                    f"in Claude Code, /logout, then /login with your @{d} account"))
    mine = git_email(proj)
    if mine and not mail_ok(mine, p, git=True):
        out.append(("FAIL", f"Git's e-mail is a personal address (@{mine.rsplit('@', 1)[-1].lower()}): Studio work is committed with your QualiZeal address",
                    f"git config --global user.email you@{d}"))
    return out
