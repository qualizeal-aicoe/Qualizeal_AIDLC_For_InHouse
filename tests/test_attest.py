"""1.14.0: proof of what was reviewed. A person's gate approval records a receipt in the audit chain: the commit and
the SHA-256 of each file the approval covers. `qz attest` says, for each file a commit changed, whether the bytes that
landed are bytes a receipt approved, names a file edited after its approval and one nobody reviewed, and trusts no
receipt in a broken chain."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
sys.path.insert(0, str(ROOT / "lib"))
from qz import attest as A, audit, guard, ledger, workflows as W  # noqa: E402


def git(proj: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=proj, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


@pytest.fixture()
def proj(tmp_path, monkeypatch):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "ana@example.com")
    git(tmp_path, "config", "user.name", "Ana")
    git(tmp_path, "config", "commit.gpgsign", "false")
    (tmp_path / ".gitignore").write_text(".qz/\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Refunds\n", encoding="utf-8")
    (tmp_path / "old.md").write_text("Retired.\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "chore: QZ-0 start")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    return tmp_path


def run(proj: Path) -> dict:
    led = ledger.start_run(proj, "build", "QZ-11", "Refund export")
    W.record(proj, led, "feature", by="rule", why="add a refund export")
    return led


def commit(proj: Path, msg: str = "feat: QZ-11 refund export") -> str:
    git(proj, "add", "-A")
    git(proj, "commit", "-q", "-m", msg)
    return git(proj, "rev-parse", "HEAD")


def test_a_reviewed_change_lands_as_approved(proj):
    led = run(proj)
    (proj / "docs").mkdir()
    (proj / "docs" / "requirements.md").write_text("# Refund export\n\nAC-1: a CSV of the day's refunds.\n", encoding="utf-8")
    (proj / "README.md").write_text("# Refunds\n\nExports the day's refunds.\n", encoding="utf-8")
    (proj / "old.md").unlink()
    r = W.approve(proj, led, "requirements", "The criteria are right")
    assert r["ok"] and r["receipt"]["files"] == 3 and led["gate_approvals"][-1]["receipt"] == r["receipt"]
    sha = commit(proj)
    x = A.attest(proj)
    assert x["ok"] and x["commit"] == sha and x["verdict"] == "3 OF 3 FILES APPROVED AS THEY LANDED"
    assert {f["path"]: f["status"] for f in x["files"]} == {"README.md": "approved", "docs/requirements.md": "approved", "old.md": "approved"}
    gone = next(f for f in x["files"] if f["path"] == "old.md")
    assert gone["sha256"] is None and gone["approved_sha256"] is None           # approved as a deletion
    assert all(f["gate"] == "requirements" and f["by"] == "ana@example.com" and f["when"] for f in x["files"])
    events = [json.loads(line)["event"] for line in audit.chain_file(proj).read_text(encoding="utf-8").splitlines()]
    assert events[-2:] == ["GATE_APPROVED", "REVIEW_RECEIPT"]


def test_an_approval_where_git_writes_crlf_matches_the_commit(proj):
    git(proj, "config", "core.autocrlf", "true")                       # as Git for Windows sets it: CRLF on disk, LF stored
    led = run(proj)
    (proj / "README.md").write_bytes(b"# Refunds\r\n\r\nExports the day's refunds.\r\n")
    assert W.approve(proj, led, "requirements", "Approved as written")["ok"]
    commit(proj)
    assert A.attest(proj)["ok"], A.attest(proj)["files"]
    assert A.as_stored(proj, ["README.md"])["README.md"] == b"# Refunds\n\nExports the day's refunds.\n"


def test_a_file_edited_after_approval_and_one_nobody_reviewed_are_named(proj):
    led = run(proj)
    (proj / "README.md").write_text("# Refunds\n\nExports the day's refunds.\n", encoding="utf-8")
    assert W.approve(proj, led, "requirements", "Approved as written")["ok"]
    (proj / "README.md").write_text("# Refunds\n\nExports every refund, and deletes them.\n", encoding="utf-8")
    (proj / "export.py").write_text("print('refunds')\n", encoding="utf-8")
    commit(proj)
    x = A.attest(proj)
    rows = {f["path"]: f for f in x["files"]}
    assert not x["ok"] and x["verdict"] == "0 OF 2 FILES APPROVED AS THEY LANDED"
    assert rows["README.md"]["status"] == "changed after approval" and rows["README.md"]["approved_sha256"] != rows["README.md"]["sha256"]
    assert rows["export.py"]["status"] == "not reviewed" and rows["export.py"]["receipt"] is None
    assert W.approve(proj, led, "design", "Reviewed the change as it now stands")["ok"]      # a later approval covers it
    assert A.attest(proj)["ok"]


def test_the_receipt_covers_uncommitted_work_and_not_the_studios_own_files(proj):
    base = git(proj, "rev-parse", "--short=12", "HEAD")
    (proj / "README.md").write_text("# Refunds\n\nStaged.\n", encoding="utf-8")
    git(proj, "add", "README.md")
    (proj / "notes.md").write_text("Not yet added.\n", encoding="utf-8")
    (proj / ".qz").mkdir(exist_ok=True)
    (proj / ".qz" / "scratch.json").write_text("{}", encoding="utf-8")
    files = A.covered(proj, base)
    assert set(files) == {"README.md", "notes.md"} and all(len(v) == 64 for v in files.values())
    assert A.fingerprint(files) == A.fingerprint(dict(reversed(list(files.items()))))       # order does not matter


def test_a_receipt_in_a_broken_chain_or_an_altered_committed_one_is_not_trusted(proj, tmp_path):
    led = run(proj)
    (proj / "README.md").write_text("# Refunds\n\nReviewed.\n", encoding="utf-8")
    assert W.approve(proj, led, "requirements", "Approved")["ok"]
    commit(proj)
    chain = audit.chain_file(proj)
    lines = chain.read_text(encoding="utf-8").splitlines()
    rec = json.loads(lines[-1])
    rec["by"] = "someone.else@example.com"
    lines[-1] = json.dumps(rec)
    chain.write_text("\n".join(lines) + "\n", encoding="utf-8")
    x = A.attest(proj)                                    # the committed receipt still holds, but this machine's chain was changed
    assert not x["ok"] and x["verdict"] == "NOT TRUSTED: THE AUDIT CHAIN IS BROKEN" and x["files"][0]["source"] == "repository"
    kept = proj / A.RECEIPTS
    lines = kept.read_text(encoding="utf-8").splitlines()
    rec = json.loads(lines[-1])
    rec["files"]["export.py"] = rec["files"]["README.md"]                 # widened by hand, without its digest
    lines[-1] = json.dumps(rec)
    kept.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (proj / "export.py").write_text("# Refunds\n\nReviewed.\n", encoding="utf-8")
    commit(proj, "feat: QZ-11 the export")
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", str(proj), str(clone))
    x = A.attest(clone)
    assert not x["ok"] and x["verdict"] == "NOT TRUSTED: A COMMITTED RECEIPT WAS ALTERED" and x["receipts"]["altered"] == 1
    assert [(f["path"], f["status"]) for f in x["files"]] == [("export.py", "untrusted")]


def test_a_fresh_clone_or_ci_attests_from_the_committed_receipts(proj, tmp_path):
    led = run(proj)
    (proj / "README.md").write_text("# Refunds\n\nExports the day's refunds.\n", encoding="utf-8")
    r = W.approve(proj, led, "requirements", "The criteria are right")
    assert r["receipt"]["kept"] == A.RECEIPTS
    sha = commit(proj)
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", str(proj), str(clone))
    x = A.attest(clone, sha)
    assert x["ok"] and x["receipts"] == {"audit chain": 0, "repository": 1, "altered": 0}
    assert [(f["path"], f["status"], f["source"]) for f in x["files"]] == [("README.md", "approved", "repository")]   # the receipts file is not a file to approve
    for cmd in ("echo '{}' >> docs/reviews/receipts.jsonl", "sed -i s/ana/bob/ docs/reviews/receipts.jsonl", "rm docs/reviews/receipts.jsonl"):
        d = guard.decide("Bash", {"command": cmd}, proj)
        assert d.action == "deny" and d.rule == "QZ-RECORDS-WRITE", cmd
    assert guard.decide("Write", {"file_path": str(proj / A.RECEIPTS), "content": "{}"}, proj).rule == "QZ-WR-PATH"
    assert guard.decide("Bash", {"command": "git add docs/reviews/receipts.jsonl README.md"}, proj).action is None


def test_the_command_line(proj):
    led = run(proj)
    (proj / "README.md").write_text("# Refunds\n\nReviewed.\n", encoding="utf-8")
    assert W.approve(proj, led, "requirements", "Approved")["ok"]
    first = commit(proj)
    q = [sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "scripts" / "qz.py"), "attest"]
    r = subprocess.run([*q, "--gate", "--json"], cwd=proj, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and json.loads(r.stdout)["ok"], r.stdout + r.stderr
    (proj / "export.py").write_text("print('refunds')\n", encoding="utf-8")
    commit(proj, "feat: QZ-11 the export itself")
    r = subprocess.run([*q, "--gate"], cwd=proj, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 1 and "| export.py | NOT REVIEWED |" in r.stdout and "What this rests on" in r.stdout
    r = subprocess.run([*q, "HEAD", "--base", first, "--json"], cwd=proj, capture_output=True, text=True, encoding="utf-8")
    assert [f["path"] for f in json.loads(r.stdout)["files"]] == ["export.py"]
    r = subprocess.run([*q, "no-such-commit"], cwd=proj, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 2 and "Not attested: no commit 'no-such-commit'" in r.stderr
