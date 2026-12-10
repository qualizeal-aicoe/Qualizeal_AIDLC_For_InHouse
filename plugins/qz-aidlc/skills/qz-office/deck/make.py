"""QualiZeal decks on the company template, for the Claude app's chat, where the Studio's `office` tool does not run.

Run with Python 3.10 or later and python-pptx and Pillow (both are in Claude's code execution). Files next to this
one: outlines.py and qz_deck.py are the Studio's own deck code (tests keep them identical to lib/qz), template.pptx
is the AI CoE master, icons/ the Lucide icon sheets, slide-kinds.md the slide kinds and their keys.

    python make.py new pitch|status|arch-tech|arch-estimate|demo [--client NAME] [--project NAME] [--presenter "Name, role"] > deck.spec.json
    python make.py check deck.spec.json [--internal]
    python make.py build deck.spec.json --out deck.pptx [--internal]

`new` writes the deck type's story with every gap marked <fill: ...>. `build` refuses a spec with a gap left, and a
client deck (every type unless --internal) with a rate, a cost, a margin or pay anywhere in it. Effort is in
person-days only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import outlines  # noqa: E402


def problems(spec: dict, internal: bool) -> list[str]:
    out = [f"gap: {g}" for g in outlines.gaps(spec)]
    if not internal:
        out += [f"not for a client: {h}" for h in outlines.client_safe(spec)]
    if not spec.get("cover", {}).get("title") or not spec.get("slides"):
        out.append("a deck needs cover.title and at least one slide")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="make.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new")
    n.add_argument("kind", choices=sorted(outlines.KINDS))
    n.add_argument("--client")
    n.add_argument("--project")
    n.add_argument("--presenter")
    for name in ("check", "build"):
        c = sub.add_parser(name)
        c.add_argument("spec")
        c.add_argument("--internal", action="store_true", help="a deck for QualiZeal only: the client-safe check is skipped")
        if name == "build":
            c.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "new":
        facts = {k: v for k, v in (("client", a.client), ("project", a.project), ("presenter", a.presenter)) if v}
        print(json.dumps(outlines.outline(a.kind, facts), indent=2, ensure_ascii=False))
        return 0
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    probs = problems(spec, a.internal)
    if a.cmd == "check" or probs:
        print("Ready to build." if not probs else f"{len(probs)} to fix before it builds:\n" + "\n".join(f"- {p}" for p in probs[:40]))
        return 0 if not probs else 1
    import qz_deck
    deck, notes = qz_deck.build(spec, HERE / "template.pptx", a.out)
    print(f"Built {deck} ({len(spec['slides']) + 1} slides) and its narration {notes.name}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
