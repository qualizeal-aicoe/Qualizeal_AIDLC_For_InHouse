"""The context window, a cost lever that needs no GPU: what each model call is sent.

- The stable part first. The instructions and the tool list are the same on every call for a role, and they go first,
  so a provider's prompt cache (and the gateway's cache marker, gateway/litellm.yaml) can reuse them; what changes (the
  person's message, tool results) comes after. Each result's usage reports the cache hits (`cache_read_tokens`).
- A limit. Past policy.CONTEXT_BUDGET tokens (estimated at four characters a token, no tokenizer download), the
  middle of the conversation is dropped. What stays: the instructions, the person's first message (it says what the
  run is for) and the latest turns, whole: a tool call is never kept without its result, nor a result without its
  call. Where the framework owns the conversation (Claude Code under the Claude Agent SDK), it compacts on its own."""
from __future__ import annotations

import json
from typing import Callable


def estimate(x) -> int:
    """Tokens, roughly: four characters each."""
    text = x if isinstance(x, str) else json.dumps(x, default=str, ensure_ascii=False)
    return (len(text) + 3) // 4


def trim(items: list, budget: int, *, size: Callable, is_person: Callable, call_ids: Callable, result_id: Callable) -> list:
    """items without their middle when they are over budget: everything up to the person's first message, then the
    latest whole turns that fit. A turn is a run of messages that call tools together with the results that answer
    them. At least the last turn is kept, even when it alone is over budget."""
    items = list(items)
    if sum(size(m) for m in items) <= budget or len(items) < 3:
        return items
    first = next((i for i, m in enumerate(items) if is_person(m)), 0)
    head, rest = items[: first + 1], items[first + 1:]
    groups, i = [], 0
    while i < len(rest):
        g, ids = [], set()
        while i < len(rest) and call_ids(rest[i]):
            g.append(rest[i])
            ids |= set(call_ids(rest[i]))
            i += 1
        if not g:
            g = [rest[i]]
            i += 1
        while ids and i < len(rest) and result_id(rest[i]) in ids:
            g.append(rest[i])
            i += 1
        groups.append(g)
    used, kept = sum(size(m) for m in head), []
    for g in reversed(groups):
        s = sum(size(m) for m in g)
        if kept and used + s > budget:
            break
        kept.insert(0, g)
        used += s
    while len(kept) > 1 and result_id(kept[0][0]) is not None:      # a result whose call was dropped goes too
        kept.pop(0)
    return head + [m for g in kept for m in g]
