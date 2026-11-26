"""1.13.0: the comparison with AWS AI-DLC. docs/COMPARISON.md says, capability by capability, where the Studio and AWS
AI-DLC stand and which is ahead; `qz comparison` checks each row the way `qz controls` checks a controls table, so the
page can never claim what the tests do not show: each Studio claim names a test that exists, each AWS claim is in
AWS's own words at the pinned release (or is a term its documents never use), a row where AWS is ahead quotes AWS,
the counts match the rows, and a new pin reopens the page. AWS's repository is read as data and never run.

Set QZ_AWS_AIDLC_SRC to a checkout of awslabs/aidlc-workflows at the pinned release to check AWS's side of the real
page here too; CI does that in its own job."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "plugins" / "qz-aidlc"
sys.path.insert(0, str(ROOT / "lib"))
from qz import aidlc_engine  # noqa: E402
from qz.auditkit import compare, controls  # noqa: E402

PIN = aidlc_engine.pin()["version"]
HEAD = "| ID | Capability | QualiZeal AI-DLC Studio | AWS AI-DLC {v} | Ahead | Evidence |\n|---|---|---|---|---|---|\n"


def make(tmp: Path, rows: list[str], version: str = PIN, count: str | None = None, readme: str | None = None) -> Path:
    """A project with a comparison page, a README that links to it, and a test file the rows can cite."""
    root = tmp / "studio"
    (root / "docs").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "tests" / "test_x.py").write_text("def test_it_works():\n    assert True\n\n\nasync def test_it_waits():\n    pass\n", encoding="utf-8")
    ahead = [r.split("|")[5].strip() for r in rows]
    count = count or (f"Of {len(rows)} capabilities, the Studio is ahead on {ahead.count('Studio')}, AWS on {ahead.count('AWS')}, "
                      f"and they are even on {ahead.count('Even')}.")
    (root / compare.FILE).write_text(f"# Compared\n\n{count}\n\n{HEAD.format(v=version)}" + "\n".join(rows) + "\n", encoding="utf-8")
    (root / "README.md").write_text(readme if readme is not None else f"See [the comparison]({compare.FILE}).\n", encoding="utf-8")
    return root


def aws(tmp: Path, version: str = PIN) -> Path:
    """A stand-in checkout of AWS's repository at one release."""
    d = tmp / "aws"
    (d / "docs" / "guide").mkdir(parents=True)
    (d / "CHANGELOG.md").write_text(f"# Changelog\n\n## [{version}] - 2026-11-25\n\n* Runs on all seven\n  harnesses.\n\n## [1.0.0] - 2026-01-01\n", encoding="utf-8")
    (d / "README.md").write_text("# AI-DLC - one core, many harnesses\n", encoding="utf-8")
    (d / "docs" / "guide" / "profiles.md").write_text("An adaptive composer proposes a route.\n", encoding="utf-8")
    (tmp / "secret.md").write_text("one core, many harnesses\n", encoding="utf-8")
    return d


GOOD = ["| C1 | Tools | Seven, with a kit | Seven from one core | AWS | `test:tests/test_x.py::test_it_works` `aws:README.md#one core, many harnesses` |",
        "| C2 | Evals | A gold set that fails the build | None in its docs | Studio | `test:tests/test_x.py::test_it_waits` `aws-none:gold set` |",
        "| C3 | Profiles | Ten, picked by rule | A composer | Even | `file:tests/test_x.py` `aws:docs/guide/profiles.md#adaptive   composer` |"]


def test_the_studios_own_page_proves_every_claim_it_makes(monkeypatch):
    src = os.environ.get("QZ_AWS_AIDLC_SRC")
    x = compare.audit(REPO, Path(src) if src else None)
    assert len(x["rows"]) >= 20 and sum(x["tally"].values()) == len(x["rows"])
    assert x["tally"]["AWS"] >= 1, "where AWS is ahead, the page must say so"
    assert not [r for r in x["rows"] if r["status"] == "fail"], [(r["id"], r["problems"]) for r in x["rows"] if r["status"] == "fail"]
    assert all(r["proof"] for r in x["rows"] if r["ahead"] != "AWS")       # every Studio claim names what proves it
    if src:
        assert x["ok"], x["insights"]
    else:
        assert x["insights"] == [f"AWS's side was not checked: pass --aws with a checkout of awslabs/aidlc-workflows at v{PIN} (nothing in it is run)."]
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert compare.FILE in readme and compare.TALLY.search(" ".join(readme.split()))


def test_every_row_is_proved_on_both_sides(tmp_path):
    x = compare.audit(make(tmp_path, GOOD), aws(tmp_path))
    assert x["ok"], x["insights"]
    assert x["verdict"] == "3 OF 3 ROWS PROVED (STUDIO AHEAD 1, AWS AHEAD 1, EVEN 1)"
    assert x["tally"] == {"Studio": 1, "AWS": 1, "Even": 1} and x["aws_release"] == PIN


def test_a_studio_claim_whose_test_is_gone_fails_the_page(tmp_path):
    rows = [GOOD[0], GOOD[1].replace("test_it_waits", "test_it_was_deleted"), GOOD[2].replace("file:tests/test_x.py", "file:tests/gone.py")]
    x = compare.audit(make(tmp_path, rows), aws(tmp_path))
    bad = {r["id"]: r["problems"] for r in x["rows"] if r["status"] == "fail"}
    assert bad == {"C2": ["tests/test_x.py defines no test test_it_was_deleted"], "C3": ["none of tests/gone.py exists"]}
    assert not x["ok"] and x["verdict"].startswith("1 OF 3 ROWS PROVED")


def test_aws_is_read_in_its_own_words_at_the_pinned_release(tmp_path):
    root = make(tmp_path, GOOD)
    a = aws(tmp_path)
    x = {r["id"]: r for r in compare.audit(root, a)["rows"]}
    assert x["C1"]["proof"][-1] == 'AWS README.md: "one core, many harnesses"' and x["C2"]["proof"][-1] == 'AWS\'s docs never say "gold set"'
    (a / "docs" / "guide" / "evals.md").write_text("Keep a Gold Set of cases.\n", encoding="utf-8")
    wrong = [GOOD[0].replace("one core, many harnesses", "one core, eight harnesses"), GOOD[1],
             GOOD[2].replace("docs/guide/profiles.md", "../secret.md").replace("adaptive   composer", "one core")]
    x = {r["id"]: r["problems"] for r in compare.audit(make(tmp_path / "2", wrong), a)["rows"]}
    assert x == {"C1": ["AWS's README.md does not say \"one core, eight harnesses\""], "C2": ["AWS's docs do say \"gold set\""],
                 "C3": ["AWS's repository has no ../secret.md"]}
    old = compare.audit(root, aws(tmp_path / "3", "1.0.0"))               # a checkout of another release checks nothing
    assert not old["ok"] and not old["aws_checked"] and all(r["status"] == "unchecked" for r in old["rows"])
    assert old["insights"][0] == f"The checkout of AWS's repository is at 1.0.0, not the pinned {PIN}: check out v{PIN}."


def test_aws_ahead_needs_aws_words_and_every_other_row_needs_the_studios_proof(tmp_path):
    rows = ["| C1 | Tools | Seven | Seven | AWS | `aws-none:eight harnesses` |",
            "| C2 | Evals | A gold set | None | Studio | `aws-none:gold set` |",
            "| C3 | Profiles | Ten | A composer | Even | `test:tests/test_x.py::test_it_works` |",
            "| C3 | Again | One | One | Better | `test:tests/test_x.py::test_it_works` `aws-none:x` |"]
    x = {(r["id"], r["capability"]): r["problems"] for r in compare.audit(make(tmp_path, rows, count="Of 4 capabilities, the Studio is ahead on 1, AWS on 1, and they are even on 1."), aws(tmp_path))["rows"]}
    assert x[("C1", "Tools")] == ["says AWS is ahead without AWS's own words: add `aws:<path>#<words>`"]
    assert x[("C2", "Evals")] == ["names no proof of the Studio's side: add `test:`, `gold:`, `file:` or `check:` items"]
    assert x[("C3", "Profiles")] == ["names no proof of AWS's side: add `aws:<path>#<words>` or `aws-none:<term>`"]
    assert x[("C3", "Again")] == ["needs an ID of its own", "Ahead must be Studio, AWS or Even, not 'Better'"]


def test_a_new_pin_reopens_the_page_and_the_counts_must_match_the_rows(tmp_path, monkeypatch):
    root = make(tmp_path, GOOD, count="Of 3 capabilities, the Studio is ahead on 2, AWS on 1, and they are even on 0.",
                readme=f"See {compare.FILE}. Of 4 capabilities, the Studio is ahead on 1, AWS on 1, and they are even on 1.\n")
    a = aws(tmp_path)
    ins = compare.audit(root, a)["insights"]
    assert ins == [f"{compare.FILE} says \"Of 3 capabilities, the Studio is ahead on 2, AWS on 1, and they are even on 0\", but the rows make 3: Studio 1, AWS 1, even 1.",
                   "README.md says \"Of 4 capabilities, the Studio is ahead on 1, AWS on 1, and they are even on 1\", but the rows make 3: Studio 1, AWS 1, even 1."]
    monkeypatch.setattr(aidlc_engine, "pin", lambda: {"version": "9.9.9"})
    x = compare.audit(make(tmp_path / "2", GOOD), a)
    assert not x["ok"] and x["insights"][0].startswith(f"The AWS column names {PIN}, but the Studio pins 9.9.9: read the release's notes")
    (root / "README.md").write_text("No link here.\n", encoding="utf-8")
    monkeypatch.undo()
    assert "The README does not link to docs/COMPARISON.md." in compare.audit(root, a)["insights"]


def test_the_command_line_gate_needs_both_sides(tmp_path):
    root, a = make(tmp_path, GOOD), aws(tmp_path)
    q = [sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "scripts" / "qz.py"), "comparison", str(root)]
    r = subprocess.run([*q, "--aws", str(a), "--gate", "--json"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and json.loads(r.stdout)["ok"]
    r = subprocess.run([*q, "--gate"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 1 and "AWS'S SIDE NOT CHECKED" in r.stdout and "| C2 | Evals | Studio | UNCHECKED |" in r.stdout


@pytest.mark.parametrize("name,src,ok", [
    ("test_it_works", "def test_it_works():\n", True), ("test_it_waits", "  async def test_it_waits(x):\n", True),
    ("test_it_works", "def test_it_works_too():\n", False), ("adds two numbers", "it('adds two numbers', () => {})\n", True),
    ("TestAdd", "func TestAdd(t *testing.T) {\n", True), ("ShouldAdd", "public void ShouldAdd() {\n", True)])
def test_a_controls_table_can_name_a_test_as_its_proof(tmp_path, name, src, ok):
    f = tmp_path / ("t.py" if "def " in src else "t.spec")
    f.write_text(src, encoding="utf-8")
    assert controls.found(tmp_path, "test", f"{f.name}::{name}", set())[0] is ok
    assert controls.found(tmp_path, "test", "missing.py::test_x", set()) == (False, "no test file missing.py")
