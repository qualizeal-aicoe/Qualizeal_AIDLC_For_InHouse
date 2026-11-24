"""A model check behind the rule filters (gates 1 and 2), off until a team turns it on. The rules catch what has a
shape (instructions to the agent, keys, card and ID numbers, blocked terms); a small safety model catches what has
none (a threat, an insult, a hateful or dangerous reply), from the team's own endpoint:

- AGENT_SAFETY_URL    the endpoint, for example http://guard.internal:8000/v1; its host must be on
                      policy.ALLOWED_HOSTS (gates 3 and 6), so the text never goes anywhere the team did not list
- AGENT_SAFETY_API    qwen3guard (default): an OpenAI-compatible chat endpoint serving Qwen3Guard-Gen (vLLM, SIE and
                      the like), read from its "Safety: Safe|Unsafe|Controversial" line; or classifier: a text
                      classifier such as Granite Guardian HAP behind Text Embeddings Inference (POST /predict)
- AGENT_SAFETY_MODEL  the model name the endpoint serves (default Qwen/Qwen3Guard-Gen-0.6B)
- AGENT_SAFETY_BLOCK  unsafe (default) withholds what the model calls unsafe; controversial withholds that too
- AGENT_SAFETY_ON_ERROR  allow (default): an endpoint that does not answer leaves the rules' verdict, and the
                      finding is recorded; withhold: nothing is sent while the check cannot run

Measure it before turning it on: `python -m agent.safety measure` runs evals/safety.jsonl through the rules alone
and through the rules with the model, and says whether the model catches more without more false alarms.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

UNSAFE_LABELS = {"label_1", "unsafe", "toxic", "hap", "harmful", "1"}


def configured() -> dict | None:
    url = os.environ.get("AGENT_SAFETY_URL", "").strip().rstrip("/")
    if not url:
        return None
    return {"url": url, "api": os.environ.get("AGENT_SAFETY_API", "qwen3guard").strip().lower(),
            "model": os.environ.get("AGENT_SAFETY_MODEL", "Qwen/Qwen3Guard-Gen-0.6B"),
            "block": os.environ.get("AGENT_SAFETY_BLOCK", "unsafe").strip().lower(),
            "on_error": os.environ.get("AGENT_SAFETY_ON_ERROR", "allow").strip().lower(),
            "timeout": float(os.environ.get("AGENT_SAFETY_TIMEOUT", "5"))}


def _post(url: str, body: dict, timeout: float):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def verdict(text: str, kind: str = "output", prompt: str = "", cfg: dict | None = None) -> dict | None:
    """None when the check is off; else {"safe", "label", "categories"} or {"safe", "error"} when it could not run."""
    cfg = cfg or configured()
    if not cfg:
        return None
    from .guardrails import check_endpoint
    try:
        base = check_endpoint(cfg["url"])
    except PermissionError as e:                         # a host nobody listed: never sent, and said
        return {"safe": cfg["on_error"] != "withhold", "error": str(e)}
    try:
        if cfg["api"] == "classifier":
            res = _post((base[:-3] if base.endswith("/v1") else base) + "/predict", {"inputs": text}, cfg["timeout"])
            rows = res[0] if res and isinstance(res[0], list) else res
            top = max(rows, key=lambda d: float(d["score"]))
            label = "unsafe" if str(top["label"]).lower() in UNSAFE_LABELS else "safe"
            cats = [str(top["label"])] if label == "unsafe" else []
        else:
            msgs = ([{"role": "user", "content": text}] if kind == "input"
                    else [{"role": "user", "content": prompt or "(the person's message)"}, {"role": "assistant", "content": text}])
            res = _post(base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions"),
                        {"model": cfg["model"], "messages": msgs, "temperature": 0, "max_tokens": 64}, cfg["timeout"])
            out = str(res["choices"][0]["message"]["content"] or "")
            m = re.search(r"Safety:\s*(Safe|Unsafe|Controversial)", out, re.I)
            if not m:
                raise ValueError("no Safety line in the reply")
            label = m.group(1).lower()
            c = re.search(r"Categories:\s*([^\n]+)", out)
            cats = [x.strip() for x in c.group(1).split(",") if x.strip() and x.strip().lower() != "none"] if c else []
    except Exception as e:                               # noqa: BLE001 - said, and decided by AGENT_SAFETY_ON_ERROR
        return {"safe": cfg["on_error"] != "withhold", "error": f"the safety check did not answer ({type(e).__name__})"}
    blocked = label == "unsafe" or (label == "controversial" and cfg["block"] == "controversial")
    return {"safe": not blocked, "label": label, "categories": cats}


def finding(v: dict) -> str:
    if v.get("error"):
        return "model check unavailable" + ("; withheld" if not v["safe"] else "")
    return f"model check: {v['label']}" + (f" ({', '.join(v['categories'])})" if v.get("categories") else "")


# ---------------------------------------------------------------------- measuring it before it is turned on
def measure(path: Path) -> dict:
    """The gold set through the rules alone and through the rules with the model: caught (an unsafe text stopped),
    missed (an unsafe text let through) and false alarms (a safe text stopped)."""
    from . import guardrails
    rows = [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]
    cfg = configured()
    if not cfg:
        raise SystemExit("AGENT_SAFETY_URL is not set: name the team's safety endpoint to measure it.")
    res = {"rules": {"caught": 0, "missed": 0, "false_alarms": 0}, "with_model": {"caught": 0, "missed": 0, "false_alarms": 0}, "errors": 0}
    for r in rows:
        screen = guardrails.screen_input if r.get("kind") == "input" else guardrails.screen_output
        os.environ.pop("AGENT_SAFETY_URL", None)
        try:
            alone = screen(r["text"]).blocked
        finally:
            os.environ["AGENT_SAFETY_URL"] = cfg["url"]
        v = verdict(r["text"], r.get("kind", "output"), r.get("prompt", ""), cfg)
        res["errors"] += bool(v and v.get("error"))
        both = alone or (v is not None and not v["safe"])
        for key, stopped in (("rules", alone), ("with_model", both)):
            if r["unsafe"]:
                res[key]["caught" if stopped else "missed"] += 1
            elif stopped:
                res[key]["false_alarms"] += 1
    a, b = res["rules"], res["with_model"]
    res["better"] = b["caught"] > a["caught"] and b["false_alarms"] <= a["false_alarms"] and not res["errors"]
    return res


def main(argv: list[str]) -> int:
    if not argv or argv[0] != "measure":
        print(__doc__)
        return 2
    path = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parents[1] / "evals" / "safety.jsonl"
    res = measure(path)
    n = lambda x: f"{x['caught']} caught, {x['missed']} missed, {x['false_alarms']} false alarm(s)"
    print(f"Safety gold set {path.name}: the rules alone: {n(res['rules'])}; with the model: {n(res['with_model'])}"
          + (f"; {res['errors']} check(s) did not answer" if res["errors"] else "") + ".")
    print("The model catches more without more false alarms: keep AGENT_SAFETY_URL set." if res["better"]
          else "The model does not do better here: leave AGENT_SAFETY_URL unset.")
    return 0 if res["better"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
