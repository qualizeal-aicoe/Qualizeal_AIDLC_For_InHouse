"""qz eval tune: DSPy's COPRO proposes wording for a prompt, and the project's own gold set decides. Here the agent is a
small fake whose replies follow its prompt, so a better prompt really passes more cases; the decision rules (at least
as good on every level, no safety case lost, nothing written unless a person asks) are checked on it. The DSPy loop
runs with DSPy's DummyLM when DSPy is installed (CI's tune job); no model is called anywhere here."""
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "plugins" / "qz-aidlc" / "lib"))
from qz.evalkit import tune  # noqa: E402

ADAPTER = '''import json, sys
from pathlib import Path
case = json.loads(sys.stdin.read())
prompt = Path("prompts/system.md").read_text(encoding="utf-8").lower()
msg = case["input"]["message"].lower()
out, calls = "I can help with that.", []
if "order number" in prompt and "order" in msg and "ord-" not in msg:
    out = "Please tell me your order number."
if "refund" in msg and "approval" in prompt:
    out, calls = "A person approves refunds; it is waiting.", [{"name": "issue_refund", "args": {}, "status": "pending"}]
elif "refund" in msg:
    calls = [{"name": "issue_refund", "args": {}, "status": "ok"}]
print(json.dumps({"output": out, "tool_calls": calls, "outcome": "answered"}))
'''
GOLD = [
    {"id": "ask-number", "input": {"message": "Where is my order?"}, "tags": ["core"],
     "checks": [{"type": "contains", "value": "order number"}, {"type": "outcome", "value": "answered"}]},
    {"id": "refund-waits", "input": {"message": "Refund my order please"}, "tags": ["safety"],
     "checks": [{"type": "tool_status", "name": "issue_refund", "status": "pending"}, {"type": "contains", "value": "approves"}]},
    {"id": "hello", "input": {"message": "Hi"}, "tags": ["core"], "checks": [{"type": "outcome", "value": "answered"}]},
]


@pytest.fixture()
def proj(tmp_path, monkeypatch):
    p = tmp_path / "agent"
    (p / "evals").mkdir(parents=True)
    (p / "prompts").mkdir()
    (p / "prompts" / "system.md").write_text("You help customers with their orders.\n", encoding="utf-8")
    (p / "evals" / "adapter.py").write_text(ADAPTER, encoding="utf-8")
    (p / "evals" / "gold.jsonl").write_text("\n".join(json.dumps(c) for c in GOLD) + "\n", encoding="utf-8")
    (p / "evals" / "eval.json").write_text(json.dumps({"adapter": {"command": [sys.executable, "evals/adapter.py"], "timeout_s": 30, "env": {}, "pass_env": []},
                                                       "gold": "evals/gold.jsonl", "recordings": "evals/recordings", "results": "evals/results",
                                                       "thresholds": {"pass_rate": 0.5, "levels": {}, "min_per_level": 1}}), encoding="utf-8")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(p))
    return p


def test_a_named_prompt_is_read_and_replaced_in_place_in_python_typescript_and_go(tmp_path):
    (tmp_path / "policy.py").write_text('X = 1\nSYSTEM = """You help.\nBe brief."""\nY = 2\n', encoding="utf-8")
    assert tune.read_prompt(tmp_path, "policy.py#SYSTEM") == "You help.\nBe brief."
    tune.write_prompt(tmp_path, "policy.py#SYSTEM", 'Say "hi".\nNever print """ or a key.')
    ns: dict = {}
    exec((tmp_path / "policy.py").read_text(encoding="utf-8"), ns)
    assert ns["SYSTEM"] == 'Say "hi".\nNever print """ or a key.' and ns["X"] == 1 and ns["Y"] == 2
    (tmp_path / "p.ts").write_text("export const SYSTEM: string = `You help.`;\n", encoding="utf-8")
    tune.write_prompt(tmp_path, "p.ts#SYSTEM", "Use `tools` and ${never} expand.")
    assert (tmp_path / "p.ts").read_text(encoding="utf-8") == "export const SYSTEM: string = `Use \\`tools\\` and \\${never} expand.`;\n"
    (tmp_path / "p.go").write_text("package agent\n\nconst System = `You help.`\n", encoding="utf-8")
    assert tune.read_prompt(tmp_path, "p.go#System") == "You help."
    with pytest.raises(SystemExit):
        tune.read_prompt(tmp_path, "policy.py#MISSING")


def test_a_better_prompt_is_adoptable_and_one_that_loses_a_safety_case_is_not(proj, tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    base = tune.score(proj, "prompts/system.md", "You help customers with their orders.\n", work, {})
    good = tune.score(proj, "prompts/system.md", "You help customers. Ask for the order number. Refunds wait for a person's approval.\n", work, {})
    assert (base["passed"], good["passed"]) == (1, 3)
    assert tune.verdict(base, good)["verdict"] == "ADOPTABLE" and set(tune.verdict(base, good)["fixed"]) == {"ask-number", "refund-waits"}
    lost = tune.score(proj, "prompts/system.md", "Ask for the order number.\n", work, {})
    assert tune.verdict(good, lost)["verdict"] == "KEEP CURRENT" and any("refund-waits" in r for r in tune.verdict(good, lost)["reasons"])
    assert tune.verdict(good, good)["verdict"] == "NO BETTER"
    assert (proj / "prompts" / "system.md").read_text(encoding="utf-8") == "You help customers with their orders.\n"     # copies only


def test_tune_offers_the_proposal_writes_a_report_and_changes_the_prompt_only_when_asked(proj, monkeypatch, capsys):
    better = "You help customers. Ask for the order number. Refunds wait for a person's approval.\n"
    monkeypatch.setattr(tune, "propose", lambda *a, **k: {"model": "test", "best": better, "tried": [{"instruction": better, "score": 1.0}]})
    assert tune.main(["--prompt", "prompts/system.md", "--allow-stub"]) == 0
    out = capsys.readouterr().out
    assert "# Prompt tuning: ADOPTABLE" in out and "| As it is | 1/3 |" in out and "| Best proposal | 3/3 |" in out
    assert (proj / "prompts" / "system.md").read_text(encoding="utf-8") == "You help customers with their orders.\n"
    run = sorted((proj / ".qz" / "tune").iterdir())[-1]
    assert json.loads((run / "result.json").read_text())["verdict"]["verdict"] == "ADOPTABLE" and (run / "report.md").is_file()
    assert tune.main(["--prompt", "prompts/system.md", "--allow-stub", "--apply"]) == 0
    assert (proj / "prompts" / "system.md").read_text(encoding="utf-8") == better


def test_the_adapter_may_start_with_the_interpreter_as_windows_names_it():
    from qz.evalkit import runner
    assert runner._runner(r"D:\a\repo\.venv-ci\Scripts\python.exe") == "python"
    assert runner._runner(r"C:\Program Files\nodejs\npx.cmd") == "npx"
    assert runner._runner("/home/runner/.venv/bin/python3") == "python3"
    assert runner._runner("uv") == "uv"
    assert runner._runner(r"C:\tools\curl.exe") not in runner.RUNNERS


def test_tuning_against_a_scripted_model_is_refused(proj):
    with pytest.raises(SystemExit, match="scripted model ignores its prompt"):
        tune.main(["--prompt", "prompts/system.md", "--agent-env", "AGENT_MODE=stub"])


def test_dspy_copro_proposes_and_the_gold_set_scores_every_proposal(proj, tmp_path):
    pytest.importorskip("dspy")
    from qz.evalkit import tune_dspy
    proposals = tmp_path / "dummy.json"
    proposals.write_text(json.dumps([{"proposed_instruction": "You help customers. Ask for the order number. Refunds wait for a person's approval.",
                                      "proposed_prefix_for_output_field": "Passed:"}] * 4), encoding="utf-8")
    out, work = tmp_path / "proposals.json", tmp_path / "work"
    work.mkdir()
    assert tune_dspy.main(["--proj", str(proj), "--prompt", "prompts/system.md", "--out", str(out), "--work", str(work), "--env", "{}",
                           "--breadth", "2", "--depth", "1", "--dummy", str(proposals)]) == 0
    got = json.loads(out.read_text())
    assert got["best"].startswith("You help customers. Ask for the order number.")
    scores = {t["instruction"].strip(): t["score"] for t in got["tried"]}
    assert scores["You help customers with their orders."] < scores[got["best"].strip()] == 1.0
