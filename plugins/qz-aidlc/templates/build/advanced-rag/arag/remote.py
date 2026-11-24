"""Retrieval on the team's cluster instead of this computer, with no code change: [dense] embedder = "http" and
[rerank] reranker = "http" read their endpoint from [cluster] in arag.toml.

- Embeddings: any OpenAI-compatible server (SIE, Text Embeddings Inference, vLLM, Infinity, Ollama), POST /v1/embeddings.
- Reranking: SIE's scoring (POST /v1/score/{model}, MessagePack), Text Embeddings Inference (POST /rerank), or the
  Cohere-style API that Cohere, Jina, vLLM and Infinity serve (POST /v1/rerank).

Questions and sections go only to a host in [cluster] allowed_hosts (this computer by default); a key, if one is set
(ARAG_CLUSTER_KEY), goes only there too. `uv run -m arag compare --cluster --gate` measures the cluster against the
models on this computer on the golden questions; switch only when it passes.
"""
from __future__ import annotations

import json
import os
import struct
import urllib.request
from urllib.parse import urlparse

import numpy as np

LOCAL = ["localhost", "127.0.0.1"]


def _root(c: dict) -> str:
    url = str(c.get("url") or "").rstrip("/")
    if not url:
        raise SystemExit("[cluster] url is empty: name the team's endpoint, for example http://sie.internal:8080")
    host = urlparse(url).hostname or ""
    if host not in [str(h) for h in (c.get("allowed_hosts") or LOCAL)]:
        raise SystemExit(f"[cluster] url's host {host or '(none)'} is not in [cluster] allowed_hosts: questions and "
                         "sections go only to hosts the team lists")
    return url[:-3] if url.endswith("/v1") else url


def _post(url: str, body: bytes, ctype: str, timeout: float):
    key = os.environ.get("ARAG_CLUSTER_KEY", "")
    headers = {"Content-Type": ctype, "Accept": ctype, **({"Authorization": f"Bearer {key}"} if key else {})}
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw, got = r.read(), r.headers.get("Content-Type", "")
    except Exception as e:  # said plainly; the caller decides whether a question is refused
        raise SystemExit(f"The cluster at {url} did not answer ({e.__class__.__name__}): check [cluster] url, or switch "
                         "[dense] embedder and [rerank] reranker back to this computer's models") from e
    return unpack(raw) if "msgpack" in got else json.loads(raw)


def _unit(a: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(a, axis=-1, keepdims=True)
    return a / np.where(n == 0, 1, n)


class HttpEmbedder:
    def __init__(self, c: dict):
        self.root = _root(c)
        self.model = str(c.get("embed_model") or "")
        if not self.model:
            raise SystemExit("[cluster] embed_model is empty: name the embedding model the cluster serves")
        self.name = f"http:{self.model}"
        self.prefix = str(c.get("query_prefix") or "")
        self.timeout = float(c.get("timeout_s", 30))

    def _embed(self, texts: list[str]) -> np.ndarray:
        res = _post(f"{self.root}/v1/embeddings", json.dumps({"model": self.model, "input": texts}).encode(),
                    "application/json", self.timeout)
        data = sorted(res["data"], key=lambda d: d.get("index", 0))
        if len(data) != len(texts):
            raise SystemExit(f"The cluster returned {len(data)} vectors for {len(texts)} texts.")
        return _unit(np.array([d["embedding"] for d in data], dtype=np.float32))

    def passages(self, texts: list[str]) -> np.ndarray:
        return self._embed(texts) if texts else np.zeros((0, 0), dtype=np.float32)

    def query(self, text: str) -> np.ndarray:
        return self._embed([self.prefix + text])[0]


class HttpReranker:
    def __init__(self, c: dict, threshold: float):
        self.root = _root(c)
        self.model = str(c.get("rerank_model") or "")
        self.api = str(c.get("rerank_api") or "sie").lower()
        if not self.model:
            raise SystemExit("[cluster] rerank_model is empty: name the reranker the cluster serves, or keep [rerank] local")
        if self.api not in ("sie", "tei", "cohere"):
            raise SystemExit(f"[cluster] rerank_api is sie, tei or cohere, not {self.api!r}")
        self.name = f"http:{self.model}"
        self.threshold = float(c.get("min_score", threshold))
        self.timeout = float(c.get("timeout_s", 30))

    def score(self, query: str, texts: list[str]) -> list[float]:
        if not texts:
            return []
        out = [0.0] * len(texts)
        if self.api == "sie":
            body = pack({"query": {"text": query}, "items": [{"id": str(i), "text": t} for i, t in enumerate(texts)]})
            res = _post(f"{self.root}/v1/score/{self.model}", body, "application/msgpack", self.timeout)
            for s in res["scores"]:
                out[int(s["item_id"])] = float(s["score"])
        elif self.api == "tei":
            res = _post(f"{self.root}/rerank", json.dumps({"query": query, "texts": texts, "raw_scores": True}).encode(),
                        "application/json", self.timeout)
            for s in res:
                out[int(s["index"])] = float(s["score"])
        else:
            res = _post(f"{self.root}/v1/rerank", json.dumps({"model": self.model, "query": query, "documents": texts}).encode(),
                        "application/json", self.timeout)
            for s in res["results"]:
                out[int(s["index"])] = float(s["relevance_score"])
        return [round(x, 4) for x in out]


# ---- MessagePack, the part SIE's API uses (no package needed) ---------------------------------------------------

def pack(o) -> bytes:
    if o is None:
        return b"\xc0"
    if o is True:
        return b"\xc3"
    if o is False:
        return b"\xc2"
    if isinstance(o, int):
        if 0 <= o < 128:
            return bytes([o])
        if -32 <= o < 0:
            return struct.pack("b", o)
        return b"\xd3" + struct.pack(">q", o)
    if isinstance(o, float):
        return b"\xcb" + struct.pack(">d", o)
    if isinstance(o, str):
        b = o.encode("utf-8")
        n = len(b)
        head = bytes([0xA0 | n]) if n < 32 else (b"\xd9" + bytes([n]) if n < 256 else (b"\xda" + struct.pack(">H", n) if n < 65536 else b"\xdb" + struct.pack(">I", n)))
        return head + b
    if isinstance(o, (bytes, bytearray)):
        n = len(o)
        return (b"\xc4" + bytes([n]) if n < 256 else (b"\xc5" + struct.pack(">H", n) if n < 65536 else b"\xc6" + struct.pack(">I", n))) + bytes(o)
    if isinstance(o, (list, tuple)):
        n = len(o)
        head = bytes([0x90 | n]) if n < 16 else (b"\xdc" + struct.pack(">H", n) if n < 65536 else b"\xdd" + struct.pack(">I", n))
        return head + b"".join(pack(x) for x in o)
    if isinstance(o, dict):
        n = len(o)
        head = bytes([0x80 | n]) if n < 16 else (b"\xde" + struct.pack(">H", n) if n < 65536 else b"\xdf" + struct.pack(">I", n))
        return head + b"".join(pack(k) + pack(v) for k, v in o.items())
    raise TypeError(f"cannot pack {type(o).__name__}")


def unpack(b: bytes):
    def rd(i):
        t = b[i]
        if t < 0x80:
            return t, i + 1
        if t >= 0xE0:
            return t - 256, i + 1
        if 0xA0 <= t <= 0xBF:
            n = t & 0x1F
            return b[i + 1:i + 1 + n].decode("utf-8"), i + 1 + n
        if 0x90 <= t <= 0x9F:
            return arr(t & 0x0F, i + 1)
        if 0x80 <= t <= 0x8F:
            return mp(t & 0x0F, i + 1)
        fixed = {0xC0: None, 0xC2: False, 0xC3: True}
        if t in fixed:
            return fixed[t], i + 1
        num = {0xCA: (">f", 4), 0xCB: (">d", 8), 0xCC: (">B", 1), 0xCD: (">H", 2), 0xCE: (">I", 4), 0xCF: (">Q", 8),
               0xD0: (">b", 1), 0xD1: (">h", 2), 0xD2: (">i", 4), 0xD3: (">q", 8)}
        if t in num:
            f, n = num[t]
            return struct.unpack(f, b[i + 1:i + 1 + n])[0], i + 1 + n
        size = {0xD9: (">B", 1), 0xDA: (">H", 2), 0xDB: (">I", 4), 0xC4: (">B", 1), 0xC5: (">H", 2), 0xC6: (">I", 4)}
        if t in size:
            f, w = size[t]
            n = struct.unpack(f, b[i + 1:i + 1 + w])[0]
            raw = b[i + 1 + w:i + 1 + w + n]
            return (raw.decode("utf-8") if t in (0xD9, 0xDA, 0xDB) else raw), i + 1 + w + n
        if t in (0xDC, 0xDD):
            w = 2 if t == 0xDC else 4
            return arr(struct.unpack(">H" if w == 2 else ">I", b[i + 1:i + 1 + w])[0], i + 1 + w)
        if t in (0xDE, 0xDF):
            w = 2 if t == 0xDE else 4
            return mp(struct.unpack(">H" if w == 2 else ">I", b[i + 1:i + 1 + w])[0], i + 1 + w)
        raise ValueError(f"MessagePack type 0x{t:02x} is not read here")

    def arr(n, i):
        out = []
        for _ in range(n):
            v, i = rd(i)
            out.append(v)
        return out, i

    def mp(n, i):
        out = {}
        for _ in range(n):
            k, i = rd(i)
            v, i = rd(i)
            out[k] = v
        return out, i

    return rd(0)[0]
