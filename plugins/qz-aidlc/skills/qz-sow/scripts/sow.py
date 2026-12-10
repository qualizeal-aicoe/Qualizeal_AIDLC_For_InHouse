"""Fill the QualiZeal SOW template (Word) from a content file and the pricing engine's
client view. Guidance text in angle brackets is removed; tables are filled and
extended in the template's own formatting. Cost, pay rate and margin never appear.

The template was written for testing services. A build-and-run engagement priced by phase
(fixed fees, a monthly managed service) is described by the content alone: `loading` fills
the resource plan without a pricing run, `fixed_services` and `fixed_total` the fixed-cost
table, and `payment_terms`, `assumptions`, `dependencies`, `escalation_text` and
`extra_sections` replace the template's testing wording in those sections. `replace` swaps
any other template text, such as its bracketed standard values.

The table of contents is rewritten from the finished headings, so a renamed or added section
is listed under its own name; `toc_pages` ({"heading": page}) sets its page numbers, which
Word also refreshes when the file is opened."""
from __future__ import annotations

import copy
import datetime as dt
import re
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

GUIDE = re.compile(r"^\s*<[^<>]{0,260}>\s*$")
DROP_LINES = ("Top of Form", "This section does not apply to staff augment", "For staff augment projects", "Note:")


def _set_par(p, text: str, keep_label: bool = False) -> None:
    """Put `text` in the paragraph, in its first run's formatting. With `keep_label`, a line written as
    "Label: rest" over a template line whose first run is a bold "Label:" keeps the label bold."""
    runs = p.runs
    if not runs:
        r = p.add_run(text)
        mark = p._p.pPr.find(qn("w:rPr")) if p._p.pPr is not None else None
        if mark is not None:                     # an empty template cell keeps its font in the paragraph mark
            rpr = copy.deepcopy(mark)
            for x in list(rpr):
                if x.tag in (qn("w:ins"), qn("w:del"), qn("w:moveFrom"), qn("w:moveTo")):
                    rpr.remove(x)
            old = r._r.find(qn("w:rPr"))
            if old is not None:
                r._r.remove(old)
            r._r.insert(0, rpr)
        return
    if keep_label and len(runs) > 1 and runs[0].bold and runs[0].text.rstrip().endswith(":") and ":" in text[:60]:
        label, rest = text.split(":", 1)
        runs[0].text = label + ":"
        runs[1].text = " " + rest.lstrip()
        for r in runs[2:]:
            r.text = ""
        return
    carrier = next((r for r in runs if r.text.strip()), runs[0])   # a leading space run has no say in the look
    carrier.text = text
    for r in runs:
        if r is not carrier:
            r.text = ""


# Word checks the order of these elements; a child added out of place can make it report the file as damaged.
_ORDER = {
    "pPr": "pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs "
           "suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd "
           "snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection textAlignment "
           "textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange",
    "tcPr": "cnfStyle tcW gridSpan hMerge vMerge tcBorders shd noWrap tcMar textDirection tcFitText vAlign hideMark "
            "headers cellIns cellDel cellMerge tcPrChange",
    "settings": "writeProtection view zoom removePersonalInformation removeDateAndTime doNotDisplayPageBoundaries "
                "displayBackgroundShape printPostScriptOverText printFractionalCharacterWidth printFormsData "
                "embedTrueTypeFonts embedSystemFonts saveSubsetFonts saveFormsData mirrorMargins alignBordersAndEdges "
                "bordersDoNotSurroundHeader bordersDoNotSurroundFooter gutterAtTop hideSpellingErrors "
                "hideGrammaticalErrors activeWritingStyle proofState formsDesign attachedTemplate linkStyles "
                "stylePaneFormatFilter stylePaneSortMethod documentType mailMerge revisionView trackRevisions "
                "doNotTrackMoves doNotTrackFormatting documentProtection autoFormatOverride styleLockTheme "
                "styleLockQFSet defaultTabStop autoHyphenation consecutiveHyphenLimit hyphenationZone "
                "doNotHyphenateCaps showEnvelope summaryLength clickAndTypeStyle defaultTableStyle evenAndOddHeaders "
                "bookFoldRevPrinting bookFoldPrinting bookFoldPrintingSheets drawingGridHorizontalSpacing "
                "drawingGridVerticalSpacing displayHorizontalDrawingGridEvery displayVerticalDrawingGridEvery "
                "doNotUseMarginsForDrawingGridOrigin drawingGridHorizontalOrigin drawingGridVerticalOrigin "
                "doNotShadeFormData noPunctuationKerning characterSpacingControl printTwoOnOne strictFirstAndLastChars "
                "noLineBreaksAfter noLineBreaksBefore savePreviewPicture doNotValidateAgainstSchema saveInvalidXml "
                "ignoreMixedContent alwaysShowPlaceholderText doNotDemarcateInvalidXml saveXmlDataOnly "
                "useXSLTWhenSaving saveThroughXslt showXMLTags alwaysMergeEmptyNamespace updateFields hdrShapeDefaults "
                "footnotePr endnotePr compat docVars rsids mathPr attachedSchema themeFontLang clrSchemeMapping "
                "doNotIncludeSubdocsInStats doNotAutoCompressPictures forceUpgrade captions readModeInkLockDown "
                "smartTagType schemaLibrary shapeDefaults doNotEmbedSmartTags decimalSymbol listSeparator",
}
_WNS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _place(parent, child) -> None:
    """Insert `child` into `parent` where the Word schema puts it: before the first sibling that must follow it."""
    order = _ORDER[parent.tag[len(_WNS):]].split()
    mine = order.index(child.tag[len(_WNS):])
    for sib in parent:
        name = sib.tag[len(_WNS):] if isinstance(sib.tag, str) and sib.tag.startswith(_WNS) else None
        if name in order and order.index(name) > mine:
            sib.addprevious(child)
            return
    parent.append(child)


def _fresh(el):
    """A copied paragraph or row must not repeat its original's bookmarks or Word paragraph ids."""
    for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
        for b in list(el.iter(qn(tag))):
            b.getparent().remove(b)
    w14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"
    for x in el.iter():
        for a in (w14 + "paraId", w14 + "textId"):
            if a in x.attrib:
                del x.attrib[a]
    return el


def _numbered(p) -> bool:
    ppr = p._p.pPr
    return ppr is not None and ppr.find(qn("w:numPr")) is not None


def _delete(p) -> None:
    el = p._element
    el.getparent().remove(el)


def _replace_everywhere(doc, mapping: dict[str, str], client: str = "") -> None:
    def fix(par):
        full = par.text
        new = full
        for k, v in mapping.items():
            new = new.replace(k, v)
        if client:
            new = re.sub(re.escape(client) + r"(?=[a-z])", client + " ", new)
        if new != full:
            _set_par(par, new)
    for p in doc.paragraphs:
        fix(p)
    for t in doc.tables:
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    fix(p)
    for s in doc.sections:
        for p in s.header.paragraphs + s.footer.paragraphs:
            fix(p)


def _section_paras(doc, heading: str, stop_styles=("Heading 1", "Heading 2")):
    out, on = [], False
    for p in doc.paragraphs:
        if p.style.name in stop_styles:
            if on:
                break
            on = p.text.strip() == heading
            continue
        if on:
            out.append(p)
    return out


def _fill_list(doc, heading: str, items: list[str]) -> None:
    """Replace the items under `heading` with `items`. Items are the section's list paragraphs, or, where the
    template writes its list as numbered plain paragraphs (the escalation levels), those."""
    paras = [p for p in _section_paras(doc, heading) if p.text.strip()]
    lists = [p for p in paras if p.style.name == "List Paragraph"] or [p for p in paras if _numbered(p)]
    if not lists or not items:
        return
    proto = lists[0]
    for p in lists[1:]:
        _delete(p)
    plain = not _numbered(proto) and len(items) > 1      # separate paragraphs, not bullets: give them room
    _set_par(proto, items[0], keep_label=True)
    if plain:
        proto.paragraph_format.space_after = Pt(6)
        ppr = proto._p.get_or_add_pPr()                   # the list style's contextual spacing would cancel it
        cs = ppr.find(qn("w:contextualSpacing"))
        if cs is None:
            cs = OxmlElement("w:contextualSpacing")
            _place(ppr, cs)
        cs.set(qn("w:val"), "0")
    anchor = proto
    from docx.text.paragraph import Paragraph
    for it in items[1:]:
        new = _fresh(copy.deepcopy(proto._element))
        anchor._element.addnext(new)
        anchor = Paragraph(new, proto._parent)
        _set_par(anchor, it, keep_label=True)


def _par_after(anchor, proto, text: str):
    """A copy of `proto` placed after `anchor`, holding `text`."""
    from docx.text.paragraph import Paragraph
    el = _fresh(copy.deepcopy(proto._element))
    anchor._element.addnext(el) if hasattr(anchor, "_element") else anchor.addnext(el)
    p = Paragraph(el, proto._parent)
    _set_par(p, text)
    return p


def _fill_groups(doc, heading: str, groups: list[dict]) -> None:
    """Replace everything under the Heading 2 `heading` with titled groups of bullets, in the template's own
    Heading 3 and list styles: [{"title": "...", "items": ["..."]}]."""
    ps = doc.paragraphs
    start = next((i for i, p in enumerate(ps) if p.style.name == "Heading 2" and p.text.strip() == heading), None)
    if start is None or not groups:
        return
    end = next((i for i in range(start + 1, len(ps)) if ps[i].style.name in ("Heading 1", "Heading 2")), len(ps))
    body = ps[start + 1:end]
    h3 = next((p for p in body if p.style.name == "Heading 3"), None)
    li = next((p for p in body if p.style.name == "List Paragraph" and p.text.strip()), None)
    if h3 is None or li is None:
        return
    h3_el, li_el = copy.deepcopy(h3._element), copy.deepcopy(li._element)
    from docx.text.paragraph import Paragraph
    h3p, lip = Paragraph(h3_el, h3._parent), Paragraph(li_el, li._parent)
    for p in body:
        _delete(p)
    anchor = ps[start]
    for g in groups:
        anchor = _par_after(anchor, h3p, g["title"])
        for it in g.get("items", []):
            anchor = _par_after(anchor, lip, it)


def _add_sections(doc, before_heading: str, sections: list[dict]) -> None:
    """New Heading 2 sections placed before the Heading 1 `before_heading`: each with paragraphs, bullets and an
    optional table {"columns": [...], "rows": [[...]]} in the style of the template's escalation table. A section
    with `"into": "<an existing Heading 2>"` adds its content at the end of that section instead, with no heading
    of its own (a gates table under the milestone plan, say)."""
    ps = doc.paragraphs
    stop_i = next((i for i, p in enumerate(ps) if p.style.name == "Heading 1" and p.text.strip() == before_heading), None)
    stop = ps[stop_i] if stop_i is not None else None
    # the heading style nearest the new sections, so they match their neighbours
    h2 = next((p for p in reversed(ps[:stop_i]) if p.style.name == "Heading 2"), None) if stop_i is not None else None
    li = next((p for p in ps if p.style.name == "List Paragraph" and p.text.strip()), None)
    if stop is None or h2 is None or li is None or not sections:
        return
    from docx.text.paragraph import Paragraph
    h2p = Paragraph(_fresh(copy.deepcopy(h2._element)), h2._parent)
    lip = Paragraph(_fresh(copy.deepcopy(li._element)), li._parent)
    style_tbl = doc.tables[4] if len(doc.tables) > 4 else None
    cell_rpr = None                                       # the template table's own font, for the new cells
    if style_tbl is not None and len(style_tbl.rows) > 1:
        r0 = next((r for c in style_tbl.rows[1].cells for p in c.paragraphs for r in p.runs), None)
        if r0 is not None and r0._r.find(qn("w:rPr")) is not None:
            cell_rpr = copy.deepcopy(r0._r.find(qn("w:rPr")))
            for b in cell_rpr.findall(qn("w:b")) + cell_rpr.findall(qn("w:bCs")):
                cell_rpr.remove(b)

    def put(cell, text, bold=False):
        cell.text = ""
        r = cell.paragraphs[0].add_run(str(text))
        if cell_rpr is not None:
            old = r._r.find(qn("w:rPr"))
            if old is not None:
                r._r.remove(old)
            r._r.insert(0, copy.deepcopy(cell_rpr))
        if bold:
            r.font.bold = True

    def spacer(after):
        p = OxmlElement("w:p")
        after.addnext(p)
        return p

    def section_end(title):
        """The last element of the Heading 2 section `title`, before the next heading."""
        hs = [p for p in doc.paragraphs if p.style.name in ("Heading 1", "Heading 2")]
        at = next((i for i, p in enumerate(hs) if p.style.name == "Heading 2" and p.text.strip() == title), None)
        if at is None:
            return None
        return hs[at + 1]._element.getprevious() if at + 1 < len(hs) else doc.element.body[-2]

    tail = stop._element.getprevious()
    for sec in sections:
        into = section_end(sec["into"]) if sec.get("into") else None
        if sec.get("into") and into is None:
            continue                                  # no such section in this template: leave the content out
        if into is not None:
            anchor = into
        else:
            anchor = _par_after(tail, h2p, sec["title"])._element
        for text in sec.get("bullets", []) + sec.get("paragraphs", []):
            anchor = _par_after(anchor, lip, text)._element
        tb = sec.get("table")
        if tb:
            if anchor.tag == qn("w:p"):                       # the line before a table stays on its page
                Paragraph(anchor, h2._parent).paragraph_format.keep_with_next = True
            anchor = spacer(anchor)
            Paragraph(anchor, h2._parent).paragraph_format.keep_with_next = True
            t = doc.add_table(rows=1 + len(tb["rows"]), cols=len(tb["columns"]))
            if style_tbl is not None:
                t.style = style_tbl.style
            for i, col in enumerate(tb["columns"]):
                put(t.rows[0].cells[i], col, bold=True)
            for ri, row in enumerate(tb["rows"], 1):
                for ci, v in enumerate(row):
                    put(t.rows[ri].cells[ci], v)
            anchor.addnext(t._tbl)
            anchor = t._tbl
            _keep_together(t)
        anchor = spacer(anchor)
        if into is None:
            tail = anchor


def _keep_together(t) -> None:
    """A short table stays on one page: no row splits, and each row keeps with the next."""
    rows = list(t.rows)
    for i, row in enumerate(rows):
        trpr = row._tr.get_or_add_trPr()
        if trpr.find(qn("w:cantSplit")) is None:
            trpr.append(OxmlElement("w:cantSplit"))
        if i < len(rows) - 1:
            for c in row.cells:
                for p in c.paragraphs:
                    p.paragraph_format.keep_with_next = True


def _keep_headings_with_text(doc) -> None:
    """The template puts empty paragraphs between a heading and its text; they keep with what follows, so a
    heading is never left alone at the foot of a page."""
    ps = doc.paragraphs
    for i, p in enumerate(ps):
        if not p.style.name.startswith("Heading"):
            continue
        p.paragraph_format.keep_with_next = True
        j = i + 1
        while j < len(ps) and not ps[j].text.strip() and ps[j]._p.getprevious() is not None:
            nxt = ps[j]._p.getnext()
            ps[j].paragraph_format.keep_with_next = True
            if nxt is None or nxt.tag != qn("w:p"):
                break
            j += 1


def _widen(t, total_cols: int, label=lambda i: f"M {i}") -> None:
    """Add month columns until the table has `total_cols`, in the last column's formatting, keeping the table's width."""
    from docx.oxml.ns import qn
    grid = t._tbl.find(qn("w:tblGrid"))
    cols = list(grid) if grid is not None else []
    have = len(t.rows[0].cells)
    if have >= total_cols or not cols:
        return
    width = sum(int(c.get(qn("w:w")) or 0) for c in cols)
    for _ in range(total_cols - have):
        grid.append(copy.deepcopy(cols[-1]))
        for tr in t._tbl.iter(qn("w:tr")):
            tcs = tr.findall(qn("w:tc"))
            tcs[-1].addnext(_fresh(copy.deepcopy(tcs[-1])))
    cols = list(grid)
    now = sum(int(c.get(qn("w:w")) or 0) for c in cols)
    if width and now:
        for c in cols:
            c.set(qn("w:w"), str(int(int(c.get(qn("w:w")) or 0) * width / now)))
        for tr in t._tbl.iter(qn("w:tr")):
            for tc in tr.findall(qn("w:tc")):
                w = tc.find(qn("w:tcPr") + "/" + qn("w:tcW"))
                if w is not None and (w.get(qn("w:w")) or "").isdigit():
                    w.set(qn("w:w"), str(int(int(w.get(qn("w:w"))) * width / now)))
    for i in range(have, total_cols):
        _set_cell(t.rows[0].cells[i], label(i))


def _fill_table(t, rows: list[list[str]], header_rows: int = 1, keep_tail: int = 0) -> list:
    """Replace the body rows with `rows`, copying the first body row's formatting; keep `keep_tail` total rows."""
    all_rows = list(t.rows)
    body = all_rows[header_rows:len(all_rows) - keep_tail if keep_tail else None]
    if not body:
        return []
    proto = copy.deepcopy(body[0]._tr)
    for r in body[1:]:
        r._tr.getparent().remove(r._tr)
    trs = [body[0]._tr]
    for _ in rows[1:]:
        n = _fresh(copy.deepcopy(proto))
        trs[-1].addnext(n)
        trs.append(n)
    from docx.table import _Row
    for tr, vals in zip(trs, rows or [[""]]):
        row = _Row(tr, t)
        seen = set()
        for c, v in zip(row.cells, vals):
            if id(c._tc) in seen:
                continue
            seen.add(id(c._tc))
            if c.paragraphs:
                _set_par(c.paragraphs[0], str(v))
                for extra in c.paragraphs[1:]:
                    _delete(extra)
    return list(t.rows)[-keep_tail:] if keep_tail else []


def _set_cell(cell, text: str) -> None:
    if cell.paragraphs:
        _set_par(cell.paragraphs[0], text)


def _shade(cell, fill: str | None) -> None:
    """Set or clear a cell's fill (the milestone plan draws each phase as a shaded bar, as the template does)."""
    tcpr = cell._tc.get_or_add_tcPr()
    old = tcpr.find(qn("w:shd"))
    if old is not None:
        tcpr.remove(old)
    if fill:
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), fill)
        _place(tcpr, shd)


def _headings(doc) -> list:
    """(level, number, title, paragraph) for each numbered Heading 1-3, numbered as the template numbers them."""
    out, n = [], [0, 0, 0]
    for p in doc.paragraphs:
        name = p.style.name if p.style is not None else ""
        if name not in ("Heading 1", "Heading 2", "Heading 3") or not p.text.strip():
            continue
        lvl = int(name[-1])
        n[lvl - 1] += 1
        for j in range(lvl, 3):
            n[j] = 0
        out.append((lvl, ".".join(str(x) for x in n[:lvl]), p.text.strip(), p))
    return out


def toc_pages_from_text(page_texts: list[str], doc_or_heads) -> dict[str, str]:
    """Page numbers for the headings, read from the text of a rendered copy, one string per page. The contents
    page is skipped; a heading is found where a line starts with its number and title."""
    heads = _headings(doc_or_heads) if hasattr(doc_or_heads, "paragraphs") else doc_or_heads
    start = next((i + 1 for i, t in enumerate(page_texts) if re.search(r"(?i)table of contents", t)), 0)
    pages, last = {}, start
    for _, num, title, *_ in heads:
        pat = re.compile(r"(?im)^\s*" + re.escape(num) + r"\.?\s+" + re.escape(title).replace(r"\ ", r"\s+"))
        hit = next((i for i in range(last, len(page_texts)) if pat.search(page_texts[i])), None)
        if hit is not None:
            pages[title] = str(hit + 1)
            last = hit
    return pages


def _rewrite_toc(doc, pages: dict | None = None) -> None:
    """Rewrite the contents list from the finished headings: each entry links to its heading, under the
    heading's own number and title. Page numbers come from `pages`, else the old entry for the same heading,
    else the entry before; Word refreshes them when the file is opened."""
    body = doc.element.body

    def sty(p):
        ppr = p.find(qn("w:pPr"))
        s = ppr.find(qn("w:pStyle")) if ppr is not None else None
        return s.get(qn("w:val")) if s is not None else ""
    entries = [p for p in body.iter(qn("w:p")) if re.fullmatch(r"TOC\d", sty(p)) and p.find(qn("w:hyperlink")) is not None]
    if not entries:
        return
    protos, old = {}, {}
    for p in entries:
        protos.setdefault(int(sty(p)[3:]), p)
        h = p.find(qn("w:hyperlink"))
        ts = [t.text or "" for t in h.iter(qn("w:t"))]
        if ts:
            old[h.get(qn("w:anchor"))] = ts[-1]
    marks = list(body.iter(qn("w:bookmarkStart")))
    next_id = max((int(b.get(qn("w:id"))) for b in marks if (b.get(qn("w:id")) or "").isdigit()), default=0) + 1
    taken = {b.get(qn("w:name")) for b in marks}
    serial = 100000000
    fresh = []
    prev_page = ""
    for lvl, num, title, par in _headings(doc):
        bm = next((b for b in par._p.iter(qn("w:bookmarkStart")) if (b.get(qn("w:name")) or "").startswith("_Toc")), None)
        if bm is None:
            while f"_Toc{serial}" in taken:
                serial += 1
            name = f"_Toc{serial}"
            taken.add(name)
            bs, be = OxmlElement("w:bookmarkStart"), OxmlElement("w:bookmarkEnd")
            bs.set(qn("w:id"), str(next_id)); bs.set(qn("w:name"), name); be.set(qn("w:id"), str(next_id))
            next_id += 1
            ppr = par._p.find(qn("w:pPr"))
            (ppr.addnext(bs) if ppr is not None else par._p.insert(0, bs))
            par._p.append(be)
        else:
            name = bm.get(qn("w:name"))
        page = (pages or {}).get(title) or old.get(name) or prev_page
        prev_page = page
        lower = [k for k in protos if k <= lvl]
        proto = protos[lvl] if lvl in protos else protos[max(lower) if lower else min(protos)]
        p = OxmlElement("w:p")
        if proto.find(qn("w:pPr")) is not None:
            p.append(copy.deepcopy(proto.find(qn("w:pPr"))))
        h = _fresh(copy.deepcopy(proto.find(qn("w:hyperlink"))))
        h.set(qn("w:anchor"), name)
        for it in h.iter(qn("w:instrText")):
            if "PAGEREF" in (it.text or ""):
                it.text = f" PAGEREF {name} \\h "
        ts = list(h.iter(qn("w:t")))
        if len(ts) >= 3:
            ts[0].text, ts[1].text, ts[-1].text = num, title, page
            for t in ts[2:-1]:
                t.text = ""
        elif ts:
            ts[0].text, ts[-1].text = f"{num} {title}", page
        p.append(h)
        fresh.append(p)
    first, last = entries[0], entries[-1]
    lead = []                                   # the field's begin and separate runs sit before the first link
    for c in list(first):
        if c.tag == qn("w:hyperlink"):
            break
        if c.tag != qn("w:pPr"):
            lead.append(c)
    tail, seen = [], False                      # an end run may follow the last link
    for c in list(last):
        if c.tag == qn("w:hyperlink"):
            seen = True
            continue
        if seen:
            tail.append(c)
    first.addprevious(fresh[0])
    for a, b in zip(fresh, fresh[1:]):
        a.addnext(b)
    ppr0 = fresh[0].find(qn("w:pPr"))
    for c in reversed(lead):
        (ppr0.addnext(c) if ppr0 is not None else fresh[0].insert(0, c))
    for c in tail:
        fresh[-1].append(c)
    for p in entries:
        p.getparent().remove(p)


def _money(x: float) -> str:
    return f"${x:,.0f}"


def _drop_rate_card(doc) -> None:
    """Remove the template's 'Rate Card' section: heading, notes and both rate tables.

    A client sees the rate of each role we price for them in the commercials table and
    nothing else; the standard rate card is internal."""
    from docx.oxml.ns import qn
    body = doc.element.body

    def text(el):
        return "".join(t.text or "" for t in el.iter(qn("w:t"))).strip()

    def style(el):
        ps = el.find(qn("w:pPr"))
        st = ps.find(qn("w:pStyle")) if ps is not None else None
        return st.get(qn("w:val")) if st is not None else ""

    kids = list(body.iterchildren())
    start = next((i for i, el in enumerate(kids) if el.tag == qn("w:p") and style(el).startswith("Heading") and text(el).lower() == "rate card"), None)
    if start is not None:
        for el in kids[start:]:
            if el is not kids[start] and el.tag == qn("w:p") and style(el) == "Heading1":
                break
            body.remove(el)
    for el in list(body.iter(qn("w:p"))):  # stale table-of-contents line, if the template cached one
        if style(el).upper().startswith("TOC") and "rate card" in text(el).lower():
            el.getparent().remove(el)


def build(template: str | Path, content: dict, client_view: dict | None, out: str | Path) -> Path:
    doc = Document(str(template))
    client = content["client"]
    today = content.get("date") or dt.date.today().strftime("%d %B %Y")
    num = content.get("sow_number") or dt.date.today().strftime("%d%m%Y") + "_v1.0"
    _replace_everywhere(doc, {
        "<Client Name>": client, "<Client>": client, "<CLIENT>": client, "<Client >": client, "<Client Logo>": "" if content.get("client_logo") else client,
        "<Date>": today, "ddmmyyyy_v1.0": num, "Month xx, 2023": content.get("effective_date", "the date of last signature"),
        "Month XX, 2023": content.get("msa_date", "[MSA date]"), "<1-year>": content.get("term", "one-year"),
        " (This needs to be cross-validated with the MSA copy)": "", "(This needs to be cross-validated with the MSA copy)": "", "<Application Name>": content.get("application", client),
    }, client=client)                            # the template writes "<Client>to resolve": the name gets its space
    if content.get("replace"):
        _replace_everywhere(doc, content["replace"])
    for p in doc.paragraphs:
        t = p.text.strip()
        if t.startswith("< Update the relevant scope"):
            _set_par(p, content["title"])
        elif t == "Prepared by:":
            _set_par(p, f"Prepared by: {content.get('prepared_by', 'QualiZeal')}")
        elif t == "Submitted to:":
            _set_par(p, f"Submitted to: {client}")
    if content.get("client_logo") and Path(content["client_logo"]).exists():
        for i, p in enumerate(doc.paragraphs[:14]):
            if p.text.strip().startswith("Submitted to"):
                doc.paragraphs[i + 1].add_run().add_picture(content["client_logo"], width=Inches(1.6))
                break
    ov = content.get("overview", {})
    for p in _section_paras(doc, "Engagement Overview"):
        t = p.text.strip()
        if t.startswith("This section provides a high-level summary"):
            _set_par(p, ov.get("summary", ""))
        elif t.startswith("<Service high-level description>"):
            _set_par(p, ov.get("service", ""))
        elif t.startswith("<Cost of engagement>"):
            _set_par(p, ov.get("cost", ""))
        elif t.startswith("<Resource location"):
            _set_par(p, ov.get("resources", ""))
    _fill_list(doc, "In Scope", content.get("in_scope", []))
    _fill_list(doc, "Out of Scope", content.get("out_of_scope", []))
    for p in doc.paragraphs:
        if p.style.name == "Heading 1" and p.text.strip() == "Testing Approach" and content.get("approach_heading"):
            _set_par(p, content["approach_heading"])
    _fill_list(doc, "Service Delivery Approach", content.get("approach", []))
    T = doc.tables
    _fill_table(T[0], [[x["phase"], x["activities"], x["deliverables"]] for x in content.get("phases", [])])
    ms = content.get("milestones", {})
    last = max((m for r in ms.get("rows", []) for m in r.get("months", [])), default=0)
    _widen(T[1], last + 1)                       # the template shows five months; a longer plan gets its own columns
    n_months = len(T[1].rows[0].cells) - 1
    _fill_table(T[1], [[r["phase"]] + [""] * n_months for r in ms.get("rows", [])])
    bar = "595959"                                # the template's own bar colour, read from it where present
    for tc in T[1]._tbl.iter(qn("w:shd")):
        if (tc.get(qn("w:fill")) or "").upper() not in ("000000", "FFFFFF", "AUTO", ""):
            bar = tc.get(qn("w:fill"))
            break
    for row, r in zip(list(T[1].rows)[1:], ms.get("rows", [])):
        for m in range(n_months):
            _shade(row.cells[m + 1], bar if (m + 1) in r.get("months", []) else None)
    _fill_table(T[2], [[str(i + 1), x["role"], x["responsibilities"]] for i, x in enumerate(content.get("team", []))])
    if client_view:
        ncol = len(T[3].rows[0].cells) - 1
        load = []
        for ln in client_view["lines"]:
            months = ln.get("months_detail") or []
            load.append([f"{ln.get('custom_name') or ln['role']} ({ln['location']})"] + [f"{months[i]:g}" if i < len(months) else "" for i in range(ncol)])
        tail = _fill_table(T[3], load, keep_tail=1)
        if tail:
            for i in range(ncol):
                tot = sum((ln.get("months_detail") or [0] * 24)[i] for ln in client_view["lines"])
                _set_cell(tail[0].cells[i + 1], f"{tot:g}")
    if not client_view and content.get("loading"):        # a plan priced by phase: the loading comes with the content
        ncol = len(T[3].rows[0].cells) - 1
        rows = [[f"{r['role']} ({r.get('location', 'Offshore')})"] + [f"{r['months'][i]:g}" if i < len(r["months"]) and r["months"][i] else "" for i in range(ncol)]
                for r in content["loading"]]
        tail = _fill_table(T[3], rows, keep_tail=1)
        if tail:
            for i in range(ncol):
                tot = sum(r["months"][i] for r in content["loading"] if i < len(r["months"]))
                _set_cell(tail[0].cells[i + 1], f"{tot:g}" if tot else "")
    if content.get("escalation_text"):
        _fill_list(doc, "Escalation Matrix", content["escalation_text"])
    esc = content.get("escalation") or [{"level": "Level I", "designation": "Project Lead"}, {"level": "Level II", "designation": "Delivery Director"}, {"level": "Level III", "designation": "Business Unit Head"}]
    _fill_table(T[4], [[e.get("level", ""), e.get("name", "To be confirmed"), e.get("designation", ""), e.get("contact", "To be confirmed")] for e in esc])
    model = content.get("commercial_model", "T&M")
    if client_view:
        if model == "T&M":
            rows = []
            for ln in client_view["lines"]:
                fm = sum(ln["fte_months"].values())  # pre-engagement, transition and every contract year
                days = fm * (20 if ln["location"] == "Onshore" else 21)
                total = sum(ln["rev"].values())
                rows.append([ln.get("custom_name") or ln["role"], f"{max(ln.get('months_detail') or [0]):g}", ln["location"], f"${ln['bill_rate_after_discount']:,.2f}", f"{days:,.0f}", _money(total)])
            tail = _fill_table(T[5], rows, keep_tail=1)
            if tail:
                _set_cell(tail[0].cells[0], "Total value of this SOW (before volume discount)")
                _set_cell(tail[0].cells[-1], _money(sum(sum(ln["rev"].values()) for ln in client_view["lines"])))
    if model != "T&M" and content.get("fixed_services"):
        fs = content["fixed_services"]
        tail = _fill_table(T[6], [[s["service"], s.get("location", "Offshore"), s["total"] if isinstance(s["total"], str) else _money(s["total"])] for s in fs],
                           keep_tail=1)
        if tail:
            _set_cell(tail[0].cells[-1], content.get("fixed_total") or _money(sum(s["total"] for s in fs if not isinstance(s["total"], str))))
    if content.get("payment_terms"):
        _fill_list(doc, "Payment Terms", content["payment_terms"])
    if content.get("cost_escalation"):
        _fill_list(doc, "Cost Escalation", content["cost_escalation"])
    if content.get("assumptions"):
        _fill_groups(doc, "Assumptions", content["assumptions"])
    if content.get("dependencies"):
        _fill_list(doc, "Dependencies", content["dependencies"])
    if content.get("extra_sections"):
        _add_sections(doc, "Commercial and Financial Aspects", content["extra_sections"])
    _drop_rate_card(doc)
    if content.get("platform_clause", "omit") == "omit":
        ps = doc.paragraphs
        for i, p in enumerate(ps):
            if p.text.strip().startswith("QualiZeal Proprietary Assets"):
                for q in ps[i:i + 4]:
                    if q.style.name == "List Paragraph" or q is p:
                        _delete(q)
                break
    for p in list(doc.paragraphs):
        t = p.text.strip()
        if GUIDE.match(t) or t in ("< / >",) or any(t.startswith(x) for x in DROP_LINES) or t.startswith("This section should outline") \
                or t.startswith("It should provide a list of the team") or t.startswith("This section may also include information about the team") \
                or t.startswith("The Team Composition section should also") or t.startswith("Based on the duration of the testing phase") \
                or t == "The below table provides the cost of the engagement in a Fixed Cost model" and model == "T&M" \
                or t == "The below table provides the cost of the engagement for the Time and Material (T&M) model" and model != "T&M":
            _delete(p)
    drop = T[6] if model == "T&M" else T[5]
    drop._tbl.getparent().remove(drop._tbl)
    from docx.enum.text import WD_COLOR_INDEX
    for par in doc.paragraphs + [p for t in doc.tables for r in t.rows for c in r.cells for p in c.paragraphs]:
        for run in par.runs:
            if run.font.highlight_color not in (None, WD_COLOR_INDEX.AUTO):
                run.font.highlight_color = None
    for hl in list(doc.element.body.iter(qn("w:highlight"))):
        hl.getparent().remove(hl)
    for t in (T[1], T[3], T[4], T[5] if model == "T&M" else T[6]):
        _keep_together(t)
    _keep_headings_with_text(doc)
    _rewrite_toc(doc, content.get("toc_pages"))
    st = doc.settings.element
    if st.find(qn("w:updateFields")) is None:
        uf = OxmlElement("w:updateFields"); uf.set(qn("w:val"), "true"); _place(st, uf)
    out = Path(out)
    doc.save(str(out))
    return out
