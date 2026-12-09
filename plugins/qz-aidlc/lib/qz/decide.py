"""Typed decisions from a small model, as an alternative to the rules for two narrow questions: what a mid-run
message does to the work in progress, and which route a request takes.

Backends:
- laya: the laya-multilingual decision model (ONNX, pinned in policy/qz-models.json), in this process on the CPU with
  ONNX Runtime and the model's own tokenizer. One sequence per question, in the model's documented layout:
  [CLS] <type> question: <instructions> [SEP] [MASK] option ... [SEP] <state> [SEP], one score per [MASK]; the
  probabilities are the softmax of those scores at the model's temperature.
- sie: any endpoint that speaks SIE's extract API (POST /v1/extract/<model>, a msgpack body with an output_schema of
  typed questions), for example SIE serving GLiNER2.5-Decide or laya on a team's own cluster.
- rules: what the Studio does without a model (policy/qz-midrun.json, policy/qz-routes.json).

The packages a backend needs (onnxruntime, tokenizers) are imported only when it runs. Nothing is sent anywhere but
the endpoint a project names. Standard library otherwise."""
from __future__ import annotations

import json
import math
import struct
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

from .util import PLUGIN_ROOT

MIDRUN_QUESTION = {
    "type": "choice",
    "instructions": "The person sent this message while an AI agent was working on a task. What does the message do to the work in progress?",
    "criteria": {
        "addition": "adds something new to the work in progress",
        "correction": "changes or fixes something already done",
        "separate": "asks for something else, separate from the current work",
        "cancel": "stops, pauses or drops the work",
        "progress": "asks how the work is going",
        "reply": "answers the agent's own question or approves",
    },
}


# ---------------------------------------------------------------------- msgpack, the subset SIE's API uses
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
    def one(i):
        t = b[i]
        if t < 0x80:
            return t, i + 1
        if t >= 0xE0:
            return t - 256, i + 1
        if 0x80 <= t <= 0x8F:
            return _map(i + 1, t & 0x0F)
        if 0x90 <= t <= 0x9F:
            return _arr(i + 1, t & 0x0F)
        if 0xA0 <= t <= 0xBF:
            n = t & 0x1F
            return b[i + 1:i + 1 + n].decode("utf-8"), i + 1 + n
        fixed = {0xC0: (None, 1), 0xC2: (False, 1), 0xC3: (True, 1)}
        if t in fixed:
            v, k = fixed[t]
            return v, i + k
        if t in (0xC4, 0xC5, 0xC6, 0xD9, 0xDA, 0xDB):
            w = {0xC4: 1, 0xC5: 2, 0xC6: 4, 0xD9: 1, 0xDA: 2, 0xDB: 4}[t]
            n = int.from_bytes(b[i + 1:i + 1 + w], "big")
            raw = b[i + 1 + w:i + 1 + w + n]
            return (raw.decode("utf-8") if t >= 0xD9 else bytes(raw)), i + 1 + w + n
        if t == 0xCA:
            return struct.unpack(">f", b[i + 1:i + 5])[0], i + 5
        if t == 0xCB:
            return struct.unpack(">d", b[i + 1:i + 9])[0], i + 9
        ints = {0xCC: (">B", 1), 0xCD: (">H", 2), 0xCE: (">I", 4), 0xCF: (">Q", 8), 0xD0: (">b", 1), 0xD1: (">h", 2), 0xD2: (">i", 4), 0xD3: (">q", 8)}
        if t in ints:
            f, w = ints[t]
            return struct.unpack(f, b[i + 1:i + 1 + w])[0], i + 1 + w
        if t in (0xDC, 0xDD):
            w = 2 if t == 0xDC else 4
            return _arr(i + 1 + w, int.from_bytes(b[i + 1:i + 1 + w], "big"))
        if t in (0xDE, 0xDF):
            w = 2 if t == 0xDE else 4
            return _map(i + 1 + w, int.from_bytes(b[i + 1:i + 1 + w], "big"))
        raise ValueError(f"msgpack type 0x{t:02x} is not read here")

    def _arr(i, n):
        out = []
        for _ in range(n):
            v, i = one(i)
            out.append(v)
        return out, i

    def _map(i, n):
        out = {}
        for _ in range(n):
            k, i = one(i)
            v, i = one(i)
            out[k] = v
        return out, i

    return one(0)[0]


# ---------------------------------------------------------------------- the laya model, in process
def _softmax(xs: list[float], t: float = 1.0) -> list[float]:
    m = max(xs)
    e = [math.exp((x - m) / t) for x in xs]
    s = sum(e)
    return [x / s for x in e]


class Laya:
    """laya-multilingual on the CPU. One forward pass per question; the questions of one call run as one batch."""

    def __init__(self, name: str = "laya-multilingual"):
        from . import models
        import onnxruntime as ort                                  # noqa: only this backend needs it
        from tokenizers import Tokenizer
        miss = models.verify(name)
        if miss:
            raise ValueError(f"{name} is not here, or a file changed ({', '.join(miss[:3])}): run qz models pull {name}.")
        d = models.path_of(name)
        self.revision = models.registry()[name]["revision"]
        self.cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
        self.laya = self.cfg.get("laya") or {}
        tc = json.loads((d / "tokenizer_config.json").read_text(encoding="utf-8"))
        self.tok = Tokenizer.from_file(str(d / "tokenizer.json"))

        def tid(key: str, fallback: int) -> int:
            v = tc.get(key)
            s = v.get("content") if isinstance(v, dict) else v
            return self.tok.token_to_id(s) if s and self.tok.token_to_id(s) is not None else fallback
        self.cls = tid("cls_token", int(self.cfg.get("cls_token_id", 1)))
        self.sep = tid("sep_token", int(self.cfg.get("sep_token_id", 1)))
        self.mask = tid("mask_token", int(self.cfg.get("mask_token_id", 4)))
        self.mask_text = (tc.get("mask_token") or {}).get("content") if isinstance(tc.get("mask_token"), dict) else (tc.get("mask_token") or "[MASK]")
        so = ort.SessionOptions()
        so.log_severity_level = 3
        self.sess = ort.InferenceSession(str(d / "onnx" / "model.onnx"), so, providers=["CPUExecutionProvider"])

    def _enc(self, text: str, cap: int | None = None) -> list[int]:
        ids = self.tok.encode(text.replace(self.mask_text or "[MASK]", " "), add_special_tokens=False).ids
        return ids[:cap] if cap else ids

    def _options(self, q: dict) -> list[str]:
        crit = q.get("criteria") or {}
        if q["type"] == "choice":
            return [str(k) if v in (None, "") else f"{k}: {v}" for k, v in crit.items()]
        if q["type"] == "score":
            return [f"level {i}: {c}" for i, c in enumerate(crit)]
        return ["false: no, the statement does not hold", "true: yes, the statement holds"]

    def sequence(self, state: str, q: dict) -> tuple[list[int], list[int]]:
        max_len, head_max = int(self.laya.get("max_len", 1024)), int(self.laya.get("head_max_len", 256))
        per_cap = int(self.laya.get("max_option_tokens", 48))
        head = self._enc(f"{q['type']} question: {q['instructions']}")
        opts = [[self.mask] + self._enc(" " + o, per_cap) for o in self._options(q)]
        budget = head_max - sum(len(o) for o in opts)
        if budget < 16:
            per = max(4, (head_max - 16) // max(1, len(opts)))
            opts = [o[:per] for o in opts]
            budget = head_max - sum(len(o) for o in opts)
        ids = [self.cls] + head[: max(8, budget)] + [self.sep]
        markers = []
        for o in opts:
            markers.append(len(ids))
            ids += o
        ids.append(self.sep)
        room = max(0, max_len - len(ids) - 1)
        ids = ids + self._enc(state)[:room] + [self.sep]
        return ids[:max_len], [m for m in markers if m < max_len]

    def ask(self, state: str, questions: dict) -> dict:
        import numpy as np
        qt = {"choice": 0, "score": 1, "noul": 2}
        rows = [(qid, q, *self.sequence(state, q)) for qid, q in questions.items()]
        s = max(len(r[2]) for r in rows)
        k = max(len(r[3]) for r in rows)
        ids = np.zeros((len(rows), s), dtype=np.int64)
        att = np.zeros((len(rows), s), dtype=np.int64)
        mpos = np.zeros((len(rows), k), dtype=np.int64)
        mmask = np.zeros((len(rows), k), dtype=bool)
        qtype = np.zeros((len(rows),), dtype=np.int64)
        for i, (_, q, seq, markers) in enumerate(rows):
            ids[i, :len(seq)] = seq
            att[i, :len(seq)] = 1
            mpos[i, :len(markers)] = markers
            mmask[i, :len(markers)] = True
            qtype[i] = qt[q["type"]]
        logits = self.sess.run(["logits"], {"input_ids": ids, "attention_mask": att, "marker_pos": mpos, "marker_mask": mmask, "qtype": qtype})[0]
        temps = self.laya.get("temperature") or [1.0, 1.0, 1.0]
        lo, hi = (self.laya.get("temperature_clamp") or [0.5, 5.0])
        out = {}
        for i, (qid, q, _, markers) in enumerate(rows):
            t = min(max(float(temps[qt[q["type"]]]), lo), hi)
            probs = _softmax([float(x) for x in logits[i, :len(markers)]], t)
            labels = list((q.get("criteria") or {}).keys()) if q["type"] == "choice" else (
                [str(j) for j in range(len(probs))] if q["type"] == "score" else ["false", "true"])
            p = dict(zip(labels, probs))
            top = max(p, key=p.get)
            out[qid] = {"type": q["type"], "choice": top, "probabilities": p, "confidence": p[top]}
        return out


# ---------------------------------------------------------------------- an SIE-compatible endpoint
class SIE:
    def __init__(self, url: str, model: str, timeout: float = 30.0):
        if not url or not model:
            raise ValueError("The sie backend needs the endpoint and the model: --url http://<your SIE>:8080 --model <name>.")
        self.url, self.model, self.timeout = url.rstrip("/"), model, timeout
        self.revision = model

    def ask(self, state: str, questions: dict) -> dict:
        body = pack({"items": [{"text": state}], "params": {"output_schema": questions}})
        req = urllib.request.Request(f"{self.url}/v1/extract/{self.model}", data=body, method="POST",
                                     headers={"Content-Type": "application/msgpack", "Accept": "application/msgpack"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            raw = r.read()
            ctype = r.headers.get("Content-Type", "")
        res = json.loads(raw) if "json" in ctype else unpack(raw)
        data = (res.get("items") or [{}])[0].get("data") or {}
        out = {}
        for qid in questions:
            a = data.get(qid) or {}
            p = {str(k): float(v) for k, v in (a.get("probabilities") or {}).items()}
            if not p:
                raise ValueError(f"The endpoint gave no probabilities for {qid}.")
            top = max(p, key=p.get)
            out[qid] = {"type": a.get("type", questions[qid]["type"]), "choice": top, "probabilities": p, "confidence": p[top]}
        return out


@lru_cache(maxsize=4)
def _laya(name: str = "laya-multilingual") -> Laya:
    return Laya(name)


def backend(name: str, url: str = "", model: str = ""):
    if name == "laya":
        return _laya()
    if name == "sie":
        return SIE(url, model)
    raise ValueError(f"No decision backend {name}: laya or sie.")


def revision_of(name: str, model: str = "") -> str:
    from . import models
    return models.registry()["laya-multilingual"]["revision"] if name == "laya" else (model or "endpoint")


# ---------------------------------------------------------------------- the two tasks
def midrun_label(b, text: str, floor: float) -> dict:
    a = b.ask(text, {"label": MIDRUN_QUESTION})["label"]
    label = "answer" if a["choice"] == "reply" else a["choice"]
    return {"label": label, "confidence": round(a["confidence"], 3), "ask": a["confidence"] < floor,
            "scores": {("answer" if k == "reply" else k): round(v, 3) for k, v in a["probabilities"].items()}, "cues": ["model"]}


def route_question() -> dict:
    from . import router
    crit = {r["id"]: r.get("why", "") for r in router.rules()["routes"]}
    crit["none"] = "none of these: answer directly"
    return {"type": "choice", "instructions": "Which tool fits this request best?", "criteria": crit}


def measure(task: str, name: str, url: str = "", model: str = "") -> dict:
    """The task's gold set three ways: the rules, the backend alone, and the backend only where the rules are unsure
    (the mid-run rules would ask; the router found no route). Only the last can be turned on, so it is what the gate
    judges; the numbers are kept for qz models enable."""
    from . import midrun, models
    b = backend(name, url, model)
    floor = float(midrun.policy()["floor"])
    t0, n = time.time(), 0
    rows = []
    if task == "midrun":
        rules = {r["id"]: r for r in midrun.check()["rows"] if r["group"] in ("midrun", "reply")}
        for c in [c for c in midrun.gold() if not c.get("move")]:
            got = midrun_label(b, c["text"], floor)
            n += 1
            exp, rv = c["label"], rules[c["id"]]["verdict"]
            verdict = "asked" if got["ask"] else ("right" if got["label"] == exp else "wrong")
            rows.append({"id": c["id"], "expected": exp, "got": got["label"], "confidence": got["confidence"], "verdict": verdict,
                         "rules": rv, "fallback": verdict if rv == "asked" else rv})
    elif task == "route":
        from . import router
        q = route_question()
        gold = [json.loads(x) for x in (PLUGIN_ROOT / "policy" / "qz-routes-golden.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        for g in gold:
            r = router.classify(g["prompt"])
            rv = "right" if (r or {}).get("id") == g.get("route") else "wrong"
            a = b.ask(g["prompt"], {"route": q})["route"]
            n += 1
            got = None if a["choice"] == "none" else a["choice"]
            sure = a["confidence"] >= floor
            verdict = "right" if sure and got == g.get("route") else ("wrong" if sure else "asked")
            fb = rv if r or not sure or got is None else ("right" if got == g.get("route") else "wrong")
            rows.append({"prompt": g["prompt"][:60], "expected": g.get("route"), "got": got, "confidence": round(a["confidence"], 3),
                         "verdict": verdict, "rules": rv, "fallback": fb})
    else:
        raise ValueError(f"No task {task}.")
    ms = int((time.time() - t0) * 1000 / max(1, n))
    count = lambda key: {v: sum(r[key] == v for r in rows) for v in ("right", "asked", "wrong")}
    out = {"cases": n, "rules_result": count("rules"), "backend_result": count("verdict"), "fallback_result": count("fallback"),
           "ms_per_case": ms, "rows": rows, "revision": revision_of(name, model), "floor": floor}
    models.record(task, name, out["revision"], out)
    return out


# ---------------------------------------------------------------------- at run time: only where the rules are unsure
def kept(proj, task: str) -> dict | None:
    """The backend a project turned on for a task, while it still is the one measured: the same pinned revision (a new
    pin means measuring again) and, for the in-process model, the files here. None means the rules decide alone."""
    from . import models
    cfg = models.enabled(proj, task)
    if not cfg:
        return None
    try:
        if cfg.get("revision") != revision_of(cfg["backend"], cfg.get("model", "")):
            return None
        if cfg["backend"] == "laya" and models.status("laya-multilingual").get("here") is not True:
            return None
    except (KeyError, ValueError, OSError):
        return None
    return cfg


def second_opinion(proj, task: str, text: str) -> dict | None:
    """The kept backend's answer for one message, or None (nothing kept, below the floor, or the backend failed: the
    rules' own result then stands, so a slow or broken model never blocks the prompt)."""
    cfg = kept(proj, task)
    if not cfg:
        return None
    try:
        from . import midrun
        floor = float(midrun.policy()["floor"])
        b = backend(cfg["backend"], cfg.get("url", ""), cfg.get("model", ""))
        if isinstance(b, SIE):
            b.timeout = float(cfg.get("timeout", 3.0))
        if task == "midrun":
            got = midrun_label(b, text, floor)
            return None if got["ask"] else {**got, "cues": [f"model {cfg['backend']} where the rules were unsure"]}
        a = b.ask(text, {"route": route_question()})["route"]
        if a["confidence"] < floor or a["choice"] == "none":
            return None
        return {"id": a["choice"], "confidence": round(a["confidence"], 3), "via": cfg["backend"]}
    except Exception:                                   # noqa: BLE001 - any failure leaves the rules' answer
        return None
