"""The agent over HTTP: ask, answer what waits for a person, and health. A waiting run lives in the state database
(agent/durable.py), so a restart, a deploy or a rollback does not lose it, and any instance can answer it.

  GET  /                                the support console (web/): ask, and, for an approver, answer what waits
  GET  /health                          {"status": "ok", "waiting": n}: no sign-in, for the container check and the platform
  POST /ask                {"message"}  the result; a run that waits says so, with its thread
  GET  /runs                            the runs that wait for a person, with what each waits for (approvers only)
  GET  /runs/<thread>                   how the run stands and what waits (its asker or an approver)
  POST /runs/<thread>/approve           the result after a person's yes
  POST /runs/<thread>/decline           the result after a person's no
  POST /runs/<thread>/decided {"approve"}  in shadow: what a person did about the agent's proposal (agent/rollout.py)

Who is asking comes from the identity provider, never from the body (go-live gate 1): AGENT_IDENTITY=oidc checks the
provider's token (Authorization: Bearer ...) against its published keys, issuer and audience; proxy takes the headers an
identity-aware proxy sets, from the proxy's own addresses only; demo (the default, for a laptop) takes a demo user named
in X-Demo-User and is refused when APP_ENV says production. The role is the first of policy.GROUP_ROLES the person's
groups name (gate 2); approving needs one of policy.APPROVER_GROUPS, and nobody approves a request they made.

The console is served from this process, so it needs no cross-origin rule. A copy hosted elsewhere (the project's
GitHub Pages site) may call this interface only from an origin named in AGENT_CORS_ORIGINS (comma-separated, exact,
https or a loopback http; none by default).

Backpressure: at most policy.MAX_RUNS_AT_ONCE runs at once, policy.QUEUE more waiting up to policy.QUEUE_WAIT_S for a
turn, and policy.RATE_PER_MINUTE requests a minute for each person. Past any of them the answer is 429 with
Retry-After, before a run starts: a refused request leaves no thread, no state and nothing changed. Every reply is
checked against REPLY_SCHEMA before it is sent; one that does not fit is never sent (500, and an audit line).

  python -m agent.server [--host 127.0.0.1] [--port 8080]"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import app, audit, durable, guardrails, identity, policy, rollout

MAX_BODY = 64 * 1024
MAX_MESSAGE = 4000
TIMEOUT_S = 30           # a client that sends nothing for this long is dropped, so it cannot hold a thread
THREAD = re.compile(r"^/runs/([0-9a-f]{32})(?:/(approve|decline|decided))?$")
WEB = Path(__file__).resolve().parent.parent / "web"
STATIC = re.compile(r"^/web/([a-z0-9][a-z0-9_-]*\.(html|js|css|svg|png))$")
TYPES = {"html": "text/html; charset=utf-8", "js": "text/javascript; charset=utf-8", "css": "text/css; charset=utf-8",
         "svg": "image/svg+xml", "png": "image/png"}
ORIGIN = re.compile(r"^(https://[a-z0-9.-]+(:\d+)?|http://(127\.0\.0\.1|localhost)(:\d+)?)$")
OUTCOMES = ["acted", "answered", "refused", "withheld", "awaiting_approval", "proposed", "declined", "failed"]
CALL = {"type": "object", "required": ["name", "status"], "properties": {"name": {"type": "string", "maxLength": 200},
        "status": {"type": "string", "enum": ["ok", "pending", "denied", "invalid", "proposed", "not_allowed", "failed", "error", "refused"]},
        "agent": {"type": "string", "maxLength": 64}}}
REPLY_SCHEMA = {
    "type": "object", "required": ["output", "outcome", "thread_id", "tool_calls", "ai_generated"],
    "properties": {"output": {"type": "string", "maxLength": 20000}, "outcome": {"type": "string", "enum": OUTCOMES},
                   "thread_id": {"type": "string", "pattern": "^[0-9a-f]{32}$"}, "tool_calls": {"type": "array", "maxItems": 50, "items": CALL},
                   "ai_generated": {"type": "boolean"}, "ai_notice": {"type": "string"}, "awaiting_approval": {"type": "boolean"}},
}


class Limits:
    """Backpressure for the interface: runs at once, a short queue, and a token bucket for each person."""

    def __init__(self, runs: int, queue: int, wait_s: float, per_minute: int):
        self.slots, self.queue, self.wait_s, self.per_minute = threading.BoundedSemaphore(max(1, runs)), max(0, queue), wait_s, max(1, per_minute)
        self.lock, self.waiting, self.buckets = threading.Lock(), 0, {}

    def rate(self, who: str) -> int:
        """0 when this person may ask now, else the seconds until they may."""
        with self.lock:
            now = time.monotonic()
            tokens, at = self.buckets.get(who, (float(self.per_minute), now))
            tokens = min(float(self.per_minute), tokens + (now - at) * self.per_minute / 60.0)
            if tokens >= 1.0:
                self.buckets[who] = (tokens - 1.0, now)
                return 0
            self.buckets[who] = (tokens, now)
            return max(1, math.ceil((1.0 - tokens) * 60.0 / self.per_minute))

    def enter(self) -> int:
        """0 with a turn taken (leave() gives it back), else the seconds to wait before trying again."""
        if self.slots.acquire(blocking=False):
            return 0
        with self.lock:
            if self.waiting >= self.queue:
                return max(1, math.ceil(self.wait_s / 2))
            self.waiting += 1
        try:
            got = self.slots.acquire(timeout=self.wait_s)
        finally:
            with self.lock:
                self.waiting -= 1
        return 0 if got else max(1, math.ceil(self.wait_s / 2))

    def leave(self) -> None:
        self.slots.release()


def limits() -> Limits:
    return Limits(policy.MAX_RUNS_AT_ONCE, policy.QUEUE, policy.QUEUE_WAIT_S, policy.RATE_PER_MINUTE)


def conf() -> dict:
    return {"mode": os.environ.get("AGENT_IDENTITY", "demo"), "issuer": os.environ.get("AGENT_OIDC_ISSUER", ""),
            "audience": os.environ.get("AGENT_OIDC_AUDIENCE", ""), "jwks_url": os.environ.get("AGENT_OIDC_JWKS_URL", ""),
            "groups_claim": os.environ.get("AGENT_GROUPS_CLAIM", "groups"),
            "trusted_proxies": [x.strip() for x in os.environ.get("AGENT_TRUSTED_PROXIES", "127.0.0.1/32,::1/128").split(",") if x.strip()]}


def role_of(groups: list[str]) -> str | None:
    return next((r for g, r in policy.GROUP_ROLES.items() if g in groups), None)


def approver(groups: list[str]) -> bool:
    return any(g in groups for g in policy.APPROVER_GROUPS)


def cors_origins() -> set[str]:
    """Origins allowed to call this interface from a page hosted elsewhere: exact, https or a loopback http, never *."""
    return {o.strip().rstrip("/") for o in os.environ.get("AGENT_CORS_ORIGINS", "").split(",") if ORIGIN.match(o.strip().rstrip("/"))}


def public(r: dict) -> dict:
    """What a caller sees of a result: never the framework's saved state."""
    return {k: v for k, v in r.items() if k != "state"}


def make_handler(keys=None, lim: Limits | None = None):
    lim = lim or limits()

    class Handler(BaseHTTPRequestHandler):
        server_version = "agent"
        sys_version = ""
        timeout = TIMEOUT_S

        def log_message(self, fmt, *args):        # the audit log records each run; keep the console quiet
            return

        def _cors(self) -> None:
            """Cross-origin headers for an origin named in AGENT_CORS_ORIGINS; none for any other."""
            origin = (self.headers.get("Origin") or "").rstrip("/")
            if origin and origin in cors_origins():
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")

        def _json(self, status: int, data, retry_after: int = 0) -> None:
            body = json.dumps(data, default=str).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self._cors()
            if retry_after:
                self.send_header("Retry-After", str(retry_after))
            self.end_headers()
            self.wfile.write(body)

        def _static(self, name: str) -> None:
            """A file of the console (web/), by name only: no folders, no other file of the project."""
            f = WEB / name
            if not f.is_file():
                return self._json(404, {"error": "not found"})
            body = f.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", TYPES[name.rsplit(".", 1)[1]])
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):
            """The browser's check before a cross-origin call: answered only for an origin in AGENT_CORS_ORIGINS. A page
            on a public site calling this computer's loopback address also asks for private-network access."""
            origin = (self.headers.get("Origin") or "").rstrip("/")
            if not origin or origin not in cors_origins():
                self.send_response(403)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Demo-User")
            self.send_header("Access-Control-Max-Age", "600")
            if (self.headers.get("Access-Control-Request-Private-Network") or "").lower() == "true":
                self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _reply(self, status: int, r: dict, who: identity.Who) -> None:
            """A run's result, sent only when it fits REPLY_SCHEMA (OWASP LLM05: output checked before it goes on)."""
            out = public(r)
            bad = guardrails.validate(out, REPLY_SCHEMA, "reply")
            if bad:
                audit.append("schema", who.user, out.get("role") or "", run_id=str(out.get("thread_id") or ""), problems=bad[:5])
                return self._json(500, {"error": "the reply did not match its schema, so it was not sent"})
            return self._json(status, out)

        def _busy(self, who: identity.Who) -> int:
            """0 when this request may run now (a turn is held until _done()), else the Retry-After seconds."""
            wait = lim.rate(who.user)
            if wait:
                return wait
            return lim.enter()

        def _who(self) -> identity.Who:
            demo = self.headers.get("X-Demo-User") or ""
            if conf()["mode"] == "demo" and demo not in policy.DEMO_USERS:
                raise identity.Refused(401, f"name a demo user in X-Demo-User: {', '.join(policy.DEMO_USERS)}")
            return identity.who(conf(), self.headers, self.client_address[0], demo, policy.DEMO_USERS.get(demo, []), keys=keys)

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > MAX_BODY:
                raise ValueError("bad size")
            data = json.loads(self.rfile.read(n))
            if not isinstance(data, dict):
                raise ValueError("not an object")
            return data

        def do_GET(self):
            path = urlsplit(self.path).path
            if path in ("/", "/index.html"):
                return self._static("index.html")
            if m := STATIC.match(path):
                return self._static(m.group(1))
            if path == "/runs":
                try:
                    who = self._who()
                except identity.Refused as e:
                    return self._json(e.status, {"error": str(e)})
                if not approver(who.groups):
                    return self._json(403, {"error": "only an approver sees what waits"})
                return self._json(200, {"waiting": [{"thread": r["thread"], "asked_by": r.get("actor"), "role": r.get("role"),
                                                     "since": r.get("created"), "message": r.get("message"),
                                                     "waiting_for": [{"name": c["name"], "args": c.get("args")} for c in r["pending"]]}
                                                    for r in durable.waiting()]})
            if self.path == "/health":
                try:
                    return self._json(200, {"status": "ok", "waiting": len(durable.waiting())})
                except Exception as e:                    # the state database is not reachable: say so, never a trace
                    return self._json(503, {"status": "unavailable", "error": type(e).__name__})
            m = THREAD.match(self.path)
            if not m or m.group(2):
                return self._json(404, {"error": "not found"})
            try:
                who = self._who()
            except identity.Refused as e:
                return self._json(e.status, {"error": str(e)})
            saved = durable.load(m.group(1))
            if not saved or (saved.get("actor") != who.user and not approver(who.groups)):
                return self._json(404, {"error": "no such run"})
            return self._json(200, {"thread": saved["thread"], "status": saved["status"], "asked_by": saved.get("actor"),
                                    "role": saved.get("role"), "waiting_for": [{"name": c["name"], "args": c.get("args")} for c in saved["pending"]],
                                    "answered_by": saved.get("answered_by"), "result": json.loads(saved["answer"]) if saved.get("answer") else None})

        def do_POST(self):
            m = THREAD.match(self.path)
            if self.path == "/agui":
                return self._agui()
            if self.path != "/ask" and not (m and m.group(2)):
                return self._json(404, {"error": "not found"})
            try:
                who = self._who()
            except identity.Refused as e:
                return self._json(e.status, {"error": str(e)})
            if self.path == "/ask":
                role = role_of(who.groups)
                if role is None:
                    return self._json(403, {"error": "none of your groups may use this agent"})
                try:
                    msg = str(self._body().get("message", "")).strip()
                except ValueError:
                    return self._json(400, {"error": 'send JSON: {"message": "..."}'})
                if not msg or len(msg) > MAX_MESSAGE:
                    return self._json(400, {"error": f"the message must be 1 to {MAX_MESSAGE} characters"})
                wait = self._busy(who)
                if wait:
                    return self._json(429, {"error": "too many requests: try again shortly"}, retry_after=wait)
                try:
                    r = app.run(msg, role=role, actor=who.user)
                except Exception as e:
                    return self._json(500, {"error": f"the run failed ({type(e).__name__})"})
                finally:
                    lim.leave()
                return self._reply(202 if r.get("awaiting_approval") else 200, r, who)
            thread, verb = m.group(1), m.group(2)
            if not approver(who.groups):
                return self._json(403, {"error": "only an approver may answer a waiting action"})
            saved = durable.load(thread)
            if not saved:
                return self._json(404, {"error": "no such run"})
            if saved.get("actor") == who.user and not policy.SELF_APPROVAL:
                return self._json(403, {"error": "nobody approves a request they made: ask another approver"})
            if verb == "decided":
                return self._decided(thread, saved, who)
            if saved["status"] != "awaiting_approval":
                return self._json(409, {"error": f"the run is {saved['status']}, not waiting", "answered_by": saved.get("answered_by")})
            wait = self._busy(who)
            if wait:
                return self._json(429, {"error": "too many requests: try again shortly"}, retry_after=wait)
            try:
                r = app.answer(thread, verb == "approve", approver=who.user)
            except Exception as e:
                return self._json(500, {"error": f"the run failed ({type(e).__name__})"})
            finally:
                lim.leave()
            return self._reply(200, r, who)

        def _agui(self) -> None:
            """AG-UI over Server-Sent Events, for CopilotKit and any AG-UI client (agent/agui.py)."""
            from . import agui
            try:
                who = self._who()
            except identity.Refused as e:
                return self._json(e.status, {"error": str(e)})
            try:
                body = self._body()
            except ValueError:
                return self._json(400, {"error": "send an AG-UI RunAgentInput as JSON"})
            wait = self._busy(who)
            if wait:
                return self._json(429, {"error": "too many requests: try again shortly"}, retry_after=wait)
            role = role_of(who.groups)

            def checked(r: dict) -> dict:
                bad = guardrails.validate(public(r), REPLY_SCHEMA, "reply")
                if bad:
                    audit.append("schema", who.user, role or "", run_id=str(r.get("thread_id") or ""), problems=bad[:5])
                    raise ValueError("the reply did not match its schema")
                return r

            try:
                events = agui.run(body, who, ask=lambda text: checked(app.run(text[:MAX_MESSAGE], role=role, actor=who.user)),
                                  answer=lambda t, ok: checked(app.answer(t, ok, approver=who.user)), load=durable.load, waiting=durable.waiting,
                                  may_ask=role is not None, may_approve=approver(who.groups), self_approval=policy.SELF_APPROVAL)
            except Exception as e:
                events = [{"type": "RUN_ERROR", "message": f"the run failed ({type(e).__name__})"}]
            finally:
                lim.leave()
            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            for ev in events:
                self.wfile.write(agui.sse(ev))

        def _decided(self, thread: str, saved: dict, who: identity.Who) -> None:
            """Shadow mode: what a person did about the agent's proposal, kept as the agent's record. Nothing runs."""
            if saved["status"] != "proposed":
                return self._json(409, {"error": f"the run is {saved['status']}, not a proposal"})
            try:
                approve = self._body().get("approve")
            except ValueError:
                approve = None
            if not isinstance(approve, bool):
                return self._json(400, {"error": 'send JSON: {"approve": true} when you did what the agent proposed, false when not'})
            if not rollout.decide(thread, approve, who.user, "shadow"):
                return self._json(409, {"error": "what was done about this proposal is already recorded"})
            audit.append("decided", who.user, saved.get("role") or "", run_id=thread, approve=approve, mode="shadow")
            return self._json(200, {"thread": thread, "recorded": "approve" if approve else "decline", "by": who.user})

    return Handler


def serve(host: str = "127.0.0.1", port: int = 8080) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), make_handler())


def health(port: int) -> int:
    import urllib.error
    import urllib.request
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/health", timeout=5) as r:
            return 0 if r.status == 200 else 1
    except urllib.error.HTTPError:
        return 1
    except OSError:                                  # nothing listening: the image is running its gold set, not serving
        return 0 if __import__("agent.app") else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m agent.server", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default=os.environ.get("AGENT_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("AGENT_PORT", "8080")))
    ap.add_argument("--health", action="store_true", help="the image's health check: a server here must answer /health; "
                    "with none running (the image runs its gold set), the agent must import")
    a = ap.parse_args(argv)
    if a.health:
        return health(a.port)
    httpd = serve(a.host, a.port)
    print(f"Serving on http://{a.host}:{a.port} (identity: {conf()['mode']}); Ctrl+C stops it.", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
