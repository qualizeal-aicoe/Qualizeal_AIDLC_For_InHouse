"""Dify's External Knowledge API: POST /retrieval on the knowledge server, so a Dify app can use these documents as an
external knowledge base and its own model answers from them.

Dify sends {"knowledge_id", "query", "retrieval_setting": {"top_k", "score_threshold"}} with Authorization: Bearer
<key>, and reads {"records": [{"content", "score", "title", "metadata"}]}. The passages come from the same search the
answers use ([answer] strategy: hybrid, or BM25), for the access groups in [dify] (set by whoever runs the server, never
by the request), with personal data removed by the same guard and every call in the audit log. Planted instructions
were quarantined at ingest, so none reaches Dify's model either.

The key is read from ARAG_DIFY_KEY (keychain or the platform's secret store, never arag.toml); with no key set the
endpoint is off. Errors follow Dify's suggested codes: 1001 a malformed Authorization header, 1002 a wrong key, 2001 an
unknown knowledge_id.

Scores are 0 to 1, as Dify expects: the reranker's score through a logistic curve (hybrid), or the BM25 score divided
by the best one (BM25). Dify's score_threshold filters on that number; 0.0 means no threshold."""
from __future__ import annotations

import hmac
import math
import os
import time
from types import SimpleNamespace

from . import search as S

MAX_QUERY = 500
KEY_ENV = "ARAG_DIFY_KEY"


def _err(status: int, code: int, msg: str) -> tuple[int, dict]:
    return status, {"error_code": code, "error_msg": msg}


def check_key(header: str | None) -> tuple[int, dict] | None:
    """None when the caller holds the key; else the error to send."""
    want = os.environ.get("ARAG_DIFY_KEY", "")
    if not want:
        return _err(503, 1002, "the Dify endpoint is off: set ARAG_DIFY_KEY on the knowledge server")
    parts = (header or "").split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        return _err(403, 1001, "Invalid Authorization header format. Expected 'Bearer <api-key>' format.")
    if not hmac.compare_digest(parts[1].strip().encode(), want.encode()):
        return _err(403, 1002, "Authorization failed")
    return None


def _setting(body: dict, cfg) -> tuple[int, float] | None:
    rs = body.get("retrieval_setting")
    if not isinstance(rs, dict):
        return None
    try:
        k, t = int(rs.get("top_k")), float(rs.get("score_threshold", 0.0))
    except (TypeError, ValueError):
        return None
    if k < 1 or not 0.0 <= t <= 1.0 or math.isnan(t):
        return None
    return min(k, int(cfg["dify"].get("max_top_k", 10))), t


def _scored(con, cfg, query: str, groups: list[str], k: int) -> list[tuple[S.Hit, float]]:
    """The passages and their 0-to-1 scores, from the same search the answers use."""
    cs = S.concepts(query, S.load_synonyms(cfg))
    if str(cfg["answer"].get("strategy", "bm25")) == "hybrid":
        from . import hybrid
        hits = hybrid.search(con, cfg, query, groups, cs)[:k]
        out = []
        for h in hits:
            r = getattr(h, "rerank", None)
            out.append((h, 1.0 / (1.0 + math.exp(-float(r))) if r is not None else float(h.score)))
        if out and all(getattr(h, "rerank", None) is None for h, _ in out):      # no reranker: fused scores, scaled to the best
            top = max(s for _, s in out) or 1.0
            out = [(h, s / top) for h, s in out]
        return out
    hits, _ = S.dedupe(S.search(con, cfg, query, groups, k=k, cs=cs))
    top = max((h.score for h in hits), default=0.0) or 1.0
    return [(h, max(0.0, h.score) / top) for h in hits]


def retrieval(con, cfg, body, user: str = "dify") -> tuple[int, dict]:
    """(HTTP status, JSON body) for one Dify retrieval request; the caller has already checked the key."""
    if not isinstance(body, dict):
        return _err(400, 400, "send JSON: {\"knowledge_id\", \"query\", \"retrieval_setting\": {\"top_k\", \"score_threshold\"}}")
    kid, query = body.get("knowledge_id"), body.get("query")
    if not isinstance(kid, str) or not isinstance(query, str) or not query.strip() or len(query) > MAX_QUERY:
        return _err(400, 400, f"knowledge_id and a query of 1 to {MAX_QUERY} characters are required")
    if kid != str(cfg["dify"].get("knowledge_id", "company-documents")):
        return _err(404, 2001, "Knowledge base not found")
    setting = _setting(body, cfg)
    if setting is None:
        return _err(400, 400, "retrieval_setting needs top_k (1 or more) and score_threshold (0 to 1)")
    k, threshold = setting
    start = time.perf_counter()
    groups = [str(g) for g in cfg["dify"].get("groups", ["all"])]
    from . import guard
    records, redactions = [], 0
    for h, score in _scored(con, cfg, query.strip(), groups, k):
        if score < threshold:
            continue
        text, n = guard.redact(h.text or "", cfg["guard"]["redact"])
        redactions += n
        meta = {"document": h.doc_title, "section": h.section, "doc_id": h.doc_id, "node_id": h.node_id}
        if h.page_start:
            meta["page"] = h.page_start
        records.append({"content": text, "score": round(score, 4), "title": h.doc_title, "metadata": meta})
    try:
        from . import audit
        audit.record(cfg, SimpleNamespace(user=user, question=query.strip(), strategy="dify-retrieval", refused=not records,
                                          reason="" if records else "no passage reached the score threshold", hits=[r["metadata"]["node_id"] for r in records],
                                          citations=[{"node_id": r["metadata"]["node_id"]} for r in records], redactions=redactions,
                                          flags=[f"top_k {k}", f"score_threshold {threshold}"], latency_ms=math.ceil((time.perf_counter() - start) * 1000)))
    except ImportError:
        pass
    return 200, {"records": records}
