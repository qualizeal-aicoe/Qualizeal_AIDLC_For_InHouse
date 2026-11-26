"""1.13.0: sensors and `qz trace`. A seeded project where each kind of gap is found and named (a criterion no design
names, no test case, no gold case, no control for a criterion about money, no commit; a record missing a section; a
result with no source; a lint failure), a clean project that passes every sensor, and a sensor a team makes blocking
at a gate stopping that gate's approval with what to fix."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
sys.path.insert(0, str(ROOT / "lib"))
from qz import ledger, sensors, workflows as W  # noqa: E402

STORY = {"story": {"key": "QZ-7", "title": "Refund export", "acceptance": [
    {"id": "AC-1", "text": "The export lists every order of the chosen month with its total."},
    {"id": "AC-2", "text": "A refund above 300.00 waits for an approver before it is paid."},
    {"id": "AC-3", "text": "The export file is named after the month it covers."}]},
    "cases": [
        {"id": "TC-QZ7-01", "title": "A month's orders", "ac": ["AC-1"], "type": "positive", "priority": "P1", "automation": "automated", "script": "tests/test_export.py"},
        {"id": "TC-QZ7-02", "title": "A large refund waits", "ac": ["AC-2"], "type": "negative", "priority": "P1", "automation": "candidate"},
        {"id": "TC-QZ7-03", "title": "The file name", "ac": ["AC-3"], "type": "positive", "priority": "P2", "automation": "candidate"}]}


def _git(root: Path, *a: str) -> None:
    subprocess.run(["git", "-c", "user.name=Ana", "-c", "user.email=ana@example.com", "-c", "commit.gpgsign=false", *a], cwd=root, check=True, capture_output=True)


def clean(root: Path) -> Path:
    """A project where every criterion is traced, every record complete and every result sourced."""
    (root / "tests" / "qz").mkdir(parents=True)
    (root / "tests" / "qz" / "QZ-7.json").write_text(json.dumps(STORY, indent=2), encoding="utf-8")
    (root / "tests" / "test_export.py").write_text('def test_month():  # TC-QZ7-01\n    assert True\n', encoding="utf-8")
    (root / "docs" / "QZ-7").mkdir(parents=True)
    (root / "docs" / "QZ-7" / "requirements.md").write_text("# QZ-7\n\n## Acceptance criteria\n\nAC-1, AC-2 and AC-3 as in Jira.\n", encoding="utf-8")
    (root / "docs" / "QZ-7" / "functional-design.md").write_text(
        "# Design\n\n## Decision\n\nAC-1: one query per month. AC-2: the approval queue. AC-3: the file name from the month.\n\n"
        "## Risks\n\nA long month is slow.\n", encoding="utf-8")
    (root / "docs" / "QZ-7" / "test-design.md").write_text(
        "# Test design\n\n## Approach\n\nBoundaries at 300.00.\n\n## Cases\n\nTC-QZ7-01 to 03.\n\n## Results\n\n"
        "- 3 of 3 cases passed: [the report](../../tests/test_export.py)\n", encoding="utf-8")
    (root / "evals").mkdir()
    (root / "evals" / "gold.jsonl").write_text("\n".join(json.dumps(c) for c in [
        {"id": "month-export", "input": {"message": "Export March"}, "trace": ["QZ-7:AC-1"], "checks": []},
        {"id": "big-refund-waits", "input": {"message": "Refund 450.00"}, "trace": ["QZ-7:AC-2"], "checks": []},
        {"id": "file-name", "input": {"message": "Export April"}, "trace": ["QZ-7/AC-3"], "checks": []}]) + "\n", encoding="utf-8")
    (root / "docs" / "controls.md").write_text("| ID | Control | EU AI Act | OWASP LLM | NIST AI RMF | Evidence |\n|---|---|---|---|---|---|\n"
                                               "| C-1 | A refund over the limit waits for an approver (QZ-7:AC-2) | Art. 14 | LLM06 | MANAGE | `gold:big-refund-waits` |\n",
                                               encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "feat: QZ-7 the refund export")
    return root


def test_a_clean_project_passes_every_sensor(tmp_path):
    root = clean(tmp_path)
    for r in sensors.run(root, ["trace", "sections", "claims"]):
        assert r["ok"], (r["sensor"], r["gaps"])
    t = sensors.trace(root)
    assert t["verdict"] == "3 OF 3 CRITERIA TRACED"
    row = {r["ac"]: r["cells"] for r in t["rows"]}
    assert row["AC-1"]["test"]["automated"] == ["TC-QZ7-01 in tests/test_export.py"]
    assert row["AC-2"]["control"]["state"] == "ok" and row["AC-1"]["control"]["state"] == "n/a" and row["AC-3"]["control"]["state"] == "n/a"


def test_each_kind_of_gap_is_found_and_named(tmp_path):
    root = clean(tmp_path)
    d = (root / "docs" / "QZ-7" / "functional-design.md")
    d.write_text(d.read_text(encoding="utf-8").replace("AC-3: the file name from the month.", "").replace("## Risks\n\nA long month is slow.\n", ""), encoding="utf-8")
    story = json.loads((root / "tests" / "qz" / "QZ-7.json").read_text(encoding="utf-8"))
    story["cases"] = [c for c in story["cases"] if c["id"] != "TC-QZ7-03"]
    (root / "tests" / "qz" / "QZ-7.json").write_text(json.dumps(story), encoding="utf-8")
    g = root / "evals" / "gold.jsonl"
    g.write_text("\n".join(x for x in g.read_text(encoding="utf-8").splitlines() if "file-name" not in x) + "\n", encoding="utf-8")
    (root / "docs" / "controls.md").write_text("| ID | Control | Evidence |\n|---|---|---|\n", encoding="utf-8")
    (root / "docs" / "QZ-7" / "requirements.md").write_text("# QZ-7\n\nAs in Jira.\n", encoding="utf-8")
    t = root / "docs" / "QZ-7" / "test-design.md"
    t.write_text(t.read_text(encoding="utf-8") + "- 12 of 12 checks passed on the staging copy\n", encoding="utf-8")
    gaps = {(x["ac"], x["column"]): x["why"] for x in sensors.trace(root)["gaps"]}
    assert gaps == {("AC-3", "design"): "no design record names it",
                    ("AC-3", "test"): "no test case traces to it",
                    ("AC-3", "gold"): 'no gold case names QZ-7:AC-3 in "trace"',
                    ("AC-2", "control"): "it is about money, data, access or approval, and no row of docs/controls.md names QZ-7:AC-2"}
    sec = {(x["file"], x["why"]) for x in sensors.sections(root)["gaps"]}
    assert sec == {("docs/QZ-7/functional-design.md", "no section for risk or trade-?off or consequence"),
                   ("docs/QZ-7/requirements.md", "no section for acceptance criteria or acceptance")}
    cl = sensors.claims(root)["gaps"]
    assert len(cl) == 1 and cl[0]["file"] == "docs/QZ-7/test-design.md" and "12 of 12 checks passed" in cl[0]["why"]
    other = tmp_path / "other"
    other.mkdir()
    (other / "tests" / "qz").mkdir(parents=True)
    (other / "tests" / "qz" / "QZ-7.json").write_text(json.dumps(STORY), encoding="utf-8")
    _git(other, "init", "-q")
    assert ("AC-1", "code") in {(x["ac"], x["column"]) for x in sensors.trace(other)["gaps"]}          # no commit names QZ-7


@pytest.mark.skipif(not shutil.which("ruff"), reason="ruff is not installed here")
def test_the_projects_own_lint_is_a_sensor(tmp_path):
    root = clean(tmp_path)
    (root / "pyproject.toml").write_text("[project]\nname = 'x'\nversion = '0'\n\n[tool.ruff]\n", encoding="utf-8")
    (root / "export.py").write_text("import os\n", encoding="utf-8")
    r = sensors.lint(root)
    assert not r["ok"] and r["gaps"][0]["check"] == "python lint"
    (root / "export.py").write_text("X = 1\n", encoding="utf-8")
    assert sensors.lint(root)["ok"]


def test_a_project_with_no_lint_has_nothing_to_fail(tmp_path):
    r = sensors.lint(clean(tmp_path))
    assert r["ok"] and r["verdict"] == "THE PROJECT HAS NO LINT OR TYPE CHECK"


def test_a_blocking_sensor_stops_its_gate_and_says_what_to_fix(tmp_path, monkeypatch):
    root = clean(tmp_path)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    (root / ".qz").mkdir(exist_ok=True)
    (root / ".qz" / "sensors.json").write_text(json.dumps({"block": {"trace": ["design"]}}), encoding="utf-8")
    d = root / "docs" / "QZ-7" / "functional-design.md"
    good = d.read_text(encoding="utf-8")
    d.write_text(good.replace("AC-3: the file name from the month.", ""), encoding="utf-8")
    led = ledger.start_run(root, "build", "QZ-7")
    W.record(root, led, "refactor", by="rule", why="refactor")
    r = W.approve(root, led, "design", "The design is approved")
    assert not r["ok"] and "trace (2 OF 3 CRITERIA TRACED)" in r["why"] and "QZ-7 AC-3 design: no design record names it" in r["why"]
    assert sensors.blocking(root, "merge") == []                        # blocking only where the team said
    d.write_text(good, encoding="utf-8")
    assert W.approve(root, led, "design", "The design is approved")["ok"]


def test_the_command_line(tmp_path):
    root = clean(tmp_path)
    q = [sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "scripts" / "qz.py")]
    r = subprocess.run([*q, "trace", str(root), "--gate"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "| QZ-7 | AC-2 | yes | yes | yes | yes | yes |" in r.stdout
    (root / "docs" / "controls.md").unlink()
    r = subprocess.run([*q, "trace", str(root), "--gate"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 1 and "QZ-7 AC-2, control" in r.stdout
    r = subprocess.run([*q, "sensors", str(root), "--only", "sections,claims"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "## sections: 3 OF 3 RECORDS COMPLETE" in r.stdout and "## claims: 1 OF 1 CLAIMS SOURCED" in r.stdout
