"""Ranking the night's ideas: what came up often, recently and in more than one place comes first.

Snippets that say the same thing are merged into one candidate (their words overlap by half, or one says all the
other says). A candidate's score adds up its snippets, each weighted by where it came from and halved for every week
of age: something the person pinned or left on the board outranks a stray TODO comment, and an idea that shows up in
the roadmap, a ticket and last week's chats outranks one that came up once a month ago. No model is involved."""
from __future__ import annotations

import re

WEIGHT = {"pin": 6.0, "board": 4.0, "issue": 3.5, "jira": 3.0, "ideas": 2.0, "session": 1.5, "note": 1.5, "todo": 1.0}
HALF_LIFE_DAYS = 7.0
STOP = set("""a an and are as at be but by can do does for from get got has have how i if in into is it its just let
like make me my need needs not of on or our out should so some that the their them then there these this to up use
using want was we what when which will with would you your yes no add also more new one now only see should try""".split())


def tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) > 2 and w not in STOP}


def similar(a: set[str], b: set[str]) -> bool:
    if not a or not b:
        return False
    inter = len(a & b)
    return inter / len(a | b) >= 0.5 or (min(len(a), len(b)) >= 3 and inter == min(len(a), len(b)))


def rank(snippets: list, now: float, limit: int = 40) -> list[dict]:
    groups: list[dict] = []
    for s in sorted(snippets, key=lambda s: -s.when):
        tk = tokens(s.text)
        g = next((g for g in groups if similar(tk, g["tok"])), None)
        if g:
            g["items"].append(s)
        else:
            groups.append({"tok": tk, "items": [s]})
    out = []
    for g in groups:
        items = g["items"]
        score = sum(WEIGHT.get(s.source, 1.0) * 0.5 ** (max(0.0, now - s.when) / 86400 / HALF_LIFE_DAYS) for s in items)
        srcs = sorted({s.source for s in items})
        score += 0.5 * (len(srcs) - 1)
        head = max(items, key=lambda s: (WEIGHT.get(s.source, 1.0), s.when))
        out.append({"text": head.text, "score": round(score, 2), "seen": len(items), "sources": srcs,
                    "refs": [s.ref for s in items][:6], "last": max(s.when for s in items),
                    "repo": next((s.repo for s in items if s.repo), None),
                    "ended_with": next((s.ended_with for s in items if s.ended_with), None),
                    "origin": "personal" if all(s.origin == "personal" for s in items) else "project",
                    "pins": sorted({s.ref[4:] for s in items if s.source == "pin" and re.match(r"^pin p\d+$", s.ref)})})
    out.sort(key=lambda c: (-c["score"], -c["last"]))
    out = out[:limit]
    for i, c in enumerate(out, 1):
        c["id"] = f"c{i}"
    return out
