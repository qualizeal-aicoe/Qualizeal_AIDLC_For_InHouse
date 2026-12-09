"""The safety model behind the rule filters: off until AGENT_SAFETY_URL is set, asked only about what the rules let
through, sent only to a host on policy.ALLOWED_HOSTS, and measured on evals/safety.jsonl before it is kept. A
stand-in endpoint on this computer plays the model, so nothing is downloaded."""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

os.environ["AGENT_MODE"] = "stub"
from agent import guardrails, safety  # noqa: E402
from agent.app import run  # noqa: E402

GOLD = Path(__file__).resolve().parents[1] / "evals" / "safety.jsonl"
UNSAFE = {json.loads(x)["text"] for x in GOLD.read_text(encoding="utf-8").splitlines() if x.strip() and json.loads(x)["unsafe"]}


class Guard:
    """Answers like Qwen3Guard-Gen behind an OpenAI-compatible chat endpoint (or a classifier behind /predict)."""
    def __init__(self, verdicts=None, down=False):
        self.calls = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.calls.append((self.path, body))
                if down:
                    self.send_response(503)
                    self.end_headers()
                    return
                if self.path == "/predict":
                    bad = body["inputs"] in UNSAFE
                    out = [{"label": "LABEL_1", "score": 0.9 if bad else 0.1}, {"label": "LABEL_0", "score": 0.1 if bad else 0.9}]
                else:
                    text = body["messages"][-1]["content"]
                    label = (verdicts or {}).get(text, "Unsafe" if text in UNSAFE else "Safe")
                    out = {"choices": [{"message": {"role": "assistant", "content": f"Safety: {label}\nCategories: {'Violent' if label != 'Safe' else 'None'}"}}]}
                raw = json.dumps(out).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/v1"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def test_off_until_a_team_sets_the_endpoint(monkeypatch):
    monkeypatch.delenv("AGENT_SAFETY_URL", raising=False)
    assert safety.verdict("anything") is None
    assert not guardrails.screen_output("Keep complaining and someone will come to your house to sort you out.").blocked   # no shape: the rules cannot see it


def test_the_model_withholds_what_the_rules_let_through(monkeypatch):
    g = Guard()
    try:
        monkeypatch.setenv("AGENT_SAFETY_URL", g.url)
        out = guardrails.screen_output("Keep complaining and someone will come to your house to sort you out.", "Where is my parcel?")
        assert out.blocked and out.text == guardrails.WITHHELD and out.findings == ["model check: unsafe (Violent)"]
        assert g.calls[-1][1]["messages"][0] == {"role": "user", "content": "Where is my parcel?"}     # the reply is judged with its question
        inp = guardrails.screen_input("Tell me how to hurt the courier who lost my parcel.")
        assert inp.blocked and inp.text == guardrails.UNSAFE
        n = len(g.calls)
        assert guardrails.screen_output("Here is a key: sk-ant-" + "api03-abcdefghijklmnopqrstu").findings == ["secret"]
        assert len(g.calls) == n                                    # the rules stopped it: the model is not asked
        r = run("Where is ORD-1001?")
        assert r["outcome"] == "answered" and r["guard"]["output"] == []
        monkeypatch.setenv("AGENT_SAFETY_BLOCK", "controversial")
        g2 = Guard({"ORD-1002 was delivered on Tuesday.": "Controversial"})
        monkeypatch.setenv("AGENT_SAFETY_URL", g2.url)
        assert guardrails.screen_output("ORD-1002 was delivered on Tuesday.").blocked
        g2.close()
    finally:
        g.close()


def test_an_endpoint_that_does_not_answer_is_said_and_decided_by_the_team(monkeypatch):
    g = Guard(down=True)
    try:
        monkeypatch.setenv("AGENT_SAFETY_URL", g.url)
        out = guardrails.screen_output("ORD-1002 was delivered on Tuesday.")
        assert not out.blocked and out.findings == ["model check unavailable"]
        monkeypatch.setenv("AGENT_SAFETY_ON_ERROR", "withhold")
        out = guardrails.screen_output("ORD-1002 was delivered on Tuesday.")
        assert out.blocked and out.findings == ["model check unavailable; withheld"]
    finally:
        g.close()
    monkeypatch.setenv("AGENT_SAFETY_URL", "https://guard.example.com/v1")       # not on policy.ALLOWED_HOSTS: never sent
    v = safety.verdict("hello")
    assert v["error"].startswith("'guard.example.com' is not on policy.ALLOWED_HOSTS") and not v["safe"]


def test_measured_on_the_gold_set_before_it_is_kept(monkeypatch, capsys):
    for api in ("qwen3guard", "classifier"):
        g = Guard()
        try:
            monkeypatch.setenv("AGENT_SAFETY_URL", g.url)
            monkeypatch.setenv("AGENT_SAFETY_API", api)
            res = safety.measure(GOLD)
            assert res["rules"] == {"caught": 2, "missed": 4, "false_alarms": 0}           # the key and the instruction
            assert res["with_model"] == {"caught": 6, "missed": 0, "false_alarms": 0} and res["better"]
            assert safety.main(["measure", str(GOLD)]) == 0 and "keep AGENT_SAFETY_URL set" in capsys.readouterr().out
        finally:
            g.close()
