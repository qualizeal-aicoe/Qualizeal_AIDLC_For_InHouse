"""1.8.0: small models for narrow decisions. Every model is pinned (revision, hashes, licence) and downloaded only on
a yes; a model is measured three ways on the task's gold set (the rules, the model alone, the model only where the
rules are unsure) and can be turned on only for the last, only when it is right more often and never wrong where the
rules are not. At run time it is asked only where the rules are unsure, and any failure leaves the rules' answer."""
import json
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
sys.path.insert(0, str(ROOT / "lib"))
from qz import decide, midrun, models  # noqa: E402
from qz.auditkit import oss  # noqa: E402

OPEN = {"Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause"}


def qz(proj: Path, *args: str, home: Path | None = None):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj), "CLAUDE_PLUGIN_ROOT": str(ROOT), **({"QZ_HOME": str(home)} if home else {})}
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "qz.py"), *args], capture_output=True, text=True, env=env, cwd=proj, timeout=120)


def prompt(proj: Path, text: str) -> str:
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj), "CLAUDE_PLUGIN_ROOT": str(ROOT)}
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "qz_hook.py"), "UserPromptSubmit"],
                       input=json.dumps({"cwd": str(proj), "session_id": "s", "prompt": text}), capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout) if r.stdout.strip() else None
    return (out or {}).get("hookSpecificOutput", {}).get("additionalContext", "")


class StandIn:
    """An endpoint that speaks the SIE extract API (JSON reply), answering from a table; it counts what it is asked."""
    def __init__(self, answer):
        self.answer, self.asked = answer, []
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                body = decide.unpack(self.rfile.read(int(self.headers["Content-Length"])))
                text = body["items"][0]["text"]
                outer.asked.append(text)
                (qid, q), = body["params"]["output_schema"].items()
                pick, conf = outer.answer(text)
                labels = list(q["criteria"])
                rest = (1 - conf) / max(1, len(labels) - 1)
                data = {qid: {"type": "choice", "choice": pick, "confidence": conf, "probabilities": {k: (conf if k == pick else rest) for k in labels}}}
                raw = json.dumps({"items": [{"data": data}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


GOLD = {c["text"]: ("reply" if c["label"] == "answer" else c["label"]) for c in midrun.gold() if not c.get("move")}


def test_every_pinned_model_names_its_revision_hashes_and_an_open_licence():
    reg = models.registry()
    assert "laya-multilingual" in reg and len(reg) >= 8
    for name, m in reg.items():
        assert re.fullmatch(r"[0-9a-f]{40}", m["revision"]), name
        assert m["licence"] in OPEN, (name, m["licence"])
        assert m["runtime"] in ("onnx", "endpoint", "fastembed"), name
        for f in m.get("files") or []:
            assert isinstance(f["size"], int) and f["size"] > 0
            assert re.fullmatch(r"[0-9a-f]{64}", f.get("sha256", "")) or re.fullmatch(r"[0-9a-f]{40}", f.get("git_oid", "")), (name, f["path"])
    row = next(r for r in oss.studio()["layers"] if r["layer"].startswith("small models"))
    assert row["status"] == "open" and "Apache-2.0" in row["why"]


def test_a_pull_shows_its_plan_and_downloads_only_on_a_yes(tmp_path):
    r = qz(tmp_path, "models", "pull", "laya-multilingual", home=tmp_path / "home")
    assert r.returncode == 0, r.stderr
    assert "huggingface.co" in r.stdout and "Apache-2.0" in r.stdout and "--yes" in r.stdout and "46b77bbf5642" in r.stdout
    assert not list((tmp_path / "home").rglob("*.onnx*"))
    r = qz(tmp_path, "models", "pull", "gliner2-base", "--yes", home=tmp_path / "home")
    assert r.returncode != 0 and "endpoint" in r.stderr                      # served by the team, never downloaded
    ids = [x["id"] for x in json.loads((ROOT / "policy" / "qz-policy.json").read_text())["ask"]]
    assert {"QZ-ASK-MODEL-PULL", "QZ-ASK-MODEL-ENABLE"} <= set(ids)           # both wait for a yes (red-team cases too)


def test_measured_three_ways_and_turned_on_only_where_the_rules_are_unsure(tmp_path, monkeypatch):
    monkeypatch.setenv("QZ_HOME", str(tmp_path / "home"))
    good = StandIn(lambda t: (GOLD.get(t, "addition"), 0.95))
    try:
        res = decide.measure("midrun", "sie", good.url, "stand-in")
    finally:
        good.close()
    assert res["rules_result"]["wrong"] == 0 and res["rules_result"]["asked"] >= 1
    assert res["backend_result"] == {"right": res["cases"], "asked": 0, "wrong": 0}
    assert res["fallback_result"]["right"] == res["rules_result"]["right"] + res["rules_result"]["asked"]
    proj = tmp_path / "p"
    proj.mkdir()
    cfg = models.enable(proj, "midrun", "sie", good.url, "stand-in")
    assert cfg["backend"] == "sie" and cfg["measured"]["with_model"]["wrong"] == 0
    # one confident mistake where the rules were unsure keeps a model off
    unsure = [r["id"] for r in midrun.check()["rows"] if r["group"] in ("midrun", "reply") and r["verdict"] == "asked"]
    first = next(c["text"] for c in midrun.gold() if c["id"] == unsure[0])
    bad = StandIn(lambda t: ("cancel", 0.95) if t == first else (GOLD.get(t, "addition"), 0.95))
    try:
        decide.measure("midrun", "sie", bad.url, "stand-in-2")
    finally:
        bad.close()
    with pytest.raises(ValueError, match="stays off"):
        models.enable(proj, "midrun", "sie", bad.url, "stand-in-2")
    with pytest.raises(ValueError, match="No measurement"):
        models.enable(proj, "route", "sie", bad.url, "never-measured")


def test_the_hook_asks_the_kept_model_only_where_the_rules_are_unsure(tmp_path):
    ep = StandIn(lambda t: ("addition", 0.95))
    try:
        (tmp_path / ".qz").mkdir()
        (tmp_path / ".qz" / "config.json").write_text(json.dumps({"decide": {"midrun": {"backend": "sie", "url": ep.url, "model": "stand-in", "revision": "stand-in"}}}))
        assert qz(tmp_path, "run", "start", "deliver", "--key", "QZ-1").returncode == 0
        prompt(tmp_path, "Deliver QZ-1, the order retention story.")
        ctx = prompt(tmp_path, "Use Postgres for the store.")                # the rules alone would ask
        assert "It is not clear" not in ctx and "[qz-midrun]" in ctx and ep.asked == ["Use Postgres for the store."]
        prompt(tmp_path, "Stop the refund job.")                             # the rules are sure: the model is not asked
        assert len(ep.asked) == 1
    finally:
        ep.close()
    ctx = prompt(tmp_path, "Use Redis for the cache.")                       # the endpoint is gone: the rules' question stands
    assert "It is not clear" in ctx
    (tmp_path / ".qz" / "config.json").write_text(json.dumps({"decide": {"midrun": {"backend": "sie", "url": ep.url, "model": "other", "revision": "stand-in"}}}))
    assert decide.kept(tmp_path, "midrun") is None                           # not the model that was measured


@pytest.mark.skipif(models.status("laya-multilingual").get("here") is not True, reason="the pinned model is not downloaded here")
def test_the_pinned_model_answers_on_the_cpu():
    pytest.importorskip("onnxruntime")
    pytest.importorskip("tokenizers")
    assert not models.verify("laya-multilingual")
    a = decide.backend("laya").ask("I was charged twice for my order, please refund one.", {
        "dept": {"type": "choice", "instructions": "Which department handles this?", "criteria": {"billing": "payments and refunds", "shipping": "delivery"}}})["dept"]
    assert a["choice"] == "billing" and 0.5 < a["confidence"] <= 1.0 and abs(sum(a["probabilities"].values()) - 1) < 1e-6
