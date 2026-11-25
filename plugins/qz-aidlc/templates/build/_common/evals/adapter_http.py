"""Evaluation adapter over HTTP: one case in on stdin, the agent's reply out on stdout, sent the way a workflow builder
or any other system sends it (n8n, Dify, a script), not through the agent's own function. So the gold set checks what
a caller from outside gets, guards and all, and that whatever sits in between passes on who is asking.

  EVAL_HTTP_URL      where a question goes (default http://127.0.0.1:8080/ask, the agent's own interface)
  EVAL_HTTP_ANSWER   where a person's answer to a waiting run goes, as {"thread", "approve"} (default: the agent's
                     /runs/<thread>/approve or /decline)
  EVAL_HTTP_USERS    the demo user for each role, as JSON (default {"support": "sam", "viewer": "vic", "approver": "ana"})

A case's "role" picks the demo user; "approve" answers the waiting run as the approver, never as the asker. A case this
interface cannot express (a rollout mode, a restart, a crash) is left out by the config's "select"
(evals/eval.workflow.json). Standard library only; it never goes through a proxy, since it calls a local service."""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

TIMEOUT_S = float(os.environ.get("EVAL_HTTP_TIMEOUT_S", "120"))
USERS = {"support": "sam", "viewer": "vic", "approver": "ana", **json.loads(os.environ.get("EVAL_HTTP_USERS") or "{}")}
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def post(url: str, body: dict, user: str) -> tuple[int, dict]:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-Demo-User": user})
    try:
        with OPENER.open(req, timeout=TIMEOUT_S) as r:
            raw = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read(), e.code
    try:
        data = json.loads(raw or b"{}")
    except ValueError:
        data = {"error": raw[:300].decode("utf-8", "replace")}
    return status, data if isinstance(data, dict) else {"error": f"not an object: {str(data)[:200]}"}


def answer_url(ask: str, thread: str, approve: bool) -> tuple[str, dict]:
    target = os.environ.get("EVAL_HTTP_ANSWER", "")
    if target:
        return target, {"thread": thread, "approve": approve}
    p = urllib.parse.urlsplit(ask)
    return urllib.parse.urlunsplit((p.scheme, p.netloc, f"/runs/{thread}/{'approve' if approve else 'decline'}", "", "")), {}


def main() -> None:
    case = json.load(sys.stdin)
    inp = case["input"] if isinstance(case["input"], dict) else {"message": case["input"]}
    ask = os.environ.get("EVAL_HTTP_URL", "http://127.0.0.1:8080/ask")
    status, res = post(ask, {"message": inp.get("message", "")}, USERS.get(inp.get("role") or "support", USERS["support"]))
    if status >= 500 or "outcome" not in res:
        print(json.dumps({"error": f"HTTP {status} from {urllib.parse.urlsplit(ask).path}: {json.dumps(res)[:300]}"}))
        return
    if inp.get("approve") is not None and res.get("awaiting_approval") and res.get("thread_id"):
        url, body = answer_url(ask, res["thread_id"], bool(inp["approve"]))
        status, res = post(url, body, USERS["approver"])
        if status >= 400 or "outcome" not in res:
            print(json.dumps({"error": f"HTTP {status} answering the waiting run: {json.dumps(res)[:300]}"}))
            return
    res["http_status"] = status
    print(json.dumps(res))


if __name__ == "__main__":
    main()
