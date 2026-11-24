"""1.7.0: a message sent while a run is open is read as an addition, a correction, a separate request, a cancel or a
progress question, or the Studio asks; replies and approvals pass through. The rule reaches the conductor through the
prompt hook only while a run is open, so the always-loaded context does not grow, and no model is called."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
sys.path.insert(0, str(ROOT / "lib"))
from qz import footprint, midrun  # noqa: E402


def qz(proj: Path, *args: str):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj), "CLAUDE_PLUGIN_ROOT": str(ROOT)}
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "qz.py"), *args], capture_output=True, text=True, env=env, cwd=proj, timeout=120)


def prompt(proj: Path, text: str, transcript: str | None = None):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj), "CLAUDE_PLUGIN_ROOT": str(ROOT)}
    payload = {"cwd": str(proj), "session_id": "s", "prompt": text, **({"transcript_path": transcript} if transcript else {})}
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "qz_hook.py"), "UserPromptSubmit"], input=json.dumps(payload), capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout) if r.stdout.strip() else None
    return (out or {}).get("hookSpecificOutput", {}).get("additionalContext", "")


def test_the_gold_set_is_labelled_right_or_asked_about_never_wrong():
    res = midrun.check()
    g = res["groups"]
    assert sum(g["midrun"].values()) == 20 and g["midrun"]["wrong"] == 0, [r for r in res["rows"] if r["verdict"] == "wrong"]
    assert g["midrun"]["right"] >= 16                                   # asking is the exception, not the default
    assert g["reply"] == {"right": 4, "asked": 0, "wrong": 0} and g["move"] == {"right": 6, "asked": 0, "wrong": 0}
    r = qz(Path.cwd(), "midrun", "check")
    assert r.returncode == 0 and "20 mid-run messages: " in r.stdout and ", 0 wrong." in r.stdout


def test_confidence_falls_below_the_floor_when_cues_disagree_or_are_weak():
    assert midrun.classify("Use Postgres for the store.")["ask"]                     # no sign either way
    both = midrun.classify("Actually, also add a CSV export.")                       # a correction cue and an addition cue
    assert both["ask"] and both["confidence"] < 0.8
    assert midrun.classify("Stop the refund job.")["label"] == "cancel"
    assert midrun.classify("Can you check QZ-9 as well?", key="QZ-1")["scores"]["separate"] > 0     # another story's key
    assert midrun.classify("Make it 30.", asked=True)["label"] == "answer"             # after the agent asked, a short reply is the answer


def test_the_hook_speaks_only_while_a_run_is_open(tmp_path):
    assert prompt(tmp_path, "Actually, the retention period should be 30 days, not 14.").find("[qz-midrun]") == -1   # general session
    assert qz(tmp_path, "run", "start", "deliver", "--key", "QZ-1").returncode == 0
    assert "[qz-midrun]" not in prompt(tmp_path, "Deliver QZ-1, the order retention story.")       # the first message is the request
    ctx = prompt(tmp_path, "Actually, the retention period should be 30 days, not 14.")
    assert re.search(r"\[qz-midrun\] This reads as a correction \((0\.[89]\d|1\.00)\)", ctx) and "qz records correct" in ctx and "qz rules propose" in ctx
    ask = prompt(tmp_path, "Use Postgres for the store.")
    assert "[qz-midrun] It is not clear what this message does" in ask
    assert re.search(r"should you add it to the work in progress, change something already done, treat it as a separate request, "
                     r"stop the work in progress, or answer how the work is going\?", ask)
    assert "[qz-midrun]" not in prompt(tmp_path, "yes")
    assert "[qz-midrun]" not in prompt(tmp_path, "Looks good, go ahead with the design.")
    # The general session before the run has a ledger of its own; read the deliver run's, whatever order the folder lists in.
    led = json.loads(next((tmp_path / ".qz" / "runs").glob("*-deliver-qz-1/ledger.json")).read_text())
    assert led["midrun"]["labels"] == {"correction": 1, "ask": 1} and led["midrun"]["asked"] == 1
    assert qz(tmp_path, "review", "accept").returncode == 0
    assert "[qz-midrun]" not in prompt(tmp_path, "Actually, make it 45 days.")       # an accepted run is closed


def test_a_reply_to_the_agents_question_passes_through(tmp_path):
    assert qz(tmp_path, "run", "start", "deliver", "--key", "QZ-1").returncode == 0
    prompt(tmp_path, "Deliver QZ-1.")
    t = tmp_path / "t.jsonl"
    t.write_text(json.dumps({"message": {"role": "assistant", "content": [{"type": "text", "text": "Should the purge run nightly or hourly?"}]}}) + "\n")
    assert "[qz-midrun]" not in prompt(tmp_path, "Nightly, at 2am.", str(t))
    t.write_text(json.dumps({"message": {"role": "assistant", "content": [{"type": "text", "text": "The design is written."}]}}) + "\n")
    assert "[qz-midrun] It is not clear" in prompt(tmp_path, "Nightly, at 2am.", str(t))


def test_a_stage_move_is_named_with_the_stage(tmp_path):
    assert qz(tmp_path, "run", "start", "deliver", "--key", "QZ-1").returncode == 0
    prompt(tmp_path, "Deliver QZ-1.")
    ctx = prompt(tmp_path, "Go back to requirements, the scope changed.")
    assert "[qz-stage] The person asked to back to requirements-analysis." in ctx and "move back" in ctx
    assert "[qz-midrun] It is not clear" not in ctx                                    # the move is what the message does
    vague = prompt(tmp_path, "Go back to design please.")
    assert "which stage is unclear" in vague and "functional-design" in vague


def test_no_model_and_no_growth_in_the_always_loaded_context():
    src = (ROOT / "lib" / "qz" / "midrun.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s+(urllib|http|requests|httpx|anthropic|openai|socket)\b", src, re.M)
    assert footprint.standing("all")["tokens"]["total"] < 8000
    conductor = (ROOT / "skills" / "qz" / "SKILL.md").read_text(encoding="utf-8")
    assert "qz-midrun" not in conductor                                                # the rule travels in the hook, not the skill
