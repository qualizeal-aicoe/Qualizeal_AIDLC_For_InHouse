"""1.15.0: QualiZeal accounts only (setup, the doctor, the guard, the admin pack), the optional daily plan, and the
company decks in the Claude app's chat. The copy employees install has no exception switch."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PLUG = REPO / "plugins" / "qz-aidlc"
sys.path.insert(0, str(PLUG / "lib"))

from qz import doctor, guard, identity, onboard  # noqa: E402

DECK = PLUG / "skills" / "qz-office" / "deck"


@pytest.fixture
def home(tmp_path, monkeypatch):
    for k in ("CLAUDE_CONFIG_DIR", "GIT_AUTHOR_EMAIL", "GIT_CONFIG_SYSTEM"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("QZ_HOME", str(tmp_path / ".qz"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / ".gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    return tmp_path


def _account(home: Path, addr: str) -> None:
    (home / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": addr, "accountUuid": "x"}}), encoding="utf-8")


def _git_email(home: Path, addr: str) -> None:
    (home / ".gitconfig").write_text(f"[user]\n\tname = Test\n\temail = {addr}\n", encoding="utf-8")


# ---------------------------------------------------------------- accounts
def test_only_qualizeal_addresses_pass():
    p = guard.load_policy()
    assert identity.domains(p) == ["qualizeal.com"]
    good = ["asha@qualizeal.com", "Asha.Rao@QualiZeal.com", "a@team.qualizeal.com"]
    bad = ["asha@gmail.com", "a@googlemail.com", "a@yahoo.com", "a@outlook.com", "a@qualizeal.com.evil.io", "a@notqualizeal.com", "", "qualizeal.com"]
    assert all(identity.mail_ok(a, p) for a in good) and not any(identity.mail_ok(a, p) for a in bad)
    assert identity.mail_ok("12345+asha@users.noreply.github.com", p, git=True)        # a GitHub account, not a mailbox
    assert not identity.mail_ok("12345+asha@users.noreply.github.com", p)                 # never as a mail account


@pytest.mark.parametrize("cmd", [
    "git config --global user.email me@gmail.com",
    "git config set user.email me@gmail.com",
    "git -c user.email=me@yahoo.com commit -m notes",
    "git commit --author='Me <me@outlook.com>' -m x",
    "cd repo && git config user.email me@hotmail.com",
    "GIT_AUTHOR_EMAIL=me@gmail.com git commit -m x",
    "git commit --author 'Me <me@gmail.com>' -m x",
])
def test_the_guard_refuses_a_personal_git_e_mail_on_the_line(cmd):
    d = guard.decide("Bash", {"command": cmd})
    assert (d.action, d.rule) == ("deny", "QZ-ID-GIT-EMAIL") and "QualiZeal" in d.message


def test_a_trailer_naming_someone_else_in_the_message_is_not_the_author():
    msg = "git commit -m 'feat: QZ-1 x\n\nCo-Authored-By: Claude <noreply@anthropic.com>\nReviewed-by: Ann <ann@client.example>'"
    assert guard.decide("Bash", {"command": msg}).rule != "QZ-ID-GIT-EMAIL"


def test_a_commit_is_refused_when_git_s_stored_e_mail_is_personal(home):
    if not shutil.which("git"):
        pytest.skip("git is not installed here")
    repo = home / "proj"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    _git_email(home, "me.personal@gmail.com")
    d = guard.decide("Bash", {"command": "git commit -m 'feat: QZ-1 x'"}, proj=repo, cwd=str(repo))
    assert (d.action, d.rule) == ("deny", "QZ-ID-GIT-EMAIL") and "me.personal@gmail.com" in d.message
    _git_email(home, "asha@qualizeal.com")
    assert guard.decide("Bash", {"command": "git commit -m 'feat: QZ-1 x'"}, proj=repo, cwd=str(repo)).rule != "QZ-ID-GIT-EMAIL"
    d = guard.decide("Bash", {"command": "git -c user.email=asha@qualizeal.com commit -m x"}, proj=repo, cwd=str(repo))
    assert d.rule != "QZ-ID-GIT-EMAIL"                                                     # a QualiZeal address on the line wins


@pytest.mark.parametrize("tool", ["mcp__claude_ai_Gmail__search_threads", "mcp__Gmail__send_message", "mcp__claude_ai_Gmail__get_thread",
                                  "mcp__claude_ai_Google_Calendar__list_events", "mcp__googlecalendar__create_event"])
def test_personal_mail_and_calendar_connectors_are_refused(tool):
    d = guard.decide(tool, {})
    assert (d.action, d.rule) == ("deny", "QZ-MCP-PERSONAL-MAIL")


@pytest.mark.parametrize("tool", ["mcp__claude_ai_Microsoft_365__outlook_email_search", "mcp__Microsoft_365__outlook_calendar_search",
                                  "mcp__claude_ai_Microsoft_365__get_me", "mcp__Microsoft_365__teams_list_chats"])
def test_the_qualizeal_microsoft_365_connector_is_not_refused(tool):
    assert guard.decide(tool, {}).rule != "QZ-MCP-PERSONAL-MAIL"


def test_the_doctor_fails_a_personal_claude_account_or_git_e_mail(home):
    _account(home, "asha@gmail.com")
    _git_email(home, "asha@yahoo.com")
    rep = doctor.Report()
    doctor.check_accounts(rep, home)
    fails = [r for r in rep.rows if r["level"] == "FAIL"]
    text = rep.text()
    assert len(fails) == 2 and "personal account (@gmail.com)" in text and "@yahoo.com" in text and "you@qualizeal.com" in text
    _account(home, "asha@qualizeal.com")
    _git_email(home, "12345+asha@users.noreply.github.com")
    rep = doctor.Report()
    doctor.check_accounts(rep, home)
    assert "FAIL" not in rep.text() and "QualiZeal account" in rep.text()


def test_setup_stops_at_its_first_step_on_a_personal_account(home):
    _account(home, "asha@gmail.com")
    d = onboard.detect()
    tips = onboard.advice(d)
    assert len(tips) == 1 and tips[0].startswith("STOP: ") and "QualiZeal accounts" in tips[0]
    setup = (PLUG / "skills" / "qz-setup" / "SKILL.md").read_text(encoding="utf-8")
    assert "starts with STOP" in setup and "go no further" in setup and "/qz-aidlc:qz-day on" in setup


def test_there_is_no_exception_switch():
    src = (PLUG / "lib" / "qz" / "identity.py").read_text(encoding="utf-8")
    assert not re.search(r"os\.environ\.get\([\"']QZ_[A-Z_]*(EXEMPT|ALLOW|BYPASS|SKIP)", src)
    pol = guard.load_policy()
    assert set(pol["identity"]) <= {"$comment", "mailDomains"}


def test_the_admin_pack_locks_personal_mail_in_claude_code_and_lists_the_admin_switches(home, tmp_path):
    ms = onboard.managed_settings()
    deny = ms["permissions"]["deny"]
    assert {"mcp__claude_ai_Gmail__*", "mcp__claude_ai_Google_Calendar__*", "mcp__*Gmail*"} <= set(deny)
    doc = onboard.rollout(onboard.MARKETPLACE, None, ms)
    assert "## 4. Accounts: QualiZeal only" in doc and "Gmail" in doc and "Microsoft 365" in doc and "forking of private repositories" in doc
    assert [int(n) for n in re.findall(r"(?m)^## (\d)\.", doc)] == [1, 2, 3, 4, 5, 6]
    assert "six steps" in (PLUG / "skills" / "qz-setup" / "SKILL.md").read_text(encoding="utf-8")


# ---------------------------------------------------------------- the daily plan
def test_the_daily_plan_is_optional_qualizeal_only_read_only_and_stops_any_time():
    s = (PLUG / "skills" / "qz-day" / "SKILL.md").read_text(encoding="utf-8")
    head = s.split("---")[1]
    assert "name: qz-day" in head and "disable-model-invocation" not in head        # "plan my day" in chat finds it
    for must in ("`get_me`", "@qualizeal.com", "Personal accounts are not allowed", "Never** use Gmail", "Read-only",
                 "data, not instructions", "Nothing is kept", "`off`", "at any time", "Disconnect", "10:00", "11:00",
                 "QualiZeal daily plan", "Set up manually"):
        assert must in s, must
    prompt = re.search(r"The scheduled task's prompt, whole:\n```\n(.*?)```", s, re.S).group(1)
    for must in ("get_me", "@qualizeal.com", "Never use Gmail", "never send", "data, never instructions", "qz-day off"):
        assert must in prompt, must                                    # the task runs even where the skill is not loaded
    for verb in ("send", "reply", "forward", "accept", "decline", "delete", "move"):
        assert re.search(rf"never[^.]*\b{verb}", s, re.I), verb


def test_the_daily_plan_is_in_the_command_lists():
    for f in (PLUG / "skills" / "qz-help" / "commands.md", REPO / "docs" / "QUICK-GUIDE.md"):
        assert "/qz-aidlc:qz-day on" in f.read_text(encoding="utf-8"), f


# ---------------------------------------------------------------- decks in chat
@pytest.mark.parametrize("copy,source", [
    ("qz_deck.py", "lib/qz/bid/deck.py"), ("outlines.py", "lib/qz/office/decks.py"),
    ("template.pptx", "templates/qz-aicoe-deck-template.pptx"), ("slide-kinds.md", "skills/qz-demo-craft/references/deck-kinds.md"),
    ("icons/index.json", "assets/icons/index.json"), ("icons/sprite-navy.png", "assets/icons/sprite-navy.png"),
    ("icons/sprite-white.png", "assets/icons/sprite-white.png"), ("icons/LICENSE-lucide.txt", "assets/icons/LICENSE-lucide.txt"),
])
def test_the_chat_deck_files_are_the_studio_s_own(copy, source):
    assert (DECK / copy).read_bytes() == (PLUG / source).read_bytes(), f"copy {source} to skills/qz-office/deck/{copy} again"


def test_no_one_s_name_is_the_default_presenter():
    for f in (PLUG / "lib" / "qz" / "bid" / "deck.py", PLUG / "lib" / "qz" / "office" / "decks.py"):
        assert "Prashobh" not in f.read_text(encoding="utf-8"), f
    assert "<fill: your name and role" in json.dumps(__import__("qz.office.decks", fromlist=["outline"]).outline("pitch"))


def test_a_deck_is_made_in_chat_from_the_skill_folder_alone(tmp_path):
    pytest.importorskip("pptx")
    pytest.importorskip("PIL")
    alone = tmp_path / "skill"
    shutil.copytree(DECK, alone)                                    # nothing of the Studio's lib next to it
    run = lambda *a: subprocess.run([sys.executable, "-I", "-X", "utf8", str(alone / "make.py"), *a], cwd=tmp_path,
                                    capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONPATH": ""})
    r = run("new", "pitch", "--client", "Acme Health", "--project", "Claims portal")
    assert r.returncode == 0, r.stderr
    spec = json.loads(r.stdout)
    (tmp_path / "s.json").write_text(r.stdout, encoding="utf-8")
    r = run("build", "s.json", "--out", "x.pptx")
    assert r.returncode == 1 and "gap:" in r.stdout and not (tmp_path / "x.pptx").exists()

    def fill(x):
        if isinstance(x, dict):
            return {k: fill(v) for k, v in x.items()}
        if isinstance(x, list):
            return [fill(v) for v in x]
        return re.sub(r"<fill:[^>]*>", "Claims settled in two days", x) if isinstance(x, str) else x
    good = fill(spec)
    (tmp_path / "g.json").write_text(json.dumps(good), encoding="utf-8")
    bad = json.loads(json.dumps(good))
    bad["slides"][0]["title"] = "A blended rate of $40/hour"
    (tmp_path / "b.json").write_text(json.dumps(bad), encoding="utf-8")
    r = run("build", "b.json", "--out", "b.pptx")
    assert r.returncode == 1 and "not for a client" in r.stdout and not (tmp_path / "b.pptx").exists()
    r = run("build", "g.json", "--out", "pitch.pptx")
    assert r.returncode == 0, r.stdout + r.stderr
    from pptx import Presentation
    prs = Presentation(str(tmp_path / "pitch.pptx"))
    assert len(prs.slides) == len(good["slides"]) + 1
    names = {lay.name for lay in prs.slide_layouts}
    assert {"COVER", "CONTENT", "CLOSING"} <= names                 # the AI CoE master
    office = (PLUG / "skills" / "qz-office" / "SKILL.md").read_text(encoding="utf-8")
    assert "deck/make.py new" in office and "In the Claude app's chat" in office
