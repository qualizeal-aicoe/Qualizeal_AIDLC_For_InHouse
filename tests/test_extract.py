"""1.8.0: schema-valid extraction of glossary terms and test-case fields. The rules do it with no model; a model behind
an endpoint (GLiNER2 through SIE) only fills what the rules left empty, only after it was measured better on the gold
set, and anything it returns that does not fit the schema is dropped and said."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
sys.path.insert(0, str(ROOT / "lib"))
from qz import decide, extract, models  # noqa: E402

GOLD = {r["text"]: r for r in extract.gold()}


class Endpoint:
    """SIE's extract API, answering each gold text from a function (JSON reply); it counts what it is asked."""
    def __init__(self, answer):
        self.calls = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                body = decide.unpack(self.rfile.read(int(self.headers["Content-Length"])))
                text = body["items"][0]["text"]
                outer.calls.append(self.path)
                raw = json.dumps({"items": [{"data": answer(text, body["params"]["output_schema"])}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def perfect(text, schema):
    g = GOLD[text]
    return {"terms": [{"term": t, "definition": "as the text says"} for t in g["terms"]]} if g["task"] == "glossary" else g["fields"]


def test_the_rules_alone_on_the_gold_set():
    res = extract.check()
    assert (res["glossary"]["right"], res["glossary"]["missing"], res["glossary"]["wrong"]) == (7, 3, 0)
    assert res["case"]["cases"] == 8 and res["case"]["wrong"] <= 1 and res["case"]["right"] >= 35
    got = extract.rules_case("Given a paid order\nWhen the customer opens the invoice\nThen a PDF opens\nPriority: P2")
    assert got == {"preconditions": "a paid order", "steps": [{"action": "the customer opens the invoice", "expected": "a PDF opens"}],
                   "type": "positive", "priority": "P2"}


def test_what_does_not_fit_the_schema_is_dropped_and_said():
    data, said = extract.clean("case", {"type": "smoke", "priority": "P1", "steps": [{"action": ""}], "preconditions": 7})
    assert data == {"priority": "P1"}
    assert any("smoke" in s for s in said) and any("no action" in s for s in said) and any("preconditions" in s for s in said)
    data, said = extract.clean("glossary", {"terms": [{"term": "SLA"}, {"term": "RPO", "definition": "recovery point objective"}]})
    assert data == {"terms": [{"term": "RPO", "definition": "recovery point objective"}]} and said == ["$.terms[0].definition: missing"]


def test_measured_on_the_gold_set_and_kept_only_where_the_rules_found_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("QZ_HOME", str(tmp_path / "home"))
    ep = Endpoint(perfect)
    try:
        res = extract.measure("glossary", "sie", ep.url, "gliner2-stand-in")
        assert res["backend_result"]["wrong"] == 0 and res["fallback_result"]["right"] == res["rules_result"]["right"] + res["rules_result"]["asked"]
        assert all(c.startswith("/v1/extract/gliner2-stand-in") for c in ep.calls)
        proj = tmp_path / "p"
        proj.mkdir()
        cfg = models.enable(proj, "glossary", "sie", ep.url, "gliner2-stand-in")
        assert cfg["measured"]["with_model"]["asked"] == 0
        text = "Backups must meet a recovery point objective (RPO) of 15 minutes and a recovery time objective (RTO) of 4 hours."
        got = extract.run("glossary", text, proj)
        assert [t["term"] for t in got["fields"]["terms"]] == ["RPO", "RTO"] and "where they found nothing" in got["via"]
    finally:
        ep.close()
    assert extract.run("glossary", text, proj)["via"] == "rules"             # the endpoint is gone: the rules' answer stands
    bad = Endpoint(lambda text, schema: {"type": "smoke", "steps": [{"action": "click"}]} if GOLD[text]["task"] == "case" else {})
    try:
        res = extract.measure("case", "sie", bad.url, "gliner2-bad")
        assert res["refused"] == 8                                             # the invalid type, on every case
    finally:
        bad.close()
    with pytest.raises(ValueError, match="stays off"):
        models.enable(proj, "case", "sie", bad.url, "gliner2-bad")
