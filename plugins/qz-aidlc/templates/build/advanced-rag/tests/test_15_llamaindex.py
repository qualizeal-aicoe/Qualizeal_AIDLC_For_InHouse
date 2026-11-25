"""LlamaIndex as an alternative retrieval path (arag/llamaindex.py), with the offline embedder and reranker (no
download). Skipped unless the option is installed: uv sync --extra llamaindex."""
import json
import sqlite3

import pytest

pytest.importorskip("llama_index.core")

from arag import answer as A  # noqa: E402
from arag import evaluate, explain, index, llamaindex  # noqa: E402


def test_access_scope_and_status_are_inside_the_query(indexed):
    cfg, con = indexed
    q = "What is the salary band for a senior engineer?"
    hits = llamaindex.search(con, cfg, q, cfg.groups("employee"), A.S.concepts(q), trace=(t := explain.Trace(cfg, q, "employee")))
    assert all(h.doc_id != "hr/salary-bands.md" for h in hits)
    assert next(s for s in t.data["steps"] if s["stage"] == "policy")["determination"] == "filtered"
    assert any(h.doc_id == "hr/salary-bands.md" for h in llamaindex.search(con, cfg, q, cfg.groups("hr"), A.S.concepts(q)))
    superseded = {r[0] for r in con.execute("SELECT doc_id FROM docs WHERE status != 'current'")}
    q2 = "How long is paid parental leave for the primary caregiver?"
    assert superseded and not superseded & {h.doc_id for h in llamaindex.search(con, cfg, q2, cfg.groups("employee"), A.S.concepts(q2))}
    assert llamaindex.search(con, cfg, q, [], A.S.concepts(q)) == []


def test_the_vectors_alone_respect_access_too(indexed):
    cfg, con = indexed
    cfg.data["llamaindex"]["fuse_bm25"] = False
    q = "salary band senior engineer"
    assert all(h.doc_id != "hr/salary-bands.md" for h in llamaindex.search(con, cfg, q, cfg.groups("employee"), A.S.concepts(q)))


def test_an_answer_goes_through_the_kits_own_answer_checks_and_trace(indexed):
    cfg, con = indexed
    ans = A.answer(con, cfg, "How many days of annual leave do full-time employees get?", "employee", "llamaindex")
    assert ans.strategy == "llamaindex" and not ans.refused and "22" in ans.text
    assert ans.citations[0]["doc_id"] == "hr/leave-policy.md" and ans.trace
    stages = [s["stage"] for s in explain.load(cfg, ans.trace)["steps"]]
    assert "exploration" in stages and "focus" in stages
    nothing = A.answer(con, cfg, "What is the capital of Mongolia?", "employee", "llamaindex")
    assert nothing.refused


def test_the_index_is_kept_and_built_again_only_when_the_kits_index_changes(indexed):
    cfg, con = indexed
    llamaindex._INDEX.clear()
    llamaindex.build(con, cfg)
    dest = cfg.root / cfg["llamaindex"]["path"]
    built = json.loads((dest / "built.json").read_text(encoding="utf-8"))
    assert built["sections"] > 0 and built["nodes"] >= built["sections"] and built["embedder"] == "hash-512"
    llamaindex._INDEX.clear()
    assert llamaindex.load(con, cfg) is not None and json.loads((dest / "built.json").read_text())["fingerprint"] == built["fingerprint"]
    w = sqlite3.connect(cfg.path("index", "path"))                         # the kit's index changes (an ingest)
    w.execute("UPDATE nodes SET text = text || ' Changed.' WHERE rowid = (SELECT min(rowid) FROM nodes)")
    w.commit()
    w.close()
    llamaindex._INDEX.clear()
    llamaindex.load(index.connect(cfg), cfg)
    assert json.loads((dest / "built.json").read_text())["fingerprint"] != built["fingerprint"]


def test_compare_scores_it_beside_bm25_and_hybrid_without_moving_the_gate(indexed, capsys):
    cfg, con = indexed
    evaluate.compare(cfg, None, False, ["llamaindex"])
    rep = json.loads((cfg.path("eval", "results") / "compare.json").read_text())
    assert {"bm25", "hybrid", "llamaindex"} <= set(rep) and rep["llamaindex"]["safety_violations"] == 0
    assert "llamaindex" in capsys.readouterr().out
