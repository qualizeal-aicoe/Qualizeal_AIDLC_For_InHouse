"""A stand-in for `claude -p` in the night lane's tests: it answers the picker, writes the grill and build files, and
can hit a usage limit, fail or hang on request. It never calls a model.

FAKE_LOG: a file to append each call's arguments and whether an API key reached it.
FAKE_LIMIT_ONCE: the first build run in a folder stops at the usage limit (an epoch reset in the message).
FAKE_MODE: "error" fails every call; "auth" is signed out; "sleep" hangs for 20 seconds; "nospec" grills without writing SPEC.md.
FAKE_PREFER: the picker takes candidates with this text first (default "flaky retry", which it picks as a fix)."""
import json
import os
import re
import sys
import time
from pathlib import Path

args = sys.argv[1:]
if "--version" in args:
    print("9.9.9 (Claude Code)")
    sys.exit(0)
if "--help" in args:
    print("--permission-prompts <target> --no-session-persistence --plugin-dir <path> --tools <tools...>")
    sys.exit(0)

prompt = sys.stdin.read()
cwd = Path.cwd()
mode = os.environ.get("FAKE_MODE", "")
if os.environ.get("FAKE_LOG"):
    with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as f:
        f.write(json.dumps({"args": args, "api_key": bool(os.environ.get("ANTHROPIC_API_KEY")), "night": os.environ.get("QZ_NIGHT"),
                            "cwd": str(cwd), "kind": "pick" if "choosing tonight's work" in prompt else "grill" if "Grill the idea" in prompt else "build"}) + "\n")


def done(text, error=False, code=0):
    print(json.dumps({"type": "result", "subtype": "error_during_execution" if error else "success", "is_error": error,
                      "result": text, "num_turns": 3, "total_cost_usd": 0.12}))
    sys.exit(code)


if mode == "sleep":
    for _ in range(200):
        time.sleep(0.1)
    done("slept")
if mode == "error":
    done("Something broke in the stand-in.", error=True, code=1)
if mode == "auth":
    done("Authentication error · Claude Code isn't signed in", error=True, code=1)

if "choosing tonight's work" in prompt:
    m = re.search(r"<candidates>\s*(\[.*\])\s*</candidates>", prompt, re.S)
    cands = json.loads(m.group(1)) if m else []
    count = int(re.search(r"Pick up to (\d+)", prompt).group(1))
    picks = []
    prefer = os.environ.get("FAKE_PREFER", "flaky retry")
    cands = [c for c in cands if prefer in c["text"]] + [c for c in cands if prefer not in c["text"]]
    for c in cands[:count]:
        fix = "flaky retry" in c["text"]
        picks.append({"title": c["text"][:40], "kind": "fix" if fix else "build", "why": f"came up {c['seen']} times",
                      "brief": "Make a small thing that works.", "candidates": [c["id"]]})
    done(json.dumps(picks))

if "Grill the idea" in prompt:
    (cwd / "GRILL.md").write_text("1. Which language? Python, from TASK.md.\n2. Where does data live? A JSON file.\n", encoding="utf-8")
    if mode != "nospec":
        (cwd / "SPEC.md").write_text("# Spec\n\n## Decisions\n- Python, as the notes say.\n- Store data in a JSON file (ASSUMED: nothing says where).\n",
                                     encoding="utf-8")
    done("Grilled.")

runs = cwd / ".fake-runs"
n = int(runs.read_text()) if runs.exists() else 0
runs.write_text(str(n + 1))
(cwd / "app.py").write_text(f"print('run {n + 1}')\n", encoding="utf-8")
if os.environ.get("FAKE_LIMIT_ONCE") and n == 0:
    (cwd / "NOTES.md").write_text("# Notes\n\nHalf done: app.py prints; the JSON store is next.\n", encoding="utf-8")
    done(f"Claude AI usage limit reached|{int(time.time()) + 3600}", error=True, code=1)
(cwd / "DONE.md").write_text("# Done\n\nRun `python app.py`. Checked by running it.\n", encoding="utf-8")
done("Built.")
