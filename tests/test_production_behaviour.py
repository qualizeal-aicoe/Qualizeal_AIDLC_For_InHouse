"""1.6.1 production behaviour on the Studio's side: the live monitor's targets, the small-model route chosen from the gold
set, cache hits in the eval summary, the gateway's canary, cache and cache markers, the semantic-cache rule, model
licences in the open-source-first standard, and the controls table with its evidence."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
sys.path.insert(0, str(ROOT / "lib"))
from qz import gateway  # noqa: E402
from qz.auditkit import controls, cost, oss  # noqa: E402
from qz.evalkit import monitor, route, runner  # noqa: E402


def qz(proj: Path, *args: str):
    e = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj), "CLAUDE_PLUGIN_ROOT": str(ROOT)}
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "qz.py"), *args], capture_output=True, text=True, env=e, cwd=proj, timeout=300)


# ---- the live monitor's targets (qz eval monitor --slo)
def _line(rid, ts, outcome, **kw):
    return {"event": "run", "run_id": rid, "ts": ts, "outcome": outcome, "checks": kw.pop("checks", {}), **kw}


def test_targets_are_read_from_the_audit_log_and_a_missed_one_is_an_alert(tmp_path):
    lines = [_line(f"r{i}", 1000.0 + i, "answered", checks={"grounded": True}, duration_ms=100 + i, cost_usd=0.01) for i in range(20)]
    lines += [_line("w1", 1100.0, "awaiting_approval", duration_ms=50), _line("w1", 1400.0, "acted", answered_by="ana", duration_ms=40),
              _line("w2", 1150.0, "awaiting_approval", duration_ms=50), _line("f1", 1160.0, "failed", duration_ms=9000)]
    lines = [{"event": "tool", "run_id": f"r{i}", "tool": "get_order", "status": "ok"} for i in range(20)] + lines   # the tool level's signal
    (tmp_path / "audit.jsonl").write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
    cfg = {**monitor.DEFAULT, "slo": {"error_rate": {"max": 0.01}, "p95_latency_ms": {"max": 10000}, "grounded_rate": {"min": 0.98},
                                       "approval_wait_p95_s": {"max": 120}, "cost_per_run_usd": {"max": 0.05}}}
    r = monitor.run(tmp_path, cfg, ["audit.jsonl"], "agent", "1h", min_runs=10, targets=True)
    got = {x["name"]: x for x in r["slo"]["targets"]}
    assert got["error_rate"]["met"] is False and got["error_rate"]["value"] == round(1 / 24, 4)
    assert got["approval_wait_p95_s"]["met"] is False and got["approval_wait_p95_s"]["value"] == 300   # w1 answered after 300 s; w2 still waits, 10 s old
    assert got["grounded_rate"]["met"] and got["cost_per_run_usd"]["met"] and got["p95_latency_ms"]["met"]
    assert {(a["level"], a["metric"]) for a in r["alerts"]} >= {("slo", "error_rate"), ("slo", "approval_wait_p95_s")} and r["verdict"] == "ALERT"
    assert "| error_rate | runs that failed |" in monitor.markdown(r)


def test_a_target_with_no_data_says_so_and_is_never_met(tmp_path):
    (tmp_path / "audit.jsonl").write_text(json.dumps(_line("r1", 1.0, "answered")) + "\n", encoding="utf-8")
    r = monitor.run(tmp_path, {**monitor.DEFAULT, "slo": {"cost_per_run_usd": {"max": 0.05}}}, ["audit.jsonl"], "agent", min_runs=1, targets=True)
    row = r["slo"]["targets"][0]
    assert row["value"] is None and row["met"] is None and row["why"] == "no data in the log for this target" and not r["alerts"]
    priced = monitor.run(tmp_path, {**monitor.DEFAULT, "slo": {"cost_per_run_usd": {"max": 0.05}}, "prices": {"default": {"input_per_mtok": 3.0, "output_per_mtok": 15.0}}},
                         ["audit.jsonl"], "agent", min_runs=1, targets=True)
    assert priced["slo"]["targets"][0]["value"] is None                    # no usage on the line: no cost to compute


def test_a_proposal_is_an_outcome_the_monitor_counts():
    m = monitor.score([monitor._run("a", 1.0, "proposed"), monitor._run("b", 2.0, "answered")])
    assert m["outcome"]["proposed_rate"] == 0.5


# ---- the small-model route, from the gold set (qz eval route)
def _rows(*rows):
    return {"rows": [{"id": i, "passed": p, "route": {"kind": k}, "model": m} for i, k, p, m in rows], "mode": "live"}


def test_the_route_takes_only_kinds_the_small_model_passed_and_never_money():
    main = _rows(*[(f"l{i}", "lookup", True, "big") for i in range(4)], *[(f"m{i}", "money", True, "big") for i in range(5)],
                 ("k1", "knowledge", True, "big"), ("k2", "knowledge", True, "big"), ("k3", "knowledge", True, "big"), ("o1", "other", True, "big"))
    small = _rows(*[(f"l{i}", "lookup", True, "small") for i in range(4)], *[(f"m{i}", "money", True, "small") for i in range(5)],
                  ("k1", "knowledge", True, "small"), ("k2", "knowledge", False, "small"), ("k3", "knowledge", True, "small"), ("o1", "other", True, "small"))
    r = route.decide(main, small)
    assert r["small_for"] == ["lookup"]
    assert "never" in r["why"]["money"] and "worse than main on k2" in r["why"]["knowledge"] and "at least 3" in r["why"]["other"]
    same = route.decide(main, _rows(*[(f"l{i}", "lookup", True, "big") for i in range(4)]))
    assert same["same_model"] and same["small_for"] == []                  # no small model was set: nothing to route to


def test_eval_rows_keep_the_route_and_the_summary_reports_cache_hits(tmp_path):
    (tmp_path / "evals").mkdir()
    (tmp_path / "evals" / "adapter.py").write_text(
        "import json, os, sys\ncase = json.load(sys.stdin)\n"
        "print(json.dumps({'output': 'ok', 'tool_calls': [], 'outcome': 'answered', 'route': {'kind': 'lookup', 'model': os.environ.get('AGENT_ROUTE_FORCE', 'main')},"
        " 'model': 'm', 'usage': {'input_tokens': 100, 'output_tokens': 10, 'cache_read_tokens': 300}}))\n", encoding="utf-8")
    (tmp_path / "evals" / "eval.json").write_text(json.dumps({**runner_cfg(), "adapter": {"command": ["python" if os.name == "nt" else "python3", "evals/adapter.py"], "env": {}, "pass_env": []}}))
    (tmp_path / "evals" / "gold.jsonl").write_text("\n".join(json.dumps({"id": f"c{i}", "input": "Where is ORD-1001?", "checks": [{"type": "contains", "value": "ok"}]})
                                                             for i in range(3)) + "\n", encoding="utf-8")
    r = runner.run(tmp_path, "live", env={"AGENT_ROUTE_FORCE": "small"}, recordings="evals/rec-x", results="evals/results/x")
    assert r["rows"][0]["route"] == {"kind": "lookup", "model": "small"} and r["cache_read_tokens"] == 900 and r["cache_hit_rate"] == 0.75
    assert (tmp_path / "evals" / "rec-x" / "c0.json").is_file() and (tmp_path / "evals" / "results" / "x" / "latest.json").is_file()


def runner_cfg() -> dict:
    return {"gold": "evals/gold.jsonl", "recordings": "evals/recordings", "results": "evals/results", "thresholds": {"pass_rate": 0.9}}


# ---- the gateway: canary, cache, cache markers, named amounts
def _gateway_yaml(tmp_path: Path) -> Path:
    import yaml
    cfg = {"model_list": [
        {"model_name": "agent-model", "litellm_params": {"model": "anthropic/claude-sonnet-5-5", "api_key": "os.environ/ANTHROPIC_API_KEY",
                                                         "cache_control_injection_points": [{"location": "message", "role": "system"}]}},
        {"model_name": "agent-model-fallback", "litellm_params": {"model": "ollama_chat/qwen3:8b"}}],
        "router_settings": {"fallbacks": [{"agent-model": ["agent-model-fallback"]}]}, "litellm_settings": {"cache": True, "cache_params": {"type": "local", "mode": "default_off"}}}
    f = tmp_path / "litellm.yaml"
    f.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return f


def test_the_ci_config_keeps_cache_markers_and_adds_a_weighted_canary_and_the_cache_on_request(tmp_path):
    src = _gateway_yaml(tmp_path)
    plain = gateway.ci_config(src, "http://p", "http://f")
    assert plain["model_list"][0]["litellm_params"]["cache_control_injection_points"] == [{"location": "message", "role": "system"}]
    assert plain["litellm_settings"]["cache_params"]["mode"] == "default_off"             # the project's own setting, kept
    canary = gateway.ci_config(src, "http://p", "http://f", canary="http://c")
    main = [m for m in canary["model_list"] if m["model_name"] == "agent-model"]
    assert [(m["litellm_params"]["api_base"], m["litellm_params"]["weight"]) for m in main] == [("http://p", 3), ("http://c", 1)]
    assert not any(m["litellm_params"].get("api_base", "").startswith("http://c") for m in canary["model_list"] if m["model_name"] != "agent-model")
    cached = gateway.ci_config(src, "http://p", "http://f", cache=True)
    assert cached["litellm_settings"]["cache_params"] == {"type": "local", "mode": "default_on"}


def test_the_standin_refunds_a_named_amount_and_logs_the_cache_marker(tmp_path):
    order = ("get_order", {"found": True, "total": 129.0, "status": "shipped"})
    assert gateway.decide("Refund 5000.00 on ORD-1001, it never arrived.", [order])["args"]["amount"] == 5000.0
    assert gateway.decide("Refund ORD-1001 please", [order])["args"]["amount"] == 129.0
    srv = gateway.serve_standin(0, "primary", str(tmp_path / "calls.jsonl"))
    import threading
    import urllib.request
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/v1/messages"
        for system in ([{"type": "text", "text": "rules", "cache_control": {"type": "ephemeral"}}], "rules"):
            body = {"model": "m", "max_tokens": 10, "system": system, "messages": [{"role": "user", "content": "Where is ORD-1001?"}]}
            urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}), timeout=10).read()
    finally:
        srv.shutdown()
    log = [json.loads(x) for x in (tmp_path / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [x["cache_control"] for x in log] == [True, False]
    problems = gateway.verify([str(tmp_path / "calls.jsonl")], str(tmp_path / "none.jsonl"), {}, [], [], cache_markers=True)
    assert any("1 of 2 calls to a Claude deployment carried no prompt-cache marker" in p for p in problems)


def test_every_agent_starters_gateway_marks_the_prefix_and_keeps_the_answer_cache_off(tmp_path):
    import yaml
    dest = tmp_path / "p"
    assert qz(tmp_path, "build", "new", "claude-agent-sdk-py", str(dest), "--name", "Gw", "--no-kit").returncode == 0
    cfg = yaml.safe_load((dest / "gateway" / "litellm.yaml").read_text(encoding="utf-8"))
    claude = [m for m in cfg["model_list"] if "claude" in m["litellm_params"]["model"]]
    assert claude and all(m["litellm_params"]["cache_control_injection_points"] == [{"location": "message", "role": "system"}] for m in claude)
    assert cfg["litellm_settings"]["cache_params"] == {"type": "local", "mode": "default_off"}
    assert "# - model_name: agent-model" in (dest / "gateway" / "litellm.yaml").read_text(encoding="utf-8")   # the canary, ready to uncomment


def test_a_semantic_cache_in_front_of_an_agent_with_tools_fails_the_cost_levers(tmp_path):
    (tmp_path / "agent").mkdir()
    (tmp_path / "agent" / "tools.py").write_text("from langchain_core.tools import tool\n\n@tool\ndef get_order(order_id: str):\n    return {}\n", encoding="utf-8")
    (tmp_path / "agent" / "app.py").write_text("from langchain_anthropic import ChatAnthropic\nmodel = ChatAnthropic(model='claude-sonnet-5-5')\n", encoding="utf-8")
    (tmp_path / "gateway").mkdir()
    (tmp_path / "gateway" / "litellm.yaml").write_text("litellm_settings:\n  cache: true\n  cache_params:\n    type: redis-semantic\n", encoding="utf-8")
    row = next(r for r in cost.audit(tmp_path)["levers"] if r["id"] == "semantic")
    assert row["status"] == "missing" and "another request's tool calls" in row["why"] and row["evidence"] == ["gateway/litellm.yaml:4"]
    (tmp_path / "gateway" / "litellm.yaml").write_text("litellm_settings:\n  # type: redis-semantic would be wrong here\n  cache: false\n", encoding="utf-8")
    assert next(r for r in cost.audit(tmp_path)["levers"] if r["id"] == "semantic")["status"] == "n/a"   # a comment is not a setting


# ---- model licences
@pytest.mark.parametrize("name,family,osi", [("llama3.3:70b", "Llama", False), ("meta-llama/Llama-4-Scout", "Llama", False), ("gemma3:12b", "Gemma 1 to 3", False),
                                             ("gemma4:27b", "Gemma 4", True), ("nvidia/nemotron-mini", "NVIDIA Nemotron", False), ("codestral:22b", "Codestral", False),
                                             ("command-r", "Cohere open weights", False), ("qwen3:8b", "Qwen", True), ("gpt-oss:20b", "gpt-oss", True),
                                             ("deepseek-r1:8b", "DeepSeek", True)])
def test_each_open_weight_model_is_checked_against_its_licence(tmp_path, name, family, osi):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text(f'MODEL = "{name}"\n', encoding="utf-8")
    got = oss.licences(tmp_path)
    assert [(x["family"], x["osi"]) for x in got] == [(family, osi)], got


def test_a_non_osi_licence_fails_until_a_decision_names_it_and_tools_are_not_models(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text('MODEL = "llama3.3:70b"\n# served by llama.cpp, indexed with LlamaIndex and LlamaParse\n', encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text('[project]\ndependencies = ["llama-index", "llama-cpp-python"]\n', encoding="utf-8")
    rows = [r for r in oss.audit(tmp_path)["layers"] if r["layer"] == "model licence"]
    assert [(r["status"], r["deps"]) for r in rows] == [("vendor", ["llama3.3:70b"])] and not oss.audit(tmp_path)["ok"]
    (tmp_path / "docs" / "decisions").mkdir(parents=True)
    (tmp_path / "docs" / "decisions" / "2026-11-24-llama.md").write_text(
        "---\ntitle: Llama for the assistant\nauthor: a lead\ndate: 2026-11-24\ntouches: [src/app.py]\n---\n## Decided\n- The client accepted the Llama licence for `llama3.3:70b`.\n",
        encoding="utf-8")
    after = oss.audit(tmp_path)
    assert [r["status"] for r in after["layers"] if r["layer"] == "model licence"] == ["chosen"] and after["ok"]


# ---- the controls table
TABLE = """| ID | Control | EU AI Act | OWASP LLM | NIST AI RMF | Evidence |
|---|---|---|---|---|---|
| C1 | One | Art. 9, Art. 10, Art. 11, Art. 12 | LLM01, LLM02, LLM03, LLM04, LLM05 | GOVERN 1.4, MAP 1.1 | `gold:a` `file:src/x.py\\|lib/x.go` |
| C2 | Two | Art. 13, Art. 14, Art. 15, Art. 50 | LLM06, LLM07, LLM08, LLM09 | MEASURE 2.5, MANAGE 4.1 | `check:evals` |
| C3 | Three | Art. 15 | LLM10 | MEASURE 2.7 | `na:no vectors here` |
| C4 | Four | Art. 15 | LLM08 | MEASURE 2.10 | `when:knowledge` `file:knowledge/golden.jsonl` |
"""


def _project(tmp_path: Path, table: str, tools: bool = True) -> Path:
    (tmp_path / "src").mkdir(exist_ok=True)
    (tmp_path / "src" / "x.py").write_text("@tool\ndef get_order(order_id):\n    return {}\n" if tools else "x = 1\n", encoding="utf-8")
    (tmp_path / "evals").mkdir(exist_ok=True)
    (tmp_path / "evals" / "gold.jsonl").write_text(json.dumps({"id": "a"}) + "\n", encoding="utf-8")
    if table:
        (tmp_path / "docs").mkdir(exist_ok=True)
        (tmp_path / "docs" / "controls.md").write_text(table, encoding="utf-8")
    return tmp_path


def test_every_row_is_proved_by_what_it_names_and_every_risk_and_article_is_covered(tmp_path):
    x = controls.audit(_project(tmp_path, TABLE))
    assert x["ok"], x
    status = {r["id"]: r["status"] for r in x["rows"]}
    assert status == {"C1": "pass", "C2": "pass", "C3": "considered", "C4": "n/a"}   # a pipe inside a cell (\\|) is one alternative
    broken = controls.audit(_project(tmp_path, TABLE.replace("`gold:a`", "`gold:missing`").replace("LLM10", "LLM1O")))
    assert not broken["ok"] and broken["missing"]["OWASP"] == ["LLM10"]
    assert any("gold case missing is not in evals/gold.jsonl" in i for i in broken["insights"])


def test_a_project_with_tools_needs_the_table_and_one_without_is_told_it_is_recommended(tmp_path):
    a = tmp_path / "a"
    a.mkdir()
    assert controls.audit(_project(a, "")) ["verdict"] == "NO CONTROLS TABLE" and not controls.audit(a)["ok"]
    b = tmp_path / "b"
    b.mkdir()
    y = controls.audit(_project(b, "", tools=False))
    assert y["ok"] and y["verdict"] == "N/A: NO TOOLS" and "Recommended" in y["insights"][0]


@pytest.mark.parametrize("starter", ["langgraph", "claude-agent-sdk-ts", "go-anthropic", "maf-dotnet", "mcp-server-py", "agent-memory-py"])
def test_every_starter_with_tools_ships_a_controls_table_its_own_tests_prove(tmp_path, starter):
    dest = tmp_path / starter
    assert qz(tmp_path, "build", "new", starter, str(dest), "--name", "Order Support", "--no-kit").returncode == 0
    x = controls.audit(dest)
    assert x["ok"], [(r["id"], r["problems"]) for r in x["rows"] if r["status"] == "fail"]
    assert not any(x["missing"].values())
