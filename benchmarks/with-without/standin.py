"""A stand-in for the model, so the benchmark's runner can be tried with no key: it speaks the Anthropic Messages API
(streamed, as Claude Code asks for it) and plays one scripted session per task, reading the files the reference
solution touches, writing them, running the tests and answering. It knows nothing about the Studio.

What a run against it shows: that both conditions start, that the Studio's hooks run in one of them, how much the
context each request carries grows with the Studio (tokens here are estimated from each request's size at four
characters per token), and the wall-clock cost of the hooks. It says nothing about a model's work: every session
solves the task the same way.

  python3 standin.py <port>        the runner starts it with --standin; POST /_script {task, work} sets the next session"""
from __future__ import annotations

import itertools
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TASKS = Path(__file__).resolve().parent / "tasks"
ids = itertools.count(1)
STATE = {"task": "", "work": "", "sizes": [], "first": None, "body": None}


def tok(x) -> int:
    """Tokens, estimated at four characters each (the stand-in has no tokenizer)."""
    return len(json.dumps(x)) // 4


def steps(task: str, work: str) -> list[dict]:
    """The scripted session: tool calls, then the answer."""
    sol = TASKS / task / "solution"
    if task == "review":
        return [{"tool": "Bash", "input": {"command": "git show HEAD", "description": "Show the commit under review"}},
                {"text": (sol / "review.md").read_text(encoding="utf-8")}]
    out = []
    for f in sorted(p for p in sol.rglob("*") if p.is_file()):
        rel = f.relative_to(sol).as_posix()
        target = f"{work}/{rel}"
        if (Path(work) / rel).exists():
            out.append({"tool": "Read", "input": {"file_path": target}})
        out.append({"tool": "Write", "input": {"file_path": target, "content": f.read_text(encoding="utf-8")}})
    out.append({"tool": "Bash", "input": {"command": "python -m pytest -q", "description": "Run the tests"}})
    out.append({"text": "Done: the change is made and the tests pass."})
    return out


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/_stats"):                       # the size of each request in the session, for the runner
            return self._json({"sizes": STATE["sizes"], "first": STATE["first"], **({"body": STATE["body"]} if "body=1" in self.path else {})})
        self._json({"data": [{"id": "claude-standin", "type": "model", "display_name": "stand-in"}], "has_more": False})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}"
        req = json.loads(raw)
        if self.path.startswith("/_script"):
            STATE.update(task=req["task"], work=req["work"], sizes=[], first=None, body=None)
            return self._json({"ok": True})
        if "count_tokens" in self.path:
            return self._json({"input_tokens": len(raw) // 4})
        n_in = len(raw) // 4
        if req.get("tools"):
            STATE["sizes"].append(n_in)
            if STATE["first"] is None:                            # what the first request of the session is made of
                STATE["body"] = req
                STATE["first"] = {"system": tok(req.get("system") or ""), "tools": tok(req["tools"]), "n_tools": len(req["tools"]),
                                  "messages": tok(req.get("messages") or []),
                                  "mcp_tools": sorted(set(re.findall(r"mcp__[A-Za-z0-9_-]+?__[A-Za-z0-9_-]+", raw.decode("utf-8", "ignore"))))}
        if not req.get("tools"):                                  # a side request (a title, a summary): a short answer
            block, stop = {"type": "text", "text": "OK"}, "end_turn"
        else:
            done = sum(1 for m in req.get("messages", []) if m.get("role") == "assistant")
            script = steps(STATE["task"], STATE["work"])
            s = script[min(done, len(script) - 1)]
            if "tool" in s:
                block, stop = {"type": "tool_use", "id": f"toolu_{next(ids):04d}", "name": s["tool"], "input": s["input"]}, "tool_use"
            else:
                block, stop = {"type": "text", "text": s["text"]}, "end_turn"
        n_out = max(1, len(json.dumps(block)) // 4)
        mid = f"msg_{next(ids):04d}"
        if not req.get("stream"):
            return self._json({"id": mid, "type": "message", "role": "assistant", "content": [block], "model": req.get("model"),
                               "stop_reason": stop, "stop_sequence": None, "usage": {"input_tokens": n_in, "output_tokens": n_out}})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def ev(name, data):
            self.wfile.write(f"event: {name}\ndata: {json.dumps(data)}\n\n".encode())

        ev("message_start", {"type": "message_start", "message": {"id": mid, "type": "message", "role": "assistant", "content": [],
                                                                  "model": req.get("model"), "stop_reason": None, "stop_sequence": None,
                                                                  "usage": {"input_tokens": n_in, "output_tokens": 1}}})
        if block["type"] == "text":
            ev("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}})
            ev("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": block["text"]}})
        else:
            ev("content_block_start", {"type": "content_block_start", "index": 0,
                                       "content_block": {"type": "tool_use", "id": block["id"], "name": block["name"], "input": {}}})
            ev("content_block_delta", {"type": "content_block_delta", "index": 0,
                                       "delta": {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}})
        ev("content_block_stop", {"type": "content_block_stop", "index": 0})
        ev("message_delta", {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": n_out}})
        ev("message_stop", {"type": "message_stop"})
        self.wfile.flush()


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
