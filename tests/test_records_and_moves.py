"""1.7.0: every record a stage writes carries its story and what it was built from, so a correction marks exactly the
work built on it; the board, the band and the report card word each record by its status; and back, redo, skip and
jump work in every lane, each move kept with the person's words and what it undid."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
sys.path.insert(0, str(ROOT / "lib"))
from qz import board, ledger, mcp_tools, navigate, records, report  # noqa: E402


def qz(proj: Path, *args: str):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj), "CLAUDE_PLUGIN_ROOT": str(ROOT)}
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "qz.py"), *args], capture_output=True, text=True, env=env, cwd=proj, timeout=120)


def hook(event: str, payload: dict, proj: Path):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj), "CLAUDE_PLUGIN_ROOT": str(ROOT)}
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "qz_hook.py"), event], input=json.dumps({"cwd": str(proj), "session_id": "s", **payload}),
                       capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout) if r.stdout.strip() else None


def write(proj: Path, rel: str, text: str) -> str:
    p = proj / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return str(p)


@pytest.fixture
def story(tmp_path, monkeypatch):
    """A deliver run where requirements feed a design and code, and mockups stand apart."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    led = ledger.start_run(tmp_path, "deliver", "QZ-12", "Retention")
    ledger.set_stage(led, "requirements-analysis")
    req = records.register(tmp_path, led, write(tmp_path, "docs/QZ-12/requirements.md", "Keep orders 14 days.\n"), by="Ravi")
    mock = records.register(tmp_path, led, write(tmp_path, "docs/QZ-12/mockups.md", "Screens.\n"), by="Ravi", built_from=[])
    navigate.forward(tmp_path, led, "functional-design")
    ledger.set_stage(led, "functional-design")
    records.note_read(led, tmp_path, str(tmp_path / "docs/QZ-12/requirements.md"))
    des = records.register(tmp_path, led, write(tmp_path, "docs/QZ-12/design.md", "Purge after 14 days.\n"), by="Ravi")
    navigate.forward(tmp_path, led, "code-generation")
    ledger.set_stage(led, "code-generation")
    records.note_read(led, tmp_path, "docs/QZ-12/design.md")
    code = records.register(tmp_path, led, write(tmp_path, "src/retention.py", "DAYS = 14\n"), by="Ravi")
    ledger.save(tmp_path, led)
    return tmp_path, led, {"req": req, "mock": mock, "design": des, "code": code}


def status(proj: Path, rel: str) -> str:
    return records.find(records.load(proj, "QZ-12"), rel)["status"]


def test_each_record_carries_its_story_and_what_it_was_built_from(story):
    proj, led, r = story
    assert r["req"]["story"] == "QZ-12" and r["req"]["kind"] == "requirements" and r["design"]["kind"] == "design" and r["code"]["kind"] == "code"
    assert r["design"]["built_from"] == [r["req"]["id"]] and r["code"]["built_from"] == [r["design"]["id"]] and r["mock"]["built_from"] == []
    assert status(proj, "docs/QZ-12/requirements.md") == "settled" and status(proj, "src/retention.py") == "running"
    write(proj, "docs/QZ-12/test-design.md", "---\nbuilt-from:\n  - docs/QZ-12/requirements.md\n  - docs/QZ-12/design.md\n---\nCases.\n")
    td = records.register(proj, led, str(proj / "docs/QZ-12/test-design.md"), built_from=None)
    assert set(td["built_from"]) >= {r["req"]["id"], r["design"]["id"]}       # a front-matter list counts as sources
    lines = (proj / ".qz/records/QZ-12.jsonl").read_text().splitlines()
    assert [json.loads(x)["id"] for x in lines] == sorted(json.loads(x)["id"] for x in lines)    # sorted by id, so branches merge entry by entry


def test_a_correction_marks_exactly_the_work_built_on_it(story):
    proj, led, r = story
    res = records.correct(proj, led, "docs/QZ-12/requirements.md", "Orders are kept 30 days, not 14.", by="Priya")
    assert {m["path"] for m in res["marked"]} == {"docs/QZ-12/design.md", "src/retention.py"}
    assert status(proj, "docs/QZ-12/mockups.md") == "settled"                    # not built on the requirements: untouched
    assert status(proj, "docs/QZ-12/requirements.md") == "running"
    words = {ln["id"]: ln["text"] for ln in records.summary(proj, "QZ-12")["lines"]}
    assert words[r["design"]["id"]].endswith("to redo: built on requirements docs/QZ-12/requirements.md, which Priya corrected")
    assert words[r["req"]["id"]].endswith(", ongoing (reopened)")
    assert records.band(proj, "QZ-12") == "1 settled, 1 ongoing, 2 to redo"
    write(proj, "docs/QZ-12/requirements.md", "Keep orders 30 days.\n")              # the requirements do change
    redone = records.register(proj, led, str(proj / "docs/QZ-12/requirements.md"), by="Priya", built_from=[])
    assert redone["version"] == 2 and redone["history"][-1]["by"] == "Ravi"
    records.settle(proj, led, refs=["docs/QZ-12/requirements.md"])
    assert status(proj, "docs/QZ-12/design.md") == "stale"                        # still to redo: what it was built on changed
    assert "(version 2 by Priya, replacing version 1 by Ravi)" in records.wording(records.find(records.load(proj, "QZ-12"), "docs/QZ-12/requirements.md"))


def test_a_reopening_that_ends_unchanged_puts_the_work_back(story):
    proj, led, r = story
    mv = navigate.move(proj, led, "back", "requirements", "check the retention rule once more", by="Priya")
    assert {u["what"] for u in mv["undoes"]} == {"design docs/QZ-12/design.md", "code src/retention.py"}
    records.register(proj, led, str(proj / "docs/QZ-12/requirements.md"), by="Priya", built_from=[])    # rewritten, the same text
    navigate.forward(proj, led, "functional-design")
    assert status(proj, "docs/QZ-12/design.md") == "settled" and status(proj, "src/retention.py") == "running"


def test_discarded_work_is_never_shown_and_replaced_work_names_who(story):
    proj, led, r = story
    records.discard(proj, led, ["docs/QZ-12/mockups.md"], "the client dropped the screens", by="Priya")
    write(proj, "docs/QZ-12/requirements-v2.md", "Keep orders 30 days.\n")
    records.replace(proj, led, "docs/QZ-12/requirements.md", "docs/QZ-12/requirements-v2.md", by="Priya")
    lines = records.summary(proj, "QZ-12")["lines"]
    text = "\n".join(x["text"] for x in lines)
    assert "mockups" not in text
    day = records._day(records.find(records.load(proj, "QZ-12"), "docs/QZ-12/requirements.md")["replaced_by"]["ts"])
    assert f"Requirements docs/QZ-12/requirements.md, replaced by Priya on {day}" in text


def test_the_board_the_band_and_the_card_never_show_running_work_as_done(story):
    proj, led, r = story
    html = board.view_html(board.connect(board.board_path(proj)), proj)
    assert "Code src/retention.py, ongoing" in html and "Requirements docs/QZ-12/requirements.md" in html
    assert "retention.py, settled" not in html and "retention.py</li>" not in html
    out = hook("UserPromptSubmit", {"prompt": "carry on"}, proj)
    ctx = out["hookSpecificOutput"]["additionalContext"]
    assert "Records: 3 settled, 1 ongoing." in ctx and ctx.index("stage tokens") < ctx.index("Records:")
    s = report.summarise(proj)
    page = report.render(s)
    assert "The work&#x27;s records" in page or "The work's records" in page
    assert "Code src/retention.py, ongoing" in page


def test_the_hooks_keep_the_records_as_the_stage_writes(tmp_path):
    assert qz(tmp_path, "run", "start", "deliver", "--key", "QZ-7").returncode == 0
    assert qz(tmp_path, "stage", "requirements-analysis").returncode == 0
    req = write(tmp_path, "docs/QZ-7/requirements.md", "Refunds over 50.00 wait for a person.\n")
    hook("PostToolUse", {"tool_name": "Write", "tool_use_id": "w1", "tool_input": {"file_path": req, "content": "x"}, "tool_response": {"type": "create"}}, tmp_path)
    assert qz(tmp_path, "stage", "code-generation").returncode == 0
    hook("PostToolUse", {"tool_name": "Read", "tool_use_id": "r1", "tool_input": {"file_path": req}, "tool_response": {"file": {"content": "x"}}}, tmp_path)
    code = write(tmp_path, "src/refunds.py", "LIMIT = 50.00\n")
    hook("PostToolUse", {"tool_name": "Edit", "tool_use_id": "e1", "tool_input": {"file_path": code}, "tool_response": {"ok": True}}, tmp_path)
    es = records.load(tmp_path, "QZ-7")
    r_req, r_code = records.find(es, "docs/QZ-7/requirements.md"), records.find(es, "src/refunds.py")
    assert r_req["status"] == "settled" and r_code["built_from"] == [r_req["id"]] and r_code["stage"] == "code-generation"
    r = qz(tmp_path, "records", "correct", "docs/QZ-7/requirements.md", "--why", "Refunds over 40.00 wait for a person.")
    assert r.returncode == 0 and "To redo, because they were built on it: code src/refunds.py" in r.stdout
    assert "Code src/refunds.py, to redo" in qz(tmp_path, "records").stdout


def test_a_general_session_keeps_no_records(tmp_path):
    f = write(tmp_path, "notes.md", "scratch\n")
    hook("PostToolUse", {"tool_name": "Write", "tool_use_id": "w1", "tool_input": {"file_path": f}, "tool_response": {"type": "create"}}, tmp_path)
    assert not (tmp_path / ".qz" / "records").exists() or not list((tmp_path / ".qz" / "records").glob("*.jsonl"))


# ---------------------------------------------------------------------- moves
def test_back_marks_only_the_work_built_on_that_stage(story):
    proj, led, r = story
    write(proj, "docs/QZ-12/brand.md", "Colours.\n")
    ledger.set_stage(led, "code-generation")
    records.register(proj, led, str(proj / "docs/QZ-12/brand.md"), built_from=[])
    mv = navigate.move(proj, led, "back", "functional design", "the purge job runs nightly, not hourly", by="Priya")
    assert mv["kind"] == "back" and mv["from"] == "code-generation" and mv["to"] == "functional-design" and led["stage"] == "functional-design"
    assert [u["what"] for u in mv["undoes"]] == ["code src/retention.py"]
    assert status(proj, "docs/QZ-12/requirements.md") == "settled" and status(proj, "docs/QZ-12/brand.md") == "running"
    assert mv["words"] == "the purge job runs nightly, not hourly" and led["moves"][-1]["by"] == "Priya"
    with pytest.raises(ValueError, match="that is a jump"):
        navigate.move(proj, led, "back", "build and test")


def test_redo_skip_and_jump(story):
    proj, led, r = story
    mv = navigate.move(proj, led, "redo", None, "the code is too clever", by="Priya")
    assert mv["target"] == "code-generation" and mv["undoes"] == [] and status(proj, "src/retention.py") == "running"
    ledger.set_stage(led, "build-and-test")
    write(proj, "tests/test_retention.py", "def test_days(): pass\n")
    records.register(proj, led, str(proj / "tests/test_retention.py"), built_from=[])
    mv = navigate.move(proj, led, "skip", None, "no tests for a proof of concept", by="Priya")
    assert mv["skipped"] == ["build-and-test"] and led["stage"] == "ci-pipeline"
    assert records.find(records.load(proj, "QZ-12"), "tests/test_retention.py")["status"] == "discarded"
    mv = navigate.move(proj, led, "jump", "deployment execution", "ship it to dev", by="Priya")
    assert mv["to"] == "deployment-execution" and mv["skipped"] == ["deployment-pipeline", "environment-provisioning"]
    back = navigate.move(proj, led, "jump", "requirements", "", by="Priya")          # a jump to an earlier stage is a move back
    assert back["kind"] == "back" and led["stage"] == "requirements-analysis"
    page = report.render(report.summarise(proj))
    assert page.count("Stages skipped:") == 1
    assert "build-and-test, deployment-pipeline, environment-provisioning" in page
    assert "no tests for a proof of concept" in page


def test_every_lane_has_its_stages_and_a_vague_stage_is_asked_about(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    assert navigate.lane_stages("bid") == ["brief", "solution", "pricing", "draft", "render", "review"]
    for lane in ("architect", "build", "deck", "demo", "design", "test", "audit", "eval", "project"):
        assert navigate.lane_stages(lane), lane
    led = ledger.start_run(tmp_path, "bid", "BID-3", "")
    ledger.set_stage(led, "draft")
    with pytest.raises(ValueError, match="Which stage"):
        navigate.move(tmp_path, led, "back", "the bit with the numbers")
    mv = navigate.move(tmp_path, led, "back", "pricing", "offshore roles only")
    assert mv["to"] == "pricing"
    deliver = ledger.start_run(tmp_path, "deliver", "QZ-2", "")
    ledger.set_stage(deliver, "code-generation")
    with pytest.raises(ValueError, match="It could be"):
        navigate.move(tmp_path, deliver, "back", "design")                         # four design stages, none visited


def test_the_stage_tool_and_command_record_moves(tmp_path):
    assert qz(tmp_path, "run", "start", "bid", "--key", "BID-9").returncode == 0
    for st in ("brief", "solution", "pricing"):
        assert qz(tmp_path, "stage", st).returncode == 0
    r = qz(tmp_path, "stage", "back", "brief", "--why", "the deadline moved to Friday")
    assert r.returncode == 0 and "back from pricing to brief" in r.stdout
    os.environ["CLAUDE_PROJECT_DIR"] = str(tmp_path)
    try:
        out = mcp_tools.TOOLS["stage"][0]({"move": "jump", "name": "draft", "why": "pricing is done", "project_dir": str(tmp_path)})
    finally:
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
    assert "jump from brief to draft" in out
    moves = json.loads(qz(tmp_path, "stage", "moves", "--json").stdout)
    assert [m["kind"] for m in moves] == ["back", "jump"] and moves[0]["words"] == "the deadline moved to Friday"
    chain = (tmp_path / ".qz" / "audit").glob("*.jsonl")
    events = [json.loads(x)["event"] for f in chain for x in f.read_text().splitlines()]
    assert events.count("STAGE_MOVE") == 2


def test_the_engine_does_not_undo_a_move_until_it_moves_on(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    sp = tmp_path / "aidlc" / "spaces" / "default" / "intents"
    (sp / "i1").mkdir(parents=True)
    (sp / "active-intent").write_text("i1")
    state = sp / "i1" / "aidlc-state.md"
    state.write_text("**In Progress**: `code-generation`\n")
    assert qz(tmp_path, "run", "start", "deliver", "--key", "QZ-5").returncode == 0
    hook("Stop", {}, tmp_path)
    assert ledger.load(tmp_path)["stage"] == "code-generation"
    assert qz(tmp_path, "stage", "back", "requirements", "--why", "scope changed").returncode == 0
    hook("Stop", {}, tmp_path)
    assert ledger.load(tmp_path)["stage"] == "requirements-analysis"            # the engine has not moved: the move holds
    state.write_text("**In Progress**: `build-and-test`\n")
    hook("Stop", {}, tmp_path)
    assert ledger.load(tmp_path)["stage"] == "build-and-test"                   # the engine moved on: the run follows it
