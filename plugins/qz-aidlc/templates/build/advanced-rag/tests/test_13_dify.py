"""Dify's External Knowledge API (arag/dify.py): the request and reply Dify's docs define, the key, the access groups
from [dify], scores from 0 to 1 that score_threshold filters, personal data removed, and every call in the audit log."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

server = pytest.importorskip("arag.server", reason="stage 7 not built yet")
dify = pytest.importorskip("arag.dify", reason="the Dify endpoint is not built yet")
KEY = "dify-test-key-not-a-secret"


@pytest.fixture
def url(indexed, monkeypatch):
    cfg, con = indexed
    monkeypatch.setenv("ARAG_DIFY_KEY", KEY)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(cfg, con, None))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}", cfg
    httpd.shutdown()


def ask(url, body, auth=f"Bearer {KEY}"):
    req = urllib.request.Request(url + "/retrieval", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **({"Authorization": auth} if auth is not None else {})})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


Q = {"knowledge_id": "company-documents", "query": "What is the hotel cap for international trips?", "retrieval_setting": {"top_k": 3, "score_threshold": 0.0}}


def test_dify_gets_records_in_the_shape_it_reads(url):
    base, _ = url
    st, out = ask(base, Q)
    assert st == 200 and 1 <= len(out["records"]) <= 3
    first = out["records"][0]
    assert set(first) == {"content", "score", "title", "metadata"} and isinstance(first["metadata"], dict)        # never null
    assert "250" in " ".join(r["content"] for r in out["records"]) and 0.0 <= first["score"] <= 1.0 and first["title"]
    assert [r["score"] for r in out["records"]] == sorted((r["score"] for r in out["records"]), reverse=True)


def test_the_threshold_and_top_k_are_kept(url):
    base, cfg = url
    _, every = ask(base, {**Q, "retrieval_setting": {"top_k": 50, "score_threshold": 0.0}})
    assert len(every["records"]) <= cfg["dify"]["max_top_k"]                                                    # capped by [dify]
    _, strict = ask(base, {**Q, "retrieval_setting": {"top_k": 5, "score_threshold": 0.999}})
    assert all(r["score"] >= 0.999 for r in strict["records"])
    _, none = ask(base, {**Q, "query": "zebra quantum marmalade", "retrieval_setting": {"top_k": 3, "score_threshold": 0.5}})
    assert none == {"records": []}


def test_the_key_and_the_knowledge_id_are_checked_the_way_dify_expects(url, monkeypatch):
    base, _ = url
    assert ask(base, Q, auth=None) == (403, {"error_code": 1001, "error_msg": "Invalid Authorization header format. Expected 'Bearer <api-key>' format."})
    assert ask(base, Q, auth="Bearer wrong")[1]["error_code"] == 1002 and ask(base, Q, auth="Basic x")[1]["error_code"] == 1001
    assert ask(base, {**Q, "knowledge_id": "someone-elses"}) == (404, {"error_code": 2001, "error_msg": "Knowledge base not found"})
    for bad in ({**Q, "retrieval_setting": {"top_k": 0, "score_threshold": 0.5}}, {**Q, "retrieval_setting": {"top_k": 3, "score_threshold": 2}},
                {**Q, "query": ""}, {"query": "x"}):
        assert ask(base, bad)[0] == 400, bad
    monkeypatch.delenv("ARAG_DIFY_KEY")
    assert ask(base, Q)[0] == 503                                                                             # no key: the endpoint is off


def test_dify_reads_only_what_its_groups_may_and_the_audit_log_has_each_call(url):
    base, cfg = url
    hr_only = {**Q, "query": "salary bands for promotions", "retrieval_setting": {"top_k": 10, "score_threshold": 0.0}}
    _, as_all = ask(base, hr_only)
    readable = {r["metadata"]["doc_id"] for r in as_all["records"]}
    from arag import index
    con = index.connect(cfg)
    hidden = {d for (d,) in con.execute("SELECT doc_id FROM docs WHERE doc_id NOT IN (SELECT doc_id FROM doc_acl WHERE grp = 'all')")}
    assert hidden and not readable & hidden                                                                   # [dify] groups = ["all"]
    rows = [json.loads(x) for x in cfg.path("audit", "path").read_text(encoding="utf-8").splitlines()]
    assert rows[-1]["user"] == "dify" and rows[-1]["strategy"] == "dify-retrieval" and KEY not in json.dumps(rows)


def test_personal_data_in_a_passage_is_removed_before_it_leaves(indexed, monkeypatch):
    cfg, con = indexed
    from arag import search as S
    hit = S.Hit(1, "n1", "d1", "Doc", "Sec", "Doc > Sec", "Call 555-123-4567 or use card 4111 1111 1111 1111.", None, None, 3.0)
    monkeypatch.setattr(dify, "_scored", lambda *a, **k: [(hit, 0.9)])
    st, out = dify.retrieval(con, cfg, Q)
    assert st == 200 and "4111 1111 1111 1111" not in out["records"][0]["content"] and "555-123-4567" not in out["records"][0]["content"]
