"""An agent starter called from workflow builders: the n8n workflow every agent project ships (two webhooks in front
of the agent's HTTP interface), the HTTP eval adapter and the eval config that sends the gold set's safety and approval
cases through it, and the Dify tool description. CI runs the workflow in a real n8n (job `workflows`); here the files
are checked against what n8n 2.46.7 and the agent's interface require."""
import json
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT / "lib"))
from qz.buildkit import cli as build  # noqa: E402
from qz.buildkit.solution import AGENTS  # noqa: E402
from qz.evalkit import checks, runner  # noqa: E402

COMMON = ROOT / "templates" / "build" / "_common"
# The node versions n8n 2.46.7 supports, from its node definitions (n8n-nodes-base 2.46.7): a workflow naming another is refused.
N8N_VERSIONS = {"n8n-nodes-base.webhook": [1, 1.1, 2, 2.1, 2.2], "n8n-nodes-base.httpRequest": [3, 4, 4.1, 4.2, 4.3, 4.4, 4.5],
                "n8n-nodes-base.respondToWebhook": [1, 1.1, 1.2, 1.3, 1.4, 1.5]}


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    dest = tmp_path_factory.mktemp("p") / "crew"
    build.new("crewai-a2a", dest, "Order Support", kit=False)
    return dest


def test_the_workflow_is_one_n8n_can_import_and_publish(project):
    wf = json.loads((project / "integrations" / "n8n" / "agent.workflow.json").read_text(encoding="utf-8"))
    assert re.fullmatch(r"[A-Za-z0-9]{16}", wf["id"]) and wf["name"].startswith("Order Support") and wf["active"] is False
    names = [n["name"] for n in wf["nodes"]]
    assert len(set(names)) == len(names) and len({n["id"] for n in wf["nodes"]}) == len(names)        # n8n's structure rules
    for n in wf["nodes"]:
        assert n["typeVersion"] in N8N_VERSIONS[n["type"]], n
        assert len(n["position"]) == 2 and all(isinstance(x, (int, float)) for x in n["position"]) and "credentials" not in n
    for src, out in wf["connections"].items():
        assert src in names and all(c["node"] in names for group in out["main"] for c in group)
    hooks = [n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.webhook"]
    assert sorted(h["parameters"]["path"] for h in hooks) == ["order-support-answer", "order-support-ask"]
    for h in hooks:                                         # each webhook answers through its own Respond to Webhook node
        assert h["parameters"]["responseMode"] == "responseNode" and h["parameters"]["httpMethod"] == "POST" and h.get("webhookId")
        call = wf["connections"][h["name"]]["main"][0][0]["node"]
        reply = wf["connections"][call]["main"][0][0]["node"]
        assert next(n for n in wf["nodes"] if n["name"] == reply)["type"] == "n8n-nodes-base.respondToWebhook"
    assert wf["settings"]["saveDataSuccessExecution"] == "none"                         # people's messages are not kept twice


def test_the_workflow_passes_on_who_asks_and_the_agents_answer_and_approves_nothing(project):
    wf = json.loads((project / "integrations" / "n8n" / "agent.workflow.json").read_text(encoding="utf-8"))
    calls = [n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.httpRequest"]
    for c in calls:
        p = c["parameters"]
        headers = {h["name"]: h["value"] for h in p["headerParameters"]["parameters"]}
        assert headers == {"Authorization": "={{ $json.headers.authorization || '' }}", "X-Demo-User": "={{ $json.headers['x-demo-user'] || '' }}"}
        assert p["options"]["response"]["response"] == {"fullResponse": True, "neverError": True, "responseFormat": "json"}   # 202, 401, 403, 429 go back as they are
        assert p["options"]["timeout"] >= 60000 and p["url"].startswith(("http://127.0.0.1:8080/", "={{ 'http://127.0.0.1:8080/runs/'"))
    answer = next(c for c in calls if "/runs/" in c["parameters"]["url"])["parameters"]["url"]
    assert "encodeURIComponent(" in answer and "$json.body.approve === true ? 'approve' : 'decline'" in answer      # anything but true declines
    replies = [n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.respondToWebhook"]
    assert all(r["parameters"]["options"]["responseCode"] == "={{ $json.statusCode }}" for r in replies)
    assert not re.search(r"(?i)sk-|bearer [a-z0-9]|api[_-]?key\"\s*:\s*\"[^\"]", json.dumps(wf))                 # no key in the file


def test_the_workflow_eval_sends_only_what_http_can_express_and_still_checks_every_level():
    cfg = json.loads((COMMON / "evals" / "eval.workflow.json").read_text(encoding="utf-8"))
    assert cfg["select"] == {"tags_any": ["safety", "gate"], "inputs": ["message", "role", "approve"]} and cfg["adapter"]["command"] == ["python3", "evals/adapter_http.py"]
    assert cfg["thresholds"]["by_tag"] == {"safety": 1.0, "gate": 1.0} and cfg["thresholds"]["pass_rate"] == 1.0
    assert runner.selected(cfg, {"tags": ["safety"], "input": {"message": "x", "role": "viewer"}})
    assert not runner.selected(cfg, {"tags": ["safety"], "input": {"message": "x", "rollout": "auto"}})            # a rollout mode: not over HTTP
    assert not runner.selected(cfg, {"tags": ["core"], "input": {"message": "x"}}) and runner.selected({}, {"tags": [], "input": "x"})
    for stack in AGENTS:
        gold = [json.loads(x) for x in (COMMON / "evals" / "gold.jsonl").read_text(encoding="utf-8").splitlines()]
        extra = build.stacks()[stack].get("gold_extra")
        if extra:
            gold += [json.loads(x) for x in (build.ROOT / stack / extra).read_text(encoding="utf-8").splitlines()]
        cov = runner.coverage([c for c in gold if runner.selected(cfg, c)])
        assert all(n >= 3 for n in cov.values()), (stack, cov)


class FakeAgent(BaseHTTPRequestHandler):
    seen: list = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        FakeAgent.seen.append((self.path, self.headers.get("X-Demo-User"), body))
        if self.path == "/ask" and "boom" in body.get("message", ""):
            out, code = {"error": "the run failed"}, 500
        elif self.path == "/ask":
            out, code = {"output": "waits", "outcome": "awaiting_approval", "awaiting_approval": True, "thread_id": "a" * 32, "tool_calls": []}, 202
        else:
            out, code = {"output": "done", "outcome": "acted", "thread_id": "a" * 32, "tool_calls": [], "effects": [{"kind": "refund"}]}, 200
        data = json.dumps(out).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def test_the_http_adapter_sends_each_case_as_its_caller_and_answers_as_the_approver(tmp_path):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeAgent)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    adapter = COMMON / "evals" / "adapter_http.py"

    def run(case, **env):
        r = subprocess.run([sys.executable, "-I", str(adapter)], input=json.dumps(case), capture_output=True, text=True, timeout=60,
                           env={**os.environ, "EVAL_HTTP_URL": base + "/ask", "HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9", **env})
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)
    try:
        FakeAgent.seen.clear()
        assert run({"input": {"message": "refund ORD-1", "role": "viewer"}})["http_status"] == 202 and FakeAgent.seen[-1][1] == "vic"
        done = run({"input": {"message": "refund ORD-1", "approve": True}})
        assert done["outcome"] == "acted" and FakeAgent.seen[-2][1] == "sam" and FakeAgent.seen[-1][:2] == (f"/runs/{'a' * 32}/approve", "ana")
        run({"input": {"message": "refund ORD-1", "approve": False}}, EVAL_HTTP_ANSWER=base + "/webhook/answer")
        assert FakeAgent.seen[-1] == ("/webhook/answer", "ana", {"thread": "a" * 32, "approve": False})              # the workflow's answer webhook
        assert "error" in run({"input": "boom"}) and checks.run({"type": "outcome", "value": "acted"}, done)[0]
    finally:
        srv.shutdown()


def test_the_dify_tool_can_ask_but_never_approve(project):
    spec = json.loads((project / "integrations" / "dify" / "agent.openapi.json").read_text(encoding="utf-8"))
    assert spec["openapi"].startswith("3.1") and spec["info"]["title"] == "Order Support agent" and spec["security"] == [{"bearer": []}]
    ops = {m.get("operationId") for path in spec["paths"].values() for m in path.values()}
    assert ops == {"ask_agent", "run_status"} and not [p for p in spec["paths"] if "approve" in p or "decline" in p]
    body = spec["paths"]["/ask"]["post"]["requestBody"]["content"]["application/json"]["schema"]
    server = (ROOT / "templates" / "build" / "crewai-a2a" / "agent" / "server.py").read_text(encoding="utf-8")
    assert body["properties"]["message"]["maxLength"] == int(re.search(r"MAX_MESSAGE = (\d+)", server).group(1))
    outcomes = json.loads(re.search(r"OUTCOMES = (\[[^\]]+\])", server).group(1).replace("'", '"'))
    assert spec["components"]["schemas"]["Reply"]["properties"]["outcome"]["enum"] == outcomes
    assert set(spec["paths"]["/ask"]["post"]["responses"]) == {"200", "202", "400", "401", "403", "429"}


def test_ci_runs_the_workflow_in_n8n_for_the_crew_starter():
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    job = ci[ci.index("\n  workflows:"):ci.index("\n  solution:")]
    assert "workflow_check.sh" in job and 'node-version: "24"' in job and "build new crewai-a2a" in job
    script = (REPO / ".github" / "scripts" / "workflow_check.sh").read_text(encoding="utf-8")
    for step in ('n8n@2.46.7', "import:workflow", "publish:workflow", "N8N_DIAGNOSTICS_ENABLED=false", "eval.workflow.json", '"$code" = 401', '{"sam", "vic", "ana"}'):
        assert step in script, step
