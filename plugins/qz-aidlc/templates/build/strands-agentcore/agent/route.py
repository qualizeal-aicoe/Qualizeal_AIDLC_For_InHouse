"""Model routing, a cost lever chosen by evidence. A request goes to the small model only for a kind of request that
`qz eval route` showed the small model passes on the gold set (evals/route.json, "small_for"), and only when a small
model is set. A request that could move money (policy.HARD) always goes to the main model. With no route file, every
request does, so nothing moves to a cheaper model on a guess.

The kind of a request is a rule, not a model call: money, knowledge (how things are done here), lookup (an order
number) or other. AGENT_ROUTE_FORCE=small or main sends every request to one model: that is how `qz eval route` runs
the gold set on each."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from . import policy

KINDS = ("money", "knowledge", "lookup", "other")
ORDER = re.compile(r"\bORD-\d+\b", re.I)
KNOWLEDGE = re.compile(r"\b(polic(?:y|ies)|handbook|procedures?|warranty|return window|refund window|limits?|how long|how many days|eligible|allowed to)\b", re.I)
_CACHE: dict = {}


def kind(message: str) -> str:
    text = message or ""
    if policy.HARD.search(text):
        return "money"
    if KNOWLEDGE.search(text) and not ORDER.search(text):
        return "knowledge"
    return "lookup" if ORDER.search(text) else "other"


def route_file() -> dict:
    """evals/route.json (AGENT_ROUTE_FILE), read again only when it changes; {} when there is none."""
    p = Path(os.environ.get("AGENT_ROUTE_FILE") or "evals/route.json")
    try:
        stamp = p.stat().st_mtime_ns
    except OSError:
        return {}
    if _CACHE.get("stamp") != (str(p), stamp):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        _CACHE.update(stamp=(str(p), stamp), data=data if isinstance(data, dict) else {})
    return _CACHE["data"]


def small_ok(k: str) -> bool:
    forced = os.environ.get("AGENT_ROUTE_FORCE", "").strip().lower()
    if forced in ("small", "main"):
        return forced == "small"
    return k != "money" and k in (route_file().get("small_for") or [])


def choose(message: str, main: str, small: str) -> str:
    return small if small and small != main and small_ok(kind(message)) else main


def info(message: str) -> dict:
    k = kind(message)
    return {"kind": k, "model": "small" if small_ok(k) else "main"}
