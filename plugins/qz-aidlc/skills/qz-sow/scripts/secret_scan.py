"""The Studio guard's secret scan, for the voice check when the qz-sow skill runs on its own (the Claude app's
chat, or a folder holding only this skill). The patterns are the Studio policy's, in secret-patterns.json."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def _patterns():
    w = json.loads((Path(__file__).with_name("secret-patterns.json")).read_text(encoding="utf-8"))
    return [(s["id"], re.compile(s["match"])) for s in w["secretPatterns"]], re.compile(w["placeholder"], re.I)


def scan_secrets(text: str, p: dict | None = None) -> list[str]:
    """The ids of the secret patterns found in `text`, skipping obvious placeholders."""
    pats, placeholder = _patterns()
    out = []
    for sid, rx in pats:
        for m in rx.finditer(text or ""):
            if placeholder.search(m.group(0)):
                continue
            out.append(sid)
            break
    return out
