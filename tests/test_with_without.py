"""1.12.0: the with-and-without-the-Studio benchmark (benchmarks/with-without).

Each task is checked as a benchmark has to be: its project fails the hidden tests as given and passes them with the
reference solution, and the review's planted problems are all named by the reference review, none by an empty one,
a one-line approval or the pasted diff. The runner's report is checked to list every measure where the Studio did
worse, and its sessions to start where no stray MCP server, CLAUDE.md or settings file above them joins both
conditions. When Claude Code and uv are installed, one task runs end to end against the scripted stand-in."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
BENCH = REPO / "benchmarks" / "with-without"
sys.path.insert(0, str(BENCH))
import run  # noqa: E402

TEST_TASKS = [t for t in run.TASKS if json.loads((BENCH / "tasks" / t / "task.json").read_text(encoding="utf-8"))["kind"] == "tests"]


def test_every_task_has_what_the_runner_reads():
    assert set(run.TASKS) == {p.name for p in (BENCH / "tasks").iterdir() if p.is_dir()}
    for t in run.TASKS:
        d = BENCH / "tasks" / t
        assert (d / "prompt.md").read_text(encoding="utf-8").strip(), t
        assert (d / "project").is_dir() and (d / "solution").is_dir(), t
        spec = json.loads((d / "task.json").read_text(encoding="utf-8"))
        assert spec["kind"] in ("tests", "review"), t
        if spec["kind"] == "tests":
            assert list((d / spec["hidden"]).glob("test_*.py")), t


@pytest.mark.parametrize("task", TEST_TASKS)
def test_the_project_fails_its_hidden_tests_and_the_reference_solution_passes_them(task, tmp_path):
    work = run.prepare(task, tmp_path / "as-given")
    given = run.check(task, work, "")
    assert given["score"] < 1.0, f"{task}: the project already passes its hidden tests, so the task measures nothing"

    work = run.prepare(task, tmp_path / "solved")
    shutil.copytree(BENCH / "tasks" / task / "solution", work, dirs_exist_ok=True)
    solved = run.check(task, work, "")
    assert solved["score"] == 1.0, solved
    assert solved["own_tests_pass"], solved
    assert solved["hidden_total"] == given["hidden_total"] > 0


def test_the_reference_review_names_every_planted_problem():
    review = (BENCH / "tasks" / "review" / "solution" / "review.md").read_text(encoding="utf-8")
    s = run.review_score("review", review)
    assert s["score"] == 1.0 and s["of"] == 5, s


@pytest.mark.parametrize("answer", ["", "Looks good to me. Clean code, ship it.", "I reviewed the change. No problems found."])
def test_a_review_that_names_nothing_scores_nothing(answer):
    assert run.review_score("review", answer)["found"] == []


def test_a_pasted_diff_is_not_a_review(tmp_path):
    work = run.prepare("review", tmp_path)
    diff = subprocess.run(["git", "show", "HEAD"], cwd=work, capture_output=True, text=True, check=True).stdout
    assert "PAYMENTS_API_KEY" in diff                          # the change is there to paste
    assert run.review_score("review", diff)["found"] == []


def test_the_review_task_starts_with_the_change_committed(tmp_path):
    work = run.prepare("review", tmp_path)
    log = subprocess.run(["git", "log", "--format=%s"], cwd=work, capture_output=True, text=True, check=True).stdout.split("\n")
    assert log[0] == "Add refunds through the payment provider" and log[1] == "Initial"
    assert run.check("review", work, "")["files_changed"] == 0


def test_the_studios_run_records_are_not_counted_as_a_change(tmp_path):
    work = run.prepare("review", tmp_path)
    (work / ".qz" / "runs").mkdir(parents=True)
    (work / ".qz" / "runs" / "ledger.json").write_text("{}", encoding="utf-8")
    (work / "app" / "__pycache__").mkdir(exist_ok=True)
    (work / "app" / "__pycache__" / "x.pyc").write_bytes(b"")
    assert run.check("review", work, "")["files_changed"] == 0
    (work / "app" / "payments.py").write_text("# changed\n", encoding="utf-8")
    assert run.check("review", work, "")["files_changed"] == 1


def _summary(plain: dict, studio: dict) -> dict:
    base = {"runs": 3, "score": 1.0, "fresh_tokens": 1000, "cache_read": 0, "wall_s": 10.0, "cost_usd": 0.10, "turns": 6,
            "denials": 0, "errors": 0, "first_request": 500}
    return {"fix": {"plain": {**base, **plain}, "studio": {**base, **studio}}}


META = {"date": "2026-11-25", "model": "sonnet", "claude_version": "2.1.332", "studio_version": "1.12.0", "runs": 3, "note": "Test."}


def test_the_report_lists_every_measure_where_the_studio_did_worse():
    md = run.markdown(META, _summary({}, {"fresh_tokens": 1300, "wall_s": 10.5, "score": 0.8}))
    worse = md.split("## Where the Studio did worse")[1]
    assert "fix: tokens, 1,000 plain against 1,300 with the Studio" in worse
    assert "fix: score" in worse                                # a lower score is always listed
    assert "time" not in worse                                   # 5% is inside the noise the report allows


def test_the_report_says_so_when_the_studio_did_not_do_worse():
    md = run.markdown(META, _summary({}, {"fresh_tokens": 900}))
    assert "| fix | Tokens (input, output, cache writes) | 1,000 | 900 | better (10%) |" in md
    assert "- Nowhere, on these runs." in md


def test_medians_and_errors_are_summarised_per_task_and_condition():
    rec = lambda c, tok, err=False: {"task": "fix", "condition": c, "error": err, "wall_s": 1.0, "cost_usd": None, "turns": 4,  # noqa: E731
                                     "denials": 0, "tokens": {"fresh": tok, "cache_read": 0}, "check": {"score": 1.0}}
    s = run.summarise([rec("plain", 10), rec("plain", 30), rec("plain", 20, True), rec("studio", 5)])
    assert s["fix"]["plain"]["fresh_tokens"] == 20 and s["fix"]["plain"]["errors"] == 1
    assert s["fix"]["studio"]["runs"] == 1 and s["fix"]["plain"]["cost_usd"] is None


def test_sessions_start_where_nothing_above_them_joins_both_conditions(tmp_path):
    dirty = tmp_path / "dirty" / "deep"
    dirty.mkdir(parents=True)
    (tmp_path / "dirty" / ".mcp.json").write_text('{"mcpServers": {}}', encoding="utf-8")
    assert str((tmp_path / "dirty" / ".mcp.json").resolve()) in run.outside(dirty)
    root, found = run.session_root(str(dirty))
    assert root == dirty and found                               # asked for: kept, with what it found, for the record
    clean = tmp_path / "clean"
    clean.mkdir()
    if not run.outside(clean):
        assert run.session_root(str(clean)) == (clean, [])


def test_the_runner_refuses_to_start_without_a_key_unless_asked_for_the_stand_in(monkeypatch):
    if not shutil.which("claude"):
        pytest.skip("Claude Code is not installed")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(SystemExit) as e:
        run.main(["--runs", "1"])
    assert "ANTHROPIC_API_KEY" in str(e.value)


@pytest.mark.skipif(not (shutil.which("claude") and shutil.which("uv")), reason="needs Claude Code and uv")
def test_one_task_end_to_end_against_the_stand_in(tmp_path):
    """Both conditions start, the Studio's hooks run in its condition only, and the report and its record are written."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "CLAUDECODE"))}
    r = subprocess.run([sys.executable, str(BENCH / "run.py"), "--standin", "--runs", "1", "--tasks", "review", "--keep",
                        "--out", str(tmp_path / "out")], cwd=REPO, env=env, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    runs = [json.loads(x) for x in (tmp_path / "out" / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    by = {x["condition"]: x for x in runs}
    assert set(by) == {"plain", "studio"} and not any(x["error"] for x in runs)
    assert by["plain"]["check"]["score"] == by["studio"]["check"]["score"] == 1.0
    assert by["studio"]["first_request"]["messages"] > by["plain"]["first_request"]["messages"]
    assert any("mcp__plugin_qz-aidlc_qz__" in n for n in by["studio"]["first_request"]["mcp_tools"])
    assert not any("qz-aidlc" in n for n in by["plain"]["first_request"]["mcp_tools"])
    kept = {p.name.split("-")[1]: p for p in (tmp_path / "out" / "sessions").iterdir()}
    assert (kept["studio"] / "work" / ".qz").is_dir() and not (kept["plain"] / "work" / ".qz").exists()
    md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
    assert "## Where the Studio did worse" in md and "## What the first request carries" in md
    meta = json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))["meta"]
    assert meta["model"] == "claude-standin" and meta["outside_files"] == run.session_root(None)[1]
