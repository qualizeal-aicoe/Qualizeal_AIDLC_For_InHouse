"""The guide's pages cut into the pieces the assistant answers from. No model is involved, here or in the browser.

A piece is something a person could ask about and get whole: a section under a heading, a glossary term, a row of a
table (a command, a lane, a symptom and its fix), a question from the questions page. Each keeps the words to search
and a few blocks to show: paragraphs, list items and the commands to type, in the page's order.

site/assistant.json adds what the pages cannot: other ways people ask for a piece ("ask"), words that mean the same
("same"), words that mark a question as ours ("ours"), and the replies to a greeting, to thanks and to a question
about anything else.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
TAG = re.compile(r"<[^>]+>")
BLOCK = re.compile(r'<div class="tabbed-labels">(?P<labels>.*?)</div>|(?P<tab><div class="tabbed-block">)'
                   r"|<pre[^>]*>(?P<pre>.*?)</pre>|<li[^>]*>(?P<li>.*?)</li>|<p[^>]*>(?P<p>.*?)</p>", re.S)


INLINE = re.compile(r"</?(?:abbr|code|strong|em|b|i|a|span|kbd|sup|sub)\b[^>]*>")


def plain(fragment: str) -> str:
    """The words of a piece of HTML. A tag inside a sentence leaves no gap; one between blocks leaves a space."""
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", INLINE.sub("", fragment)))).strip()


def code(fragment: str) -> str:
    lines = html.unescape(TAG.sub("", fragment)).strip("\n").split("\n")
    return "\n".join(lines[:10]) + ("\n…" if len(lines) > 10 else "")


def blocks(part: str) -> list[list[str]]:
    """The part's paragraphs, list items and commands, in order, as [kind, text]; a tab's name comes before its content."""
    out, labels, tab = [], [], 0
    for m in BLOCK.finditer(part):
        if m.group("labels") is not None:
            labels, tab = [plain(x) for x in re.findall(r"<label[^>]*>(.*?)</label>", m.group("labels"), re.S)], 0
        elif m.group("tab"):
            if tab < len(labels):
                out.append(["tab", labels[tab]])
            tab += 1
        elif m.group("pre") is not None:
            out.append(["code", code(m.group("pre"))])
        else:
            kind = "li" if m.group("li") is not None else "p"
            text = plain(m.group("li") if kind == "li" else m.group("p"))
            if text:
                out.append([kind, text])
    return out


LINKS_ONLY = {"where next", "pick your path", "on this page"}


def pieces(url: str, title: str, section: str, body: str) -> list[dict]:
    """One rendered page as pieces: {u, p, s, h, x, b} = link, page, part of the guide, heading, words, blocks."""
    body = re.sub(r'<a class="headerlink"[^>]*>.*?</a>', "", body, flags=re.S)
    # a picture's caption is kept as a line of its own; drawings, videos and the page's title are not words to search
    body = re.sub(r'<figure class="shot">.*?<figcaption>(.*?)</figcaption>\s*</figure>', r"<p>\1</p>", body, flags=re.S)
    body = re.sub(r"<figure.*?</figure>|<svg.*?</svg>|<h1[^>]*>.*?</h1>|<nav.*?</nav>", " ", body, flags=re.S)
    out: list[dict] = []

    def add(anchor: str, heading: str, shown: list[list[str]], words: str = "", main: bool = False) -> None:
        text = words or " ".join(t for _, t in shown)
        if heading and (shown or words):
            piece = {"u": url + (f"#{anchor}" if anchor else ""), "p": title, "s": section, "h": heading,
                     "x": text[:2400], "b": shown[:9]}
            if main:                                        # the part itself, not a row, a term or a question inside it
                piece["m"] = 1
            out.append(piece)

    cuts = [(m.start(), m.end(), m.group(2), plain(m.group(3))) for m in re.finditer(r'<h([23]) id="([^"]+)">(.*?)</h\1>', body, re.S)]
    spans = [(0, 0, "", title)] + cuts
    for i, (_, end, anchor, heading) in enumerate(spans):
        part = body[end:spans[i + 1][0] if i + 1 < len(spans) else len(body)]
        if heading.strip().lower() in LINKS_ONLY:           # a list of links to other pages answers nothing itself
            continue

        listed: list[str] = []                              # what this part's tables and terms are about, for the part itself

        def row(m: re.Match) -> str:                        # a table: each row is a piece of its own
            heads = [plain(c) for c in re.findall(r"<th[^>]*>(.*?)</th>", m.group(0), re.S)]
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(0), re.S):
                cells = [plain(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
                if len(cells) >= 2 and cells[0]:
                    shown = [["p", (f"{heads[k]}: " if k < len(heads) and heads[k] else "") + c] for k, c in enumerate(cells[1:], 1) if c]
                    add(anchor, cells[0], shown, " ".join(cells))
                    listed.append(f"{cells[0]}: {cells[1]}" if len(cells[0]) + len(cells[1]) < 170 else cells[0])
            return " "

        def term(m: re.Match) -> str:                       # a definition list: each term is a piece of its own
            add(anchor, plain(m.group(1)), [["p", plain(m.group(2))]])
            return " "

        def asked(m: re.Match) -> str:                      # the questions page: a bold question, then its answer
            add(anchor, plain(m.group(1)), [["p", plain(m.group(2))]])
            return " "

        part = re.sub(r"<table.*?</table>", row, part, flags=re.S)
        part = re.sub(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", term, part, flags=re.S)
        part = re.sub(r"<p>\s*<strong>((?:(?!</strong>).)*?\?)</strong>\s*(?:<br\s*/?>)?(.*?)</p>", asked, part, flags=re.S)
        shown = blocks(part)
        words = " ".join(x for _, x in shown)
        if listed:                                          # a part that is mostly a table still answers for itself, with its rows
            shown = shown[:3] + [["li", x] for x in listed[:7]]
            words += " " + " ".join(x.split(":")[0] for x in listed[:40])
        add(anchor, heading, shown, words, main=True)
    return out


def mentor(answer: dict, places: set) -> dict:
    """One answer from site/mentor.json as a piece: its home is the first guide page it names, and every page it names
    has to exist. A line starting "- " is a list item, "$ " something to type, anything else a paragraph."""
    for url, _ in answer["see"]:
        if url not in places:
            raise ValueError(f"site/mentor.json: {answer['id']} names a place the guide does not have: {url}")
    shown = [["li", a[2:]] if a.startswith("- ") else ["code", a[2:]] if a.startswith("$ ") else ["p", a] for a in answer["a"]]
    return {"u": answer["see"][0][0], "p": "From a mentor", "s": "From a mentor", "h": answer["title"],
            "x": " ".join(b[1] for b in shown), "b": shown, "m": 1, "mt": answer["id"],
            "see": [{"u": u, "label": label} for u, label in answer["see"][1:]], "next": answer.get("next", [])}


def knowledge(rendered: list[tuple[str, str, str, str]]) -> dict:
    """Everything the assistant loads: the pieces of every page, and site/assistant.json."""
    extra = json.loads((HERE / "assistant.json").read_text(encoding="utf-8"))
    kb = [piece for url, title, section, body in rendered for piece in pieces(url, title, section, body)]
    places = {p["u"] for p in kb} | {p["u"].split("#")[0] for p in kb}
    for answer in json.loads((HERE / "mentor.json").read_text(encoding="utf-8"))["answers"]:
        kb.append(mentor(answer, places))
        extra.setdefault("ask", []).append({"to": answer["see"][0][0], "h": answer["title"], "q": answer["q"]})
    known = places | {(p["u"], p["h"]) for p in kb}
    for ask in extra.get("ask", []):                 # "to" is a page or a heading's link; "h" picks one piece on it by its heading
        if (ask["to"], ask["h"]) not in known if "h" in ask else ask["to"] not in known:
            raise ValueError(f"site/assistant.json: no such place in the guide: {ask['to']} {ask.get('h', '')}")
    return {"pieces": kb, **extra}


def script(rendered: list[tuple[str, str, str, str]]) -> str:
    return "window.QZ_KB=" + json.dumps(knowledge(rendered), ensure_ascii=False, separators=(",", ":")) + ";\n"
