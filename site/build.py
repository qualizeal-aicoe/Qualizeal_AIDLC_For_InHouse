"""Build the Studio's guide: the pages in site/content, the navigation in site/site.json, into one static site.

    python3 site/build.py [--out _site] [--check]

Nothing on the built site asks another server for anything: pages, styles, fonts, the script, the search index and
the videos are all files in the folder. Links between pages are relative, so the same folder works on GitHub Pages,
behind any web server, as a preview, or opened from disk.

Some pages pull text from the repository when they are built (`<!-- include: docs/EVALS.md -->`, or one section:
`<!-- include: README.md#Starters -->`), so the guide says what the Studio's own documents say and cannot fall behind
them. A link inside included text goes to the guide's page for that document when there is one, else to the file on
GitHub.

--check fails the build (exit 1) on: a page in the navigation that does not exist, a page that is not in the
navigation, a link to a page, heading, image or video that does not exist, a script, style, font or picture loaded
from another server, a word or name from the list of names the Studio never ships (tests/test_release.py keeps it as
hashes, so the names are not written here either), or an include that finds nothing.

Needs Python 3.11 or later with Markdown, PyMdown Extensions and Pygments, at the versions in site/requirements.txt.
.github/workflows/guide.yml builds the site with --check on every change and publishes it to GitHub Pages from main.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import posixpath
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import markdown
from pygments.formatters import HtmlFormatter

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
import assistant_kb  # noqa: E402
CONTENT = HERE / "content"
EXTENSIONS = ["tables", "attr_list", "md_in_html", "def_list", "abbr", "admonition", "sane_lists", "toc",
              "pymdownx.superfences", "pymdownx.highlight", "pymdownx.inlinehilite", "pymdownx.tabbed",
              "pymdownx.details", "pymdownx.tasklist", "pymdownx.keys"]


def _config() -> dict:
    return {"toc": {"permalink": "#", "permalink_title": "Link to this section", "toc_depth": "2-3"},
            "pymdownx.highlight": {"css_class": "highlight", "guess_lang": False, "pygments_lang_class": True},
            "pymdownx.tabbed": {"alternate_style": True},
            "pymdownx.superfences": {"custom_fences": [{"name": "term", "class": "term", "format": term_format}]},
            "pymdownx.tasklist": {"custom_checkbox": True}}


FENCE = re.compile(r"^\s*(```|~~~)")
TERM_MARKS = re.compile(r"\b(?:(?P<bad>NOT MET|FAIL|failed|refused|denied)|(?P<warn>WARN|WAITING|pending|awaiting_approval|"
                        r"waiting for a person)|(?P<ok>PASS|MET|passed|ready for a live session|answered|acted|done))\b")


def term_format(source, language, css_class, options, md, **kwargs):
    """```term blocks: real terminal output, coloured the way the terminal shows it. A line starting `$ ` is the command
    that was typed; `…` marks lines left out. Nothing inside is changed but the colour."""
    lines = []
    for line in source.rstrip("\n").split("\n"):
        e = html.escape(line)
        if line.startswith("$ "):
            lines.append(f'<span class="cmd">{e}</span>')
        elif line.strip() in ("…", "..."):
            lines.append(f'<span class="dim">{e}</span>')
        else:
            lines.append(TERM_MARKS.sub(lambda m: f'<span class="{m.lastgroup}">{m.group(0)}</span>', e))
    return '<pre class="term"><code>' + "\n".join(lines) + "</code></pre>"


HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def never_hashes() -> set[str]:
    """The names the Studio never ships, as the release test keeps them: one list, two checks."""
    src = (REPO / "tests" / "test_release.py").read_text(encoding="utf-8")
    block = src[src.index("NEVER = {"):]
    block = block[:block.index("}")]
    found = set(re.findall(r'"([0-9a-f]{64})"', block))
    if not found:
        raise SystemExit("tests/test_release.py has no NEVER list; the guide cannot be checked")
    return found


def leak(text: str, banned: set[str]) -> str | None:
    words = re.findall(r"[a-z0-9]+", text.lower())
    for g in set(words) | {f"{a} {b}" for a, b in zip(words, words[1:])}:
        if hashlib.sha256(g.encode()).hexdigest() in banned:
            return "a name the Studio never ships"
    return None


def load_site() -> dict:
    site = json.loads((HERE / "site.json").read_text(encoding="utf-8"))
    site["pages"] = []
    for sec in site["nav"]:
        for p in sec["pages"]:
            p["section"] = sec["section"]
            site["pages"].append(p)
    return site


def version() -> str:
    plugin = REPO / "plugins" / "qz-aidlc" / ".claude-plugin" / "plugin.json"
    return json.loads(plugin.read_text(encoding="utf-8"))["version"]


def release_url(repo_url: str, what: str, ver: str) -> str:
    """Where a file of this version's release is: `release:aidlc`, `release:console`, `release:sums`, `release:page`."""
    console = json.loads((REPO / "plugins" / "qz-console" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    files = {"aidlc": f"qz-aidlc-{ver}.zip", "console": f"qz-console-{console}.zip", "sums": "SHA256SUMS",
             "provenance": f"qz-studio-{ver}.intoto.jsonl"}
    if what == "page":
        return f"{repo_url}/releases/tag/v{ver}"
    if what == "source":
        return f"{repo_url}/archive/refs/tags/v{ver}.zip"
    if what not in files:
        raise ValueError(f"no such release file: release:{what}")
    return f"{repo_url}/releases/download/v{ver}/{files[what]}"


def url_of(file: str) -> str:
    return file[:-3] + ".html"


def rel(from_url: str, to: str) -> str:
    """A relative link from one page's address to another file of the site."""
    return "../" * from_url.count("/") + to


# ---------------------------------------------------------------- includes


def _lines_outside_fences(lines: list[str]):
    fenced = False
    for i, line in enumerate(lines):
        if FENCE.match(line):
            fenced = not fenced
            yield i, line, True
            continue
        yield i, line, fenced


def _section(text: str, title: str, where: str) -> tuple[str, int]:
    lines = text.splitlines()
    start = level = None
    for i, line, fenced in _lines_outside_fences(lines):
        m = None if fenced else HEADING.match(line)
        if not m:
            continue
        if start is None and m.group(2).strip() == title:
            start, level = i, len(m.group(1))
        elif start is not None and len(m.group(1)) <= level:
            return "\n".join(lines[start + 1:i]), level
    if start is None:
        raise ValueError(f"{where}: no heading '{title}'")
    return "\n".join(lines[start + 1:]), level


def _shift(text: str, by: int) -> str:
    if not by:
        return text
    out = []
    for _, line, fenced in _lines_outside_fences(text.splitlines()):
        m = None if fenced else HEADING.match(line)
        if m:
            n = max(2, min(6, len(m.group(1)) - by))
            line = "#" * n + " " + m.group(2)
        out.append(line)
    return "\n".join(out)


def _relink(text: str, src: str, page_file: str, sources: dict[str, str]) -> str:
    """Links in text taken from a repository file: to the guide's page for that file when there is one, else to the
    file on GitHub. Pictures under docs/media come from the guide's own media folder."""
    base = posixpath.dirname(src)
    here = posixpath.dirname(page_file)

    def fix(m):
        label, target, title = m.group(1), m.group(2), m.group(3) or ""
        if re.match(r"^(https?:|mailto:|#|repo:|data:)", target):
            return m.group(0)
        path, _, anchor = target.partition("#")
        resolved = posixpath.normpath(posixpath.join(base, path)) if path else src
        hash_ = f"#{anchor}" if anchor else ""
        if resolved in sources:
            new = posixpath.relpath(sources[resolved], here or ".") + hash_
        elif resolved.startswith("docs/media/"):
            new = posixpath.relpath("media/" + resolved[len("docs/media/"):], here or ".")
        else:
            new = "repo:" + resolved + ("/" if (REPO / resolved).is_dir() else "") + hash_
        return f"{label}({new}{title})"
    return re.sub(r"(!?\[[^\]]*\])\(([^)\s]+)(\s+\"[^\"]*\")?\)", fix, text)


def includes(text: str, page_file: str, sources: dict[str, str]) -> str:
    def inc(m):
        spec = m.group(1).strip()
        path, _, title = spec.partition("#")
        body = (REPO / path).read_text(encoding="utf-8")
        if title:
            body, level = _section(body, title.strip(), spec)
            body = _shift(body, level - 1)
        else:
            body = re.sub(r"\A\s*#{1,2} [^\n]*\n", "", body, count=1)
        # Who prepared a document, and for which release, is the document's own front matter: the guide says who
        # prepared it in its footer.
        body = re.sub(r"\A\s*Prepared by [^\n]*(?:\n[^\n]+)*\n", "", body, count=1)
        return _relink(body.strip("\n"), path, page_file, sources)

    def log(m):
        body = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        heads = [h.start() for h in re.finditer(r"(?m)^## ", body)]
        n = int(m.group(1))
        part = body[heads[0]:heads[n]] if len(heads) > n else body[heads[0]:]
        return _relink(part, "CHANGELOG.md", page_file, sources)
    text = re.sub(r"<!-- include: (.+?) -->", inc, text)
    return re.sub(r"<!-- changelog: (\d+) -->", log, text)


# ---------------------------------------------------------------- pages


LIST_ITEM = re.compile(r"^ {0,3}(?:[-*+]|\d+[.)]) +\S")
FENCE = re.compile(r"^ {0,3}(```|~~~)")


def gfm_lists(text: str) -> str:
    """GitHub starts a list right after a paragraph line; Python-Markdown needs a blank line first. Add it, outside
    code fences, so the repository's own documents render the same here as on GitHub."""
    out, fence, prev = [], None, ""
    for line in text.split("\n"):
        m = FENCE.match(line)
        if m:
            fence = None if fence == m.group(1) else (fence or m.group(1))
        elif (fence is None and LIST_ITEM.match(line) and prev.strip() and not LIST_ITEM.match(prev)
              and not prev[:1].isspace() and not prev.lstrip().startswith(("|", "<", "!!!"))):
            out.append("")
        out.append(line)
        prev = line
    return "\n".join(out)


def video_html(here: str, name: str, caption: str, media: Path) -> str:
    v = rel(here, f"media/{name}.mp4")
    poster = f' poster="{rel(here, f"media/{name}-poster.jpg")}"' if (media / f"{name}-poster.jpg").exists() else ""
    track = (f'<track kind="captions" srclang="en" label="English" src="{rel(here, f"media/{name}.vtt")}" default>'
             if (media / f"{name}.vtt").exists() else "")
    meta = json.loads((media / f"{name}.json").read_text(encoding="utf-8")) if (media / f"{name}.json").exists() else {}
    length = f' · {meta["length"]}' if meta.get("length") else ""
    return (f'<figure class="video"><video controls playsinline preload="metadata"{poster} aria-label="{html.escape(caption)}">'
            f'<source src="{v}" type="video/mp4">{track}</video>'
            f'<figcaption><span>{html.escape(caption)}{length}</span><a href="{v}" download>Download the MP4</a></figcaption></figure>')


def gallery_html(here: str, rows: str, media: Path) -> str:
    """One player and the list of what it can play: `name | title | one line` on each row of a `<!-- gallery -->` block.
    Each row is a link to its MP4, so the list works without the page's script; with it, the row plays in the player."""
    items = []
    for row in rows.strip().splitlines():
        name, title, line = [c.strip() for c in row.split("|", 2)]
        if not (media / f"{name}.mp4").exists():
            raise ValueError(f"the gallery names a video that is not there: {name}")
        meta = json.loads((media / f"{name}.json").read_text(encoding="utf-8")) if (media / f"{name}.json").exists() else {}
        items.append({"name": name, "title": title, "line": line, "length": meta.get("length", ""),
                      "narrated": bool(meta.get("narrated")), "vtt": (media / f"{name}.vtt").exists(),
                      "poster": (media / f"{name}-poster.jpg").exists()})
    first = items[0]
    rows_html = []
    for i, it in enumerate(items):
        m = lambda ext, it=it: rel(here, f"media/{it['name']}{ext}")  # noqa: E731
        thumb = f'<img src="{m("-poster.jpg")}" alt="" loading="lazy" width="160" height="90">' if it["poster"] else "<i></i>"
        note = " · ".join(x for x in (it["length"], "narrated" if it["narrated"] else "captions") if x)
        rows_html.append(
            f'<li><a href="{m(".mp4")}" data-play="{it["name"]}" data-title="{html.escape(it["title"])}" data-length="{it["length"]}"'
            + (f' data-vtt="{m(".vtt")}"' if it["vtt"] else "") + (f' data-poster="{m("-poster.jpg")}"' if it["poster"] else "")
            + (' aria-current="true"' if i == 0 else "") + f'>{thumb}<span><b>{html.escape(it["title"])}</b>'
            f'<small>{html.escape(it["line"])}</small><em>{html.escape(note)}</em></span></a></li>')
    return (f'<div class="gallery" data-gallery>{video_html(here, first["name"], first["title"], media)}'
            f'<ol class="reel" aria-label="Videos">{"".join(rows_html)}</ol></div>')


def render(site: dict, page: dict, abbreviations: str, media: Path) -> tuple[str, list, str]:
    here = url_of(page["file"])
    ver = version()
    src = includes((CONTENT / page["file"]).read_text(encoding="utf-8"), page["file"], site["sources"])
    src = src.replace("{{version}}", ver)
    src = re.sub(r"<!-- gallery\n(.+?)\n-->", lambda m: gallery_html(here, m.group(1), media), src, flags=re.S)
    src = re.sub(r"<!-- video: ([\w-]+) \| (.+?) -->", lambda m: video_html(here, m.group(1), m.group(2), media), src)
    src = gfm_lists(src)
    md = markdown.Markdown(extensions=EXTENSIONS, extension_configs=_config())
    body = md.convert(src + "\n\n" + abbreviations)
    repo_url = site["repo_url"]

    def link(m):
        attr, target = m.group(1), m.group(2)
        if target.startswith("repo:"):
            path = target[5:]
            path, _, anchor = path.partition("#")
            kind = "tree" if path.endswith("/") else "blob"
            return f'{attr}="{repo_url}/{kind}/main/{path.rstrip("/")}' + (f"#{anchor}" if anchor else "") + '"'
        if target.startswith("release:"):
            return f'{attr}="{release_url(repo_url, target[8:], ver)}"'
        if re.match(r"^(https?:|mailto:|#|data:)", target):
            return m.group(0)
        path, _, anchor = target.partition("#")
        if path.endswith(".md"):
            norm = posixpath.normpath(posixpath.join(posixpath.dirname(page["file"]), path))
            return f'{attr}="{rel(here, url_of(norm))}' + (f"#{anchor}" if anchor else "") + '"'
        return m.group(0)
    body = re.sub(r'(href|src|poster)="([^"]+)"', link, body)
    # Abbreviations are explained in running text, not in headings.
    body = re.sub(r"(<h[1-6][^>]*>)(.*?)(</h[1-6]>)", lambda m: m.group(1) + re.sub(r'<abbr title="[^"]*">(.*?)</abbr>', r"\1",
                  m.group(2)) + m.group(3), body, flags=re.S)
    # Tables scroll inside their own box on a phone, never the page.
    body = body.replace("<table>", '<div class="table"><table>').replace("</table>", "</table></div>")
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", body, flags=re.S)
    title = page.get("title") or (re.sub(r'<a class="headerlink"[^>]*>.*?</a>', "", h1.group(1)) if h1 else page["file"])
    return body, md.toc_tokens, html.unescape(re.sub(r"<[^>]+>", "", title)).strip()


def nav_html(site: dict, here: str) -> str:
    out = []
    for sec in site["nav"]:
        items = []
        for p in sec["pages"]:
            u = url_of(p["file"])
            cur = ' aria-current="page"' if u == here else ""
            items.append(f'<li><a href="{rel(here, u)}"{cur}>{html.escape(p["nav"])}</a></li>')
        opened = " open" if sec.get("open") or any(url_of(p["file"]) == here for p in sec["pages"]) else ""
        out.append(f'<details class="navsec"{opened}><summary>{html.escape(sec["section"])}</summary>'
                   f'<ul>{"".join(items)}</ul></details>')
    return "".join(out)


def toc_html(tokens: list) -> str:
    rows = []
    # toc_depth is 2-3, so the top tokens are the page's h2 sections and their children its h3s.
    for t in tokens:
        rows.append(f'<li><a href="#{t["id"]}">{t["name"]}</a></li>')
        rows += [f'<li class="l3"><a href="#{g["id"]}">{g["name"]}</a></li>' for g in t.get("children", [])]
    if len(rows) < 2:
        return '<nav class="toc" aria-hidden="true"></nav>'
    return f'<nav class="toc" aria-label="On this page"><p>On this page</p><ul>{"".join(rows)}</ul></nav>'


def page_html(site: dict, page: dict, body: str, tokens: list, title: str, prev, nxt, ver: str, built: str,
              base: str = "") -> str:
    here = url_of(page["file"])
    a = lambda f: rel(here, f)  # noqa: E731
    pn = ""
    if prev:
        pn += f'<a class="prev" href="{a(url_of(prev["file"]))}"><small>Previous</small>{html.escape(prev["nav"])}</a>'
    if nxt:
        pn += f'<a class="next" href="{a(url_of(nxt["file"]))}"><small>Next</small>{html.escape(nxt["nav"])}</a>'
    edit = f'{site["repo_url"]}/blob/main/site/content/{page["file"]}'
    desc = html.escape(page.get("description") or site["description"])
    full = f'{html.escape(title)} · {html.escape(site["title"])}' if page["file"] != "index.md" else html.escape(site["title"])
    base_tag = f'<base href="{base}">' if base else ""
    canon = f'<link rel="canonical" href="{site["site_url"]}{here}">' if site.get("site_url") and not base else ""
    foot_edit = f'<a href="{edit}">Edit this page on GitHub</a>' if not base else ""
    home = page["file"] == "index.md"
    credit = '<span class="by">Concept and build: Prashobh Paul</span>' if home else ""
    return f"""<!doctype html>
<html lang="en" data-root="{a('')}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{base_tag}<title>{full}</title>
<meta name="description" content="{desc}">
<meta name="color-scheme" content="light dark">
<meta name="author" content="QualiZeal AI Center of Excellence; Prashobh Paul">
{canon}<link rel="icon" href="{a('assets/favicon.png')}">
<link rel="apple-touch-icon" href="{a('assets/apple-touch-icon.png')}">
<link rel="stylesheet" href="{a('assets/site.css')}">
<script>(function(){{try{{var t=localStorage.getItem('qz-theme');}}catch(e){{}}var d=t||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');document.documentElement.dataset.theme=d;}})();</script>
</head>
<body{' class="home"' if home else ''}>
<a class="skip" href="#main">Skip to the content</a>
<header class="bar">
  <button class="menu" type="button" aria-label="Sections" aria-controls="side" aria-expanded="false"><span></span></button>
  <a class="brand" href="{a('index.html')}"><span class="plate"><img src="{a('assets/wordmark.png')}" alt="QualiZeal" width="110" height="24"></span><span class="name">{html.escape(site['short'])}</span><span class="ver">{ver}</span></a>
  <div class="search" role="search">
    <input id="q" type="search" placeholder="Search" aria-label="Search the guide" autocomplete="off" spellcheck="false">
    <kbd class="slash" aria-hidden="true">/</kbd>
    <div id="hits" class="hits" role="listbox" aria-label="Search results" hidden></div>
  </div>
  <button class="theme" type="button" aria-label="Dark or light" title="Dark or light"></button>
  <a class="gh" href="{site['repo_url']}" title="The repository on GitHub">GitHub</a>
</header>
<div class="shell">
  <aside id="side" class="side" aria-label="Sections"><nav>{nav_html(site, here)}</nav></aside>
  <main id="main" class="doc">
    <p class="crumb">{html.escape(page['section'])}</p>
    {body}
    <nav class="pn" aria-label="Previous and next">{pn}</nav>
    <footer class="foot"><span>Prepared by the QualiZeal AI Center of Excellence (AI CoE). Studio {ver}; this guide was built {built}.</span>
      {credit}{foot_edit}</footer>
  </main>
  {toc_html(tokens)}
</div>
<script src="{a('assets/site.js')}" defer></script>
<script src="{a('assets/experience.js')}" defer></script>
<script src="{a('assets/assistant.js')}" defer></script>
</body>
</html>
"""


def sections(body: str) -> list[tuple[str, str, str]]:
    """The page cut at its h2 and h3 headings, as (id, heading, text), for the search index."""
    body = re.sub(r"<h1[^>]*>.*?</h1>", "", body, flags=re.S)
    body = re.sub(r'<a class="headerlink"[^>]*>.*?</a>', "", body, flags=re.S)
    out, cur_id, cur_h, buf = [], "", "", []
    for m in re.finditer(r'<h([23]) id="([^"]+)">(.*?)</h\1>|<[^>]+>|([^<]+)', body, re.S):
        if m.group(1):
            out.append((cur_id, cur_h, " ".join(buf)))
            cur_id, cur_h, buf = m.group(2), html.unescape(re.sub(r"<[^>]+>", "", m.group(3))).strip(), []
        elif m.group(4):
            buf.append(html.unescape(m.group(4)))
    out.append((cur_id, cur_h, " ".join(buf)))
    return [(i, h, re.sub(r"\s+", " ", t).strip()) for i, h, t in out if t.strip() or h]


def check(site: dict, out: Path, pages: dict[str, str], banned: set[str]) -> list[str]:
    errs = []
    files = {str(p.relative_to(CONTENT)).replace("\\", "/") for p in CONTENT.rglob("*.md")}
    listed = [p["file"] for p in site["pages"]]
    errs += [f"in the navigation but missing: {f}" for f in sorted(set(listed) - files)]
    errs += [f"not in the navigation: {f}" for f in sorted(files - set(listed))]
    errs += [f"in the navigation twice: {f}" for f in sorted({f for f in listed if listed.count(f) > 1})]
    ids = {u: set(re.findall(r' id="([^"]+)"', h)) for u, h in pages.items()}
    root = out.resolve()
    for u, h in pages.items():
        for tag in re.findall(r"<(?:link|script|img|source|track|video|iframe|audio)\b[^>]*>", h):
            if re.search(r'(?:src|href|poster)="(?:https?:)?//', tag) and not tag.startswith("<link rel=\"canonical\""):
                errs.append(f"{u}: loads from another server: {tag[:90]}")
        if "url(http" in h or "@import" in h:
            errs.append(f"{u}: a style that loads from another server")
        base = posixpath.dirname(u)
        for attr, target in re.findall(r'(href|src|poster)="([^"]+)"', h):
            if re.match(r"^(mailto:|data:|https?:)", target):
                continue
            path, _, anchor = target.partition("#")
            if not path:
                if anchor and anchor not in ids[u]:
                    errs.append(f"{u}: no heading #{anchor} on this page")
                continue
            dest = (out / base / path).resolve()
            if root not in dest.parents and dest != root:
                errs.append(f"{u}: {target} leaves the site")
                continue
            key = str(dest.relative_to(root)).replace("\\", "/")
            if not dest.exists():
                errs.append(f"{u}: {target} does not exist")
            elif anchor and key in ids and anchor not in ids[key]:
                errs.append(f"{u}: {target} names a heading that is not there")
        text = html.unescape(re.sub(r"<[^>]+>", " ", h))
        if leak(text, banned):
            errs.append(f"{u}: {leak(text, banned)}")
    css = (out / "assets" / "site.css").read_text(encoding="utf-8")
    if re.search(r"url\((['\"]?)(https?:)?//", css) or "@import" in css:
        errs.append("assets/site.css loads from another server")
    for vtt in (out / "media").glob("*.vtt"):
        if leak(vtt.read_text(encoding="utf-8"), banned):
            errs.append(f"media/{vtt.name}: a name the Studio never ships")
    return errs


def build(out: Path, strict: bool) -> int:
    site = load_site()
    ver = version()
    built = datetime.now(timezone.utc).strftime("%d %B %Y").lstrip("0")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copytree(HERE / "assets", out / "assets")
    media = out / "media"
    media.mkdir()
    for folder in (REPO / "docs" / "media", HERE / "media"):
        for f in sorted(folder.glob("*")) if folder.exists() else []:
            if f.is_file() and f.suffix.lower() in (".mp4", ".m4a", ".jpg", ".png", ".vtt", ".json", ".gif", ".svg", ".webp"):
                shutil.copy2(f, media / f.name)
    style = HtmlFormatter(style=site.get("code_style", "github-dark"), nobackground=True).get_style_defs(".highlight")
    css = (HERE / "assets" / "site.css").read_text(encoding="utf-8")
    (out / "assets" / "site.css").write_text(css + "\n/* Code colours, from Pygments */\n" + style + "\n", encoding="utf-8")
    abbreviations = (HERE / "abbreviations.md").read_text(encoding="utf-8") if (HERE / "abbreviations.md").exists() else ""
    pages, index, errs, rendered = {}, [], [], []
    order = site["pages"]
    for i, p in enumerate(order):
        try:
            body, tokens, title = render(site, p, abbreviations, media)
        except (ValueError, FileNotFoundError) as e:
            errs.append(f"{p['file']}: {e}")
            continue
        u = url_of(p["file"])
        doc = page_html(site, p, body, tokens, title, order[i - 1] if i else None,
                        order[i + 1] if i + 1 < len(order) else None, ver, built)
        (out / u).parent.mkdir(parents=True, exist_ok=True)
        (out / u).write_text(doc, encoding="utf-8")
        pages[u] = doc
        rendered.append((u, title, p["section"], body))
        for anchor, head, text in sections(body):
            index.append({"u": u + (f"#{anchor}" if anchor else ""), "t": title, "s": head, "x": text[:1500]})
    (out / "assets" / "search-index.js").write_text(
        "window.QZ_INDEX=" + json.dumps(index, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    try:                                            # what the assistant answers from: the same pages, cut into pieces
        (out / "assets" / "assistant-kb.js").write_text(assistant_kb.script(rendered), encoding="utf-8")
    except ValueError as e:
        errs.append(str(e))
    base = site.get("base_path", "")
    lost = {"file": "404.md", "section": "Not found", "nav": "Not found"}
    (out / "404.html").write_text(page_html(
        site, lost, '<h1 id="not-found">That page is not here</h1><p>It may have moved. Search above, or start again from '
        '<a href="index.html">the home page</a>.</p>', [], "Not found", None, None, ver, built, base=base), encoding="utf-8")
    if site.get("site_url"):
        rows = "".join(f"<url><loc>{site['site_url']}{url_of(p['file'])}</loc></url>" for p in order)
        (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/'
                                         f'schemas/sitemap/0.9">{rows}</urlset>\n', encoding="utf-8")
        (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {site['site_url']}sitemap.xml\n", encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    if strict:
        errs += check(site, out, pages, never_hashes())
    for e in errs:
        print("FAIL", e)
    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
    files = sum(1 for f in out.rglob("*") if f.is_file())
    print(f"{len(pages)} pages, {len(index)} search entries, {files} files, {size / 1e6:.1f} MB in {out}"
          + (f"; {len(errs)} problem(s)" if errs else ("; checked" if strict else "")))
    return 1 if errs else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(REPO / "_site"), help="where the site goes (default: _site)")
    ap.add_argument("--check", action="store_true",
                    help="fail on broken links, missing media, outside requests or names the Studio never ships")
    a = ap.parse_args(argv)
    return build(Path(a.out), a.check)


if __name__ == "__main__":
    sys.exit(main())
