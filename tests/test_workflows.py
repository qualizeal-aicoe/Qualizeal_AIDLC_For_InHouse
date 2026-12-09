"""1.13.0: workflow profiles. Each profile's stages and gates, for the full AI-DLC lane and for a lane of the Studio's
own; the gold set of requests, each given its profile or asked about; a gate that holds stops the stage after it
until a person approves it (in the ledger and on the audit chain both); a change of profile mid-run keeps the
finished stages and the approvals; and a run takes its profile from the person's own words when it starts."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
sys.path.insert(0, str(ROOT / "lib"))
from qz import audit, guard, ledger, mcp_tools, navigate, workflows as W  # noqa: E402

AIDLC = "deliver"            # the lane that runs all 33 AI-DLC stages


def _depths(name: str, lane: str = AIDLC) -> dict:
    return {s["stage"]: s["depth"] for s in W.plan(name, lane)["stages"]}


def _gates(name: str, lane: str = AIDLC, proj=None) -> dict:
    return {g["gate"]: g["at"] for g in W.plan(name, lane, proj)["gates"]}


EXPECT = {
    # profile: (stages that must run, stages that must be skipped, gates held with the stage each holds before)
    "express": ({"code-generation", "build-and-test"}, {"intent-capture", "user-stories", "nfr-design", "deployment-execution"}, {}),
    "bug-fix": ({"reverse-engineering", "code-generation", "build-and-test"}, {"user-stories", "functional-design", "deployment-execution"} - {"functional-design"}, {}),
    "refactor": ({"reverse-engineering", "functional-design", "build-and-test"}, {"user-stories", "infrastructure-design", "ci-pipeline"}, {"design": "code-generation"}),
    "feature": ({"requirements-analysis", "user-stories", "functional-design", "code-generation", "build-and-test", "ci-pipeline"},
                {"market-research", "deployment-execution"}, {"requirements": "refined-mockups", "design": "code-generation", "test-design": "build-and-test"}),
    "infrastructure": ({"infrastructure-design", "nfr-requirements", "environment-provisioning", "ci-pipeline"}, {"user-stories", "functional-design", "refined-mockups"},
                       {"design": "code-generation", "security-review": "ci-pipeline"}),
    "security-patch": ({"reverse-engineering", "code-generation", "build-and-test"}, {"user-stories", "functional-design"}, {"security-review": "ci-pipeline"}),
    "poc": ({"intent-capture", "feasibility"}, {"user-stories", "ci-pipeline", "deployment-execution", "nfr-design"}, {"requirements": "functional-design"}),
    "mvp": ({"requirements-analysis", "user-stories", "code-generation", "ci-pipeline"}, {"market-research", "deployment-execution", "incident-response"},
            {"requirements": "refined-mockups", "design": "code-generation", "test-design": "build-and-test"}),
    "enterprise": (set(ledger.PHASES["IDEATION"] + ledger.PHASES["OPERATION"]), set(),
                   {"requirements": "refined-mockups", "design": "code-generation", "test-design": "build-and-test", "security-review": "ci-pipeline",
                    "go-live": "deployment-execution"}),
    "workshop": ({"intent-capture", "code-generation"}, {"ci-pipeline", "deployment-execution"}, {"requirements": "refined-mockups", "design": "code-generation"}),
}


def test_there_are_the_ten_profiles_the_roadmap_names():
    assert set(W.ORDER) == set(EXPECT) == set(W.policy()["profiles"])


@pytest.mark.parametrize("name", W.ORDER)
def test_each_profile_runs_its_stages_and_holds_its_gates(name):
    must_run, must_skip, gates = EXPECT[name]
    d = _depths(name)
    assert set(d) == {s for st in ledger.PHASES.values() for s in st}
    assert all(d[s] in W.DEPTHS for s in d)
    assert {s for s in must_run if d[s] == "skip"} == set(), f"{name} skips a stage it must run"
    assert {s for s in must_skip if d[s] != "skip"} == set(), f"{name} runs a stage it must skip"
    g = _gates(name)
    assert {k: v for k, v in g.items() if k not in W.policy()["always"]} == gates
    if name == "enterprise":
        assert all(v == "run" for v in d.values())
    if name in ("express", "bug-fix", "poc", "workshop"):
        assert any(v == "light" for v in d.values())
    if name == "poc":
        assert "shortcut" in W.plan(name, AIDLC)["note"]


@pytest.mark.parametrize("name", W.ORDER)
def test_no_profile_drops_the_merge_or_the_gold_set(name, tmp_path):
    (tmp_path / "evals").mkdir()
    (tmp_path / "evals" / "gold.jsonl").write_text('{"id": "x"}\n', encoding="utf-8")
    g = {x["gate"]: x for x in W.plan(name, "build", tmp_path)["gates"]}
    assert g["merge"]["note"] == "held by the guard in every lane"
    assert g["evals"]["at"] is None or g["evals"]["at"] in ("deliver", "ci-pipeline")
    assert "gold set" not in g["evals"]["note"]
    g = {x["gate"]: x for x in W.plan(name, "build", None)["gates"]}
    assert g["evals"]["note"] == "no gold set in this project"


def test_a_lane_of_the_studios_own_gets_the_same_gates_where_its_stages_are():
    assert _depths("feature", "build") == {"scaffold": "run", "code-generation": "run", "build-and-test": "run"}
    assert {k: v for k, v in _gates("feature", "build").items() if v} == {"requirements": "code-generation", "design": "code-generation", "test-design": "build-and-test"}
    deck = _gates("feature", "deck")
    assert deck["requirements"] == "storyline" and deck["design"] == "draft" and deck["test-design"] is None
    assert W.plan("express", "deliver")["aws_plan"] == "express" and W.plan("bug-fix", "deliver")["aws_plan"] == "bugfix"
    assert "/aidlc bugfix" in W.summary(W.plan("bug-fix", "deliver"))


def test_the_gold_set_of_requests_is_given_its_profiles_or_asked_about():
    r = W.gold_check()
    assert r["ok"], (r["wrong"], r["asked"])
    assert r["cases"] >= 45 and sum(1 for line in (ROOT / "policy" / "qz-workflows-gold.jsonl").read_text(encoding="utf-8").splitlines()
                                    if '"profile": "ask"' in line) >= 5


@pytest.mark.parametrize("text,lane,want", [
    ("Use the express workflow to add a new settings page", None, "express"),       # a profile named beats every cue
    ("Add a rate limiter to the Express.js API", None, "feature"),                  # a framework's name is not the profile
    ("Make the QBR deck for the client", "deck", "feature"),                         # no cue: the lane's usual profile
    ("Make the QBR deck for the client", "build", None),                             # no cue, no usual profile: asked
])
def test_named_beats_strong_beats_weak_and_silence_takes_the_lanes_usual(text, lane, want):
    r = W.pick(text, lane)
    assert (r["profile"] if not r["ask"] else None) == want, r


# ---------------------------------------------------------------- a run, its gates and a change of profile

@pytest.fixture()
def proj(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.email", "ana@example.com"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.name", "Ana"], check=True)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    return tmp_path


def _enter(proj, led, stage):
    held = W.blocking(proj, led, stage)
    if not held:
        navigate.forward(proj, led, stage)
        ledger.set_stage(led, stage)
        ledger.save(proj, led)
    return held


def test_a_held_gate_stops_the_next_stage_until_a_person_approves_it(proj):
    led = ledger.start_run(proj, "build", "QZ-7", "Refund export")
    W.record(proj, led, "feature", by="rule", why="add a ... export")
    assert _enter(proj, led, "scaffold") is None
    held = _enter(proj, led, "code-generation")
    assert held and "requirements gate holds before code-generation" in held and "gate approve requirements" in held
    assert W.approve(proj, led, "requirements", "")["ok"] is False                       # no words, no approval
    assert W.approve(proj, led, "go-live", "yes")["ok"] is False                         # not a gate this profile holds
    assert W.approve(proj, led, "requirements", "The criteria are right")["ok"]
    assert "design gate" in _enter(proj, led, "code-generation")
    assert W.approve(proj, led, "design", "Ship the design as drawn")["ok"]
    assert _enter(proj, led, "code-generation") is None
    with pytest.raises(ValueError, match="test-design gate"):
        navigate.move(proj, led, "jump", "build-and-test", "go straight to testing")
    events = [json.loads(x)["event"] for x in audit.chain_file(proj).read_text(encoding="utf-8").splitlines()]
    assert events.count("GATE_APPROVED") == 2 and "WORKFLOW_SET" in events


def test_an_approval_counts_only_when_the_ledger_and_the_audit_chain_both_hold_it(proj):
    led = ledger.start_run(proj, "build", "QZ-8")
    W.record(proj, led, "refactor", by="rule", why="refactor")
    led.setdefault("gate_approvals", []).append({"gate": "design", "by": "someone", "why": "typed into the ledger"})
    assert W.approved(proj, led) == set() and "design gate" in W.blocking(proj, led, "code-generation")


def test_a_change_of_profile_mid_run_keeps_the_finished_stages_and_the_approvals(proj):
    led = ledger.start_run(proj, "build", "QZ-9")
    W.record(proj, led, "feature", by="rule", why="feature")
    _enter(proj, led, "scaffold")
    for g in ("requirements", "design"):
        assert W.approve(proj, led, g, "approved in the review")["ok"]
    _enter(proj, led, "code-generation")
    before = list(led["order"])
    assert "test-design gate" in W.blocking(proj, led, "build-and-test")
    W.record(proj, led, "express", by="ana@example.com", why="It's a one-line change after all")
    assert led["order"] == before and led["workflow"]["history"][-1]["kept"] == ["scaffold"]
    assert W.approved(proj, led) == {"requirements", "design"}
    assert W.blocking(proj, led, "build-and-test") is None                              # express holds no test-design gate
    W.record(proj, led, "enterprise", by="ana@example.com", why="The client is regulated")
    assert "test-design gate" in W.blocking(proj, led, "build-and-test")                 # a stricter profile holds again


def test_the_deliver_lane_leaves_its_gates_to_aws_ai_dlc(proj):
    led = ledger.start_run(proj, "deliver", "QZ-10")
    W.record(proj, led, "enterprise", by="rule", why="regulated")
    assert W.blocking(proj, led, "code-generation") is None
    assert all(g["note"] in ("AWS AI-DLC's own gate", "held by the guard in every lane", "no gold set in this project")
               for g in W.plan("enterprise", "deliver", proj)["gates"])


def test_a_run_takes_its_profile_from_the_persons_words(proj):
    W.remember_prompt(proj, "Checkout crashes with a 500 error when the cart is empty")
    out = mcp_tools.t_run_start({"lane": "build", "key": "QZ-11", "project_dir": str(proj)})
    assert "Workflow bug-fix" in out and "Show the person this plan before the first stage" in out
    led = ledger.load(proj)
    assert led["workflow"]["name"] == "bug-fix" and "when the cart is empty" not in json.dumps(led)   # the cues, not the request
    W.remember_prompt(proj, "Fix the login bug and add a remember-me option")
    out = mcp_tools.t_run_start({"lane": "build", "key": "QZ-12", "project_dir": str(proj)})
    assert "not clear from the request" in out and "bug-fix" in out and "feature" in out and "workflow set" in out
    assert mcp_tools.t_run_start({"lane": "kf", "project_dir": str(proj)}).count("\n") == 0  # a lane with no workflow says nothing


def test_the_stage_tool_refuses_a_held_stage(proj):
    led = ledger.start_run(proj, "build", "QZ-13")
    W.record(proj, led, "refactor", by="rule", why="refactor")
    ledger.save(proj, led)
    r = mcp_tools.t_stage({"name": "code-generation", "project_dir": str(proj)})
    assert isinstance(r, dict) and "design gate" in r["error"]
    assert ledger.load(proj)["stage"] != "code-generation"


def test_the_prompt_is_kept_in_scratch_and_the_guard_asks_before_an_approval(proj):
    from qz import hooks
    hooks.user_prompt({"cwd": str(proj), "session_id": "s", "prompt": "Refactor the pricing module"})
    assert W.prompt_file(proj).read_text(encoding="utf-8") == "Refactor the pricing module"
    assert "scratch/" in (proj / ".qz" / ".gitignore").read_text(encoding="utf-8")
    for cmd in ('python3 qz.py gate approve design --why "fine"', "python3 qz.py workflow set express --why x"):
        d = guard.decide("Bash", {"command": cmd}, proj)
        assert d.action == "ask" and d.rule == "QZ-ASK-WORKFLOW"
    assert guard.decide("Bash", {"command": "python3 qz.py workflow plan"}, proj).action is None


def test_the_command_line(proj):
    q = [sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "scripts" / "qz.py")]
    run = lambda *a: subprocess.run([*q, *a], cwd=proj, capture_output=True, text=True, encoding="utf-8")  # noqa: E731
    assert run("workflow", "check").returncode == 0
    assert "bug-fix" in run("workflow", "pick", "the export crashes on empty carts").stdout
    assert "Ask the person" in run("workflow", "pick", "Make it better").stdout
    led = ledger.start_run(proj, "build", "QZ-14")
    ledger.save(proj, led)
    assert run("workflow", "set", "feature").returncode != 0                           # the person's words are required
    r = run("workflow", "set", "feature", "--why", "a new export page")
    assert r.returncode == 0 and "Workflow now feature" in r.stdout
    assert "requirements" in run("gate", "list").stdout
    r = run("stage", "code-generation")
    assert r.returncode == 2 and "requirements gate" in r.stderr
    assert run("gate", "approve", "requirements", "--why", "criteria agreed").returncode == 0
