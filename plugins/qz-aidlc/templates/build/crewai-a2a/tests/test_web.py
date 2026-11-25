"""The support console (web/) and what it relies on: the server serves only the console's own files, an approver sees
what waits and nobody else does, and a page hosted elsewhere may call the interface only from an origin a person named
in AGENT_CORS_ORIGINS. The console's flows themselves are tested in a browser by tests/acceptance."""
import json
import os
import threading
import urllib.error
import urllib.request

import pytest

os.environ["AGENT_MODE"] = "stub"
from agent import server  # noqa: E402

REFUND = "Refund ORD-1002, it arrived damaged"
PAGES = "https://desk-demo.github.io"


@pytest.fixture()
def base(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_STATE_DB", str(tmp_path / "state.db"))
    monkeypatch.setenv("AGENT_AUDIT_LOG", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("AGENT_IDENTITY", "demo")
    monkeypatch.delenv("AGENT_CORS_ORIGINS", raising=False)
    httpd = server.serve("127.0.0.1", 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def raw(url: str, method: str = "GET", headers=None, body=None):
    req = urllib.request.Request(url, method=method, headers=headers or {}, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=60) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def test_the_console_is_served_with_its_files_and_nothing_else(base):
    st, h, body = raw(base + "/")
    assert st == 200 and h["Content-Type"].startswith("text/html") and b'data-testid="ask"' in body
    assert "default-src 'self'" in h["Content-Security-Policy"] and h["X-Content-Type-Options"] == "nosniff"
    for name, kind in (("console.js", "text/javascript"), ("console.css", "text/css"), ("config.js", "text/javascript")):
        st, h, _ = raw(f"{base}/web/{name}")
        assert st == 200 and h["Content-Type"].startswith(kind), name
    for bad in ("/web/../agent/policy.py", "/web/%2e%2e/agent/policy.py", "/web/nothere.js", "/web/console.py", "/agent/policy.py", "/web/"):
        assert raw(base + bad)[0] == 404, bad


def test_an_approver_sees_what_waits_and_nobody_else_does(base):
    st, _, body = raw(base + "/ask", "POST", {"X-Demo-User": "sam", "Content-Type": "application/json"}, {"message": REFUND})
    r = json.loads(body)
    assert st == 202 and r["outcome"] == "awaiting_approval"
    st, _, body = raw(base + "/runs", headers={"X-Demo-User": "ana"})
    waits = json.loads(body)["waiting"]
    assert st == 200 and [w["thread"] for w in waits] == [r["thread_id"]]
    assert waits[0]["asked_by"] == "sam" and waits[0]["waiting_for"][0]["name"] == "issue_refund"
    assert waits[0]["waiting_for"][0]["args"]["order_id"] == "ORD-1002"
    assert raw(base + "/runs", headers={"X-Demo-User": "sam"})[0] == 403
    assert raw(base + "/runs", headers={"X-Demo-User": "vic"})[0] == 403
    assert raw(base + "/runs")[0] == 401


def test_a_page_elsewhere_is_answered_only_from_an_origin_a_person_named(base, monkeypatch):
    ask = {"Origin": PAGES, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type,x-demo-user",
           "Access-Control-Request-Private-Network": "true"}
    st, h, _ = raw(base + "/ask", "OPTIONS", ask)
    assert st == 403 and "Access-Control-Allow-Origin" not in h                     # none by default
    monkeypatch.setenv("AGENT_CORS_ORIGINS", f"{PAGES}, *, http://evil.example, https://")
    assert server.cors_origins() == {PAGES}                                           # never *, never plain http elsewhere
    st, h, _ = raw(base + "/ask", "OPTIONS", ask)
    assert st == 204 and h["Access-Control-Allow-Origin"] == PAGES and h["Access-Control-Allow-Private-Network"] == "true"
    assert "X-Demo-User" in h["Access-Control-Allow-Headers"] and h["Vary"] == "Origin"
    st, h, _ = raw(base + "/health", headers={"Origin": PAGES})
    assert st == 200 and h["Access-Control-Allow-Origin"] == PAGES
    st, h, _ = raw(base + "/health", headers={"Origin": "https://other.example"})
    assert st == 200 and "Access-Control-Allow-Origin" not in h
    assert raw(base + "/ask", "OPTIONS", {**ask, "Origin": "https://other.example"})[0] == 403
