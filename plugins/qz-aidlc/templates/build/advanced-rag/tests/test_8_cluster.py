"""Retrieval on the team's cluster with no code change: the embedder and reranker over HTTP (OpenAI-compatible
embeddings; SIE's scoring, Text Embeddings Inference or the Cohere-style API), only to listed hosts, and the gate
that decides between this computer and the cluster on the golden questions. A stand-in endpoint on this computer
plays the cluster, serving the offline models' own numbers (or nonsense), so nothing is downloaded."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
import pytest

from arag import embed, evaluate, remote, rerank


class Cluster:
    def __init__(self, nonsense: bool = False):
        self.calls = []
        here, overlap = embed.HashEmbedder(), rerank.OverlapReranker(0.6)
        rng = np.random.default_rng(7)
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                outer.calls.append(self.path)
                if self.path == "/v1/embeddings":
                    body = json.loads(raw)
                    vs = rng.normal(size=(len(body["input"]), 64)) if nonsense else here.passages(body["input"])
                    out, ctype = {"data": [{"index": i, "embedding": [float(x) for x in v]} for i, v in enumerate(vs)]}, "json"
                elif self.path.startswith("/v1/score/"):
                    body = remote.unpack(raw)
                    s = overlap.score(body["query"]["text"], [it["text"] for it in body["items"]])
                    ranked = sorted(range(len(s)), key=lambda i: -s[i])
                    out, ctype = {"model": self.path.split("/v1/score/")[1], "scores": [
                        {"item_id": body["items"][i]["id"], "score": s[i], "rank": r} for r, i in enumerate(ranked)]}, "msgpack"
                elif self.path == "/rerank":
                    body = json.loads(raw)
                    s = overlap.score(body["query"], body["texts"])
                    out, ctype = sorted([{"index": i, "score": x} for i, x in enumerate(s)], key=lambda d: -d["score"]), "json"
                elif self.path == "/v1/rerank":
                    body = json.loads(raw)
                    s = overlap.score(body["query"], body["documents"])
                    out, ctype = {"results": [{"index": i, "relevance_score": x} for i, x in enumerate(s)]}, "json"
                else:
                    self.send_response(404)
                    self.end_headers()
                    return
                data = remote.pack(out) if ctype == "msgpack" else json.dumps(out).encode()
                self.send_response(200)
                self.send_header("Content-Type", f"application/{ctype}")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


@pytest.fixture
def cluster():
    c = Cluster()
    yield c
    c.close()


def test_the_cluster_embeds_and_reranks_like_the_models_it_serves(cluster):
    c = {"url": cluster.url + "/v1", "embed_model": "stand-in", "rerank_model": "stand-in-reranker", "min_score": 0.6}
    e = remote.HttpEmbedder(c)
    texts = ["annual leave days", "office opening hours"]
    assert e.name == "http:stand-in" and np.allclose(e.passages(texts), embed.HashEmbedder().passages(texts), atol=1e-6)
    assert np.allclose(e.query("annual leave days"), embed.HashEmbedder().query("annual leave days"), atol=1e-6)
    want = rerank.OverlapReranker(0.6).score("How many days of annual leave?", ["Annual leave is 25 days.", "The office opens at 8."])
    for api in ("sie", "tei", "cohere"):
        r = remote.HttpReranker({**c, "rerank_api": api}, -7.0)
        assert r.score("How many days of annual leave?", ["Annual leave is 25 days.", "The office opens at 8."]) == want, api
        assert r.threshold == 0.6                                      # the cluster reranker's own scale
    assert {"/v1/embeddings", "/v1/score/stand-in-reranker", "/rerank", "/v1/rerank"} <= set(cluster.calls)
    assert remote.unpack(remote.pack({"a": [1, -3, 2.5, "x" * 40, None, True, b"\x00"]})) == {"a": [1, -3, 2.5, "x" * 40, None, True, b"\x00"]}


def test_questions_and_sections_go_only_to_listed_hosts():
    for make in (lambda c: remote.HttpEmbedder(c), lambda c: remote.HttpReranker(c, -7.0)):
        with pytest.raises(SystemExit, match="allowed_hosts"):
            make({"url": "https://embeddings.example.com", "embed_model": "m", "rerank_model": "m"})
        with pytest.raises(SystemExit, match="url is empty"):
            make({"url": "", "embed_model": "m", "rerank_model": "m"})


def test_the_gate_moves_retrieval_to_the_cluster_only_when_it_is_as_good(indexed, capsys):
    cfg, _ = indexed
    good = Cluster()
    try:
        cfg.data["cluster"].update({"url": good.url, "embed_model": "stand-in"})
        assert evaluate.compare_cluster(cfg, None, True) == 0
        out = capsys.readouterr().out
        assert "The cluster is at least as good" in out and "sections embedded by the cluster" in out
    finally:
        good.close()
    bad = Cluster(nonsense=True)
    try:
        cfg.data["cluster"].update({"url": bad.url, "embed_model": "nonsense"})
        assert evaluate.compare_cluster(cfg, None, True) == 1
        out = capsys.readouterr().out
        assert "GATE: dense_recall@5" in out and "Retrieval stays on this computer." in out   # BM25 alone would have hidden it
    finally:
        bad.close()
    cfg.data["dense"]["embedder"] = "http"
    with pytest.raises(SystemExit, match="already http"):
        evaluate.compare_cluster(cfg, None, True)
