"""SOW prep: read the inputs on this machine, say what is there and what is missing, and nothing else.

    python prep.py --work W [--knowledge DIR] FILE...     first run: register and read the files
    python prep.py --work W                               again, after answers.json changed
    python prep.py --work W --find "regex"                print only the matching lines of the sources

The sources are read here, by code, into W/text/ (one text file per source; a deck is also kept shape by shape
in W/slides.json, so a timeline's bars can be read). Claude reads this report and, when it needs more, only the
lines --find returns: never whole files. A pricing workbook is read for one purpose, the client-voice check: its
figures that do not already appear in the proposal or the deck are kept in W/internal/forbidden.json and never
go anywhere else.

The report ends READY, or NOT READY with everything to ask in one message. Exit code 0 when ready, 2 when not.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUNDLED_TEMPLATE = HERE.parent / "assets" / "QZ_SOW_Template.docx"
IMAGES = {".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp", ".emf", ".wmf"}
MONEY = re.compile(r"(?:US\s?)?\$\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:k|K|M|million))?(?:\s*(?:per|/|a)\s*(?:month|year|annum|week|hour|hr))?")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"\+?\d[\d ()-]{8,}\d")
ROLE = re.compile(r"\b(delivery (?:head|manager|director)|client partner|account (?:manager|director|executive)|(?:bu|business unit) head|"
                  r"engagement manager|program(?:me)? manager|project manager|practice head|vp\b|vice president)", re.I)
LABEL = re.compile(r"\b(phase\s*\d+|phase\s+(?:i{1,3}|iv)\b|managed\s+(?:operations|services)|run|operations|support|maintenance|hypercare|total)\b", re.I)
SAME = {"managed operations": "run (managed operations)", "managed services": "run (managed operations)", "run": "run (managed operations)",
        "operations": "run (managed operations)", "support": "run (managed operations)", "maintenance": "run (managed operations)"}


def _unit(text: str) -> str:
    if re.search(r"per\s+month|/\s*month|monthly|a month", text, re.I):
        return " a month"
    if re.search(r"per\s+(?:year|annum)|/\s*(?:year|annum)|annual|yearly|a year", text, re.I):
        return " a year"
    return ""


# ---------------------------------------------------------------- reading
def _docx_text(path: Path) -> tuple[str, dict]:
    from docx import Document
    from docx.oxml.ns import qn
    d = Document(str(path))
    lines, n_tables = [], 0
    for el in d.element.body:
        if el.tag == qn("w:p"):
            t = "".join(x.text or "" for x in el.iter(qn("w:t"))).strip()
            if not t:
                continue
            st = el.find(qn("w:pPr") + "/" + qn("w:pStyle"))
            sid = st.get(qn("w:val")) if st is not None else ""
            lines.append(("# " if sid.lower().startswith(("heading", "title")) else "") + t)
        elif el.tag == qn("w:tbl"):
            n_tables += 1
            for tr in el.iter(qn("w:tr")):
                cells = []
                for tc in tr.iter(qn("w:tc")):
                    c = " ".join("".join(x.text or "" for x in p.iter(qn("w:t"))) for p in tc.iter(qn("w:p"))).strip()
                    if c and (not cells or cells[-1] != c):
                        cells.append(c)
                if cells:
                    lines.append("| " + " | ".join(cells) + " |")
    full = "\n".join(lines)
    return full, {"tables": n_tables, "template": bool(re.search(r"Statement of Work", full, re.I) and re.search(r"<Client|ddmmyyyy", full)),
                  "sow": bool(re.search(r"Statement of Work", full[:3000], re.I))}


def _pptx_text(path: Path) -> tuple[str, list]:
    from pptx import Presentation
    from pptx.util import Emu
    prs = Presentation(str(path))
    lines, slides = [], []

    def walk(shapes, out):
        for sh in shapes:
            if sh.shape_type == 6 and hasattr(sh, "shapes"):          # a group
                walk(sh.shapes, out)
                continue
            text = ""
            if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
                text = sh.text_frame.text.strip()
            fill = None
            try:
                if sh.fill.type == 1:
                    fill = str(sh.fill.fore_color.rgb)
            except Exception:
                pass
            rec = {"text": text, "x": round(Emu(sh.left or 0).inches, 2), "y": round(Emu(sh.top or 0).inches, 2),
                   "w": round(Emu(sh.width or 0).inches, 2), "h": round(Emu(sh.height or 0).inches, 2)}
            if fill:
                rec["fill"] = fill
            if getattr(sh, "has_table", False) and sh.has_table:
                rec["table"] = [[c.text.strip() for c in r.cells] for r in sh.table.rows]
            if text or fill or rec.get("table"):
                out.append(rec)
    for i, s in enumerate(prs.slides, 1):
        shapes = []
        walk(s.shapes, shapes)
        shapes.sort(key=lambda r: (r["y"], r["x"]))
        slides.append({"slide": i, "shapes": shapes})
        lines.append(f"=== slide {i} ===")
        for r in shapes:
            if r.get("table"):
                lines += ["| " + " | ".join(row) + " |" for row in r["table"]]
            elif r["text"]:
                lines.append(r["text"].replace("\n", " / "))
        if s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip():
            lines.append("[notes] " + s.notes_slide.notes_text_frame.text.strip().replace("\n", " / "))
    return "\n".join(lines), slides


def _pdf_text(path: Path) -> tuple[str, int]:
    if shutil.which("pdftotext"):
        out = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, timeout=120).stdout
        return out, out.count("\f") or 1
    from pypdf import PdfReader
    r = PdfReader(str(path))
    return "\n\f".join((p.extract_text() or "") for p in r.pages), len(r.pages)


def _workbook_numbers(path: Path) -> set[str]:
    """Integer figures of 100 or more in a pricing workbook, read without running its macros."""
    import openpyxl
    import warnings
    nums = set()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(str(path), data_only=True, read_only=True, keep_vba=False)
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                for v in row:
                    if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) >= 100 and float(v).is_integer():
                        nums.add(f"{int(v):,}")
        wb.close()
    return nums


def _slug(p: Path) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", p.stem).strip("-")[:60] or "file"


def read_inputs(files: list[Path], work: Path, source: str = "input") -> list[dict]:
    """Classify and read each file; return its record. Large files stay on disk; only sizes come back."""
    recs = []
    for f in files:
        suf = f.suffix.lower()
        rec = {"path": str(f), "name": f.name, "from": source}
        try:
            if suf == ".docx":
                text, meta = _docx_text(f)
                rec["kind"] = "template" if meta["template"] else ("past-sow" if meta["sow"] else "proposal")
            elif suf == ".pptx":
                text, slides = _pptx_text(f)
                rec["kind"], rec["slides"] = "deck", len(slides)
                (work / "slides").mkdir(exist_ok=True)
                (work / "slides" / f"{_slug(f)}.json").write_text(json.dumps(slides, indent=1), encoding="utf-8")
            elif suf == ".pdf":
                text, pages = _pdf_text(f)
                dense = len(text) / max(pages, 1)
                rec["kind"] = "deck" if pages >= 8 and dense < 1500 else ("past-sow" if re.search(r"Statement of Work", text[:3000], re.I) else "proposal")
                rec["pages"] = pages
            elif suf in (".xlsx", ".xlsm"):
                rec["kind"], text = "pricing", ""
                rec["_numbers"] = sorted(_workbook_numbers(f))
            elif suf in IMAGES:
                rec["kind"], text = "logo", ""
            elif suf in (".md", ".txt", ".json", ".yaml", ".yml"):
                text = f.read_text(encoding="utf-8", errors="replace")
                rec["kind"] = "standards" if re.search(r"standard", f.name, re.I) or "## Standard values" in text else "notes"
            else:
                rec["kind"], text = "other", ""
        except Exception as e:                                             # a broken file is reported, not fatal
            rec["kind"], text, rec["error"] = "unreadable", "", f"{type(e).__name__}: {e}"[:160]
        if text:
            (work / "text").mkdir(exist_ok=True)
            out = work / "text" / f"{source}-{_slug(f)}.txt"
            out.write_text(text, encoding="utf-8")
            rec["text"], rec["chars"] = str(out), len(text)
        recs.append(rec)
    return recs


# ---------------------------------------------------------------- facts
def _lines(recs, kinds=("proposal", "deck", "past-sow")):
    for r in recs:
        if r.get("kind") in kinds and r.get("text"):
            slide = None
            for ln in Path(r["text"]).read_text(encoding="utf-8").splitlines():
                m = re.match(r"=== slide (\d+) ===", ln)
                if m:
                    slide = int(m.group(1))
                    continue
                if ln.strip():
                    yield r, (f"s.{slide}" if slide else ""), ln.strip()


def _where(r, loc):
    return f"{r['name']}{' ' + loc if loc else ''}"


def standards_values(recs) -> dict:
    vals, people, clients = {}, [], []
    for r in recs:
        if r.get("kind") != "standards" or not r.get("text"):
            continue
        sect = ""
        for ln in Path(r["text"]).read_text(encoding="utf-8").splitlines():
            if ln.startswith("## "):
                sect = ln[3:].strip().lower()
                continue
            m = re.match(r"\s*-\s*([a-z_]+)\s*:\s*(.+?)\s*$", ln)
            if m and "standard values" in sect and "<" not in m.group(2):
                vals[m.group(1)] = m.group(2)
            if ln.strip().startswith("|") and "---" not in ln:
                cells = [c.strip() for c in ln.strip().strip("|").split("|")]
                if len(cells) < 2 or cells[0].startswith("<") or cells[0].lower() in ("name", "client legal name"):
                    continue
                if "people" in sect:
                    people.append({"name": cells[0], "role": cells[1], "contact": " / ".join(c for c in cells[2:] if c and not c.startswith("<"))})
                elif "client" in sect and not cells[1].startswith("<"):
                    clients.append({"name": cells[0], "msa_date": cells[1], "from": r["name"]})
    return {"values": vals, "people": people, "clients": clients}


def find_facts(recs, answers) -> dict:
    facts = {}
    # client: "To: X ("Y")", "Prepared for X", or a defined name 'X ("Y")'; never QualiZeal itself
    if answers.get("client"):
        facts["client"] = {"value": answers["client"], "from": "answers"}
    else:
        pats = (re.compile(r"^(?:to|prepared for|submitted to|presented to|proposal for|client)\s*:\s*([A-Z][\w&.,' -]{2,60}?)\s*(?:\(|$)", re.I),
                re.compile(r"(?:prepared for|submitted to|presented to)\s+([A-Z][\w&.,' -]{2,60}?)(?:\s*\(|[.,;]|$)"),
                re.compile(r"\b([A-Z][\w&.' -]{2,60}?)\s*\(\s*[\u201c\"]([A-Z][^\u201d\"]{1,20})[\u201d\"]\s*\)"))
        for pat in pats:
            hit = None
            for r, loc, ln in _lines(recs, ("proposal", "deck")):
                m = pat.search(ln)
                if m and not re.search(r"qualizeal|request for|proposal", m.group(1), re.I):
                    name = m.group(1).strip(" ,-")
                    if not re.search(r"\b(?:Inc|Ltd|Corp|Co|LLC|Pvt|S\.A|N\.V)\.$", name):
                        name = name.rstrip(".")
                    hit = (name, r, loc, ln)
                    break
            if hit:
                facts["client"] = {"value": hit[0], "from": _where(hit[1], hit[2]), "line": hit[3][:120], "confirm": True}
                break
    # commercial model
    if answers.get("model"):
        facts["model"] = {"value": answers["model"], "from": "answers"}
    else:
        seen = {}
        for r, loc, ln in _lines(recs, ("proposal", "deck")):
            if re.search(r"\bfixed[- ](?:price|fee|cost|bid)\b|priced at phase level", ln, re.I):
                seen.setdefault("Fixed", (r, loc, ln))
            if re.search(r"time\s*(?:and|&)\s*materials?|\bT&M\b", ln, re.I):
                seen.setdefault("T&M", (r, loc, ln))
        if len(seen) == 1:
            k, (r, loc, ln) = next(iter(seen.items()))
            facts["model"] = {"value": k, "from": _where(r, loc), "line": ln[:120]}
        elif len(seen) > 1:
            facts["model"] = {"value": None, "both": {k: _where(r, loc) for k, (r, loc, _) in seen.items()}}
    # money: every figure with its labels, per source; on a slide a figure is read with the shapes around it
    money = []
    for r, loc, ln in _lines(recs, ("proposal",)):
        for m in MONEY.finditer(ln):
            money.append({"amount": m.group(0).strip(), "labels": sorted({x.lower() for x in LABEL.findall(ln)}), "from": _where(r, loc),
                          "line": ln[:140], "src": r["name"]})
    for r in recs:
        if r.get("kind") != "deck" or not r.get("text"):
            continue
        sj = Path(r["text"]).parent.parent / "slides" / f"{_slug(Path(r['path']))}.json"
        if not sj.exists():                                    # a deck given as a PDF: read it line by line
            for rr, loc, ln in _lines([r], ("deck",)):
                for m in MONEY.finditer(ln):
                    money.append({"amount": m.group(0).strip(), "labels": sorted({x.lower() for x in LABEL.findall(ln)}),
                                  "from": _where(rr, loc), "line": ln[:140], "src": r["name"]})
            continue
        for sl in json.loads(sj.read_text(encoding="utf-8")):
            shapes = [x for x in sl["shapes"] if x.get("text")]
            for sh in shapes:
                for m in MONEY.finditer(sh["text"]):
                    near = [o["text"].replace("\n", " ")[:60] for o in shapes if o is not sh and len(o["text"]) <= 80
                            and abs(o["y"] - sh["y"]) <= 0.9 and o["x"] < sh["x"] + sh["w"] + 0.6 and o["x"] + o["w"] > sh["x"] - 0.6]
                    ctx = " · ".join(near[:4])
                    money.append({"amount": m.group(0).strip(), "labels": sorted({x.lower() for x in LABEL.findall(sh["text"] + " " + ctx)}),
                                  "from": f"{r['name']} s.{sl['slide']}", "line": (sh["text"].replace("\n", " ")[:70] + (f"  [{ctx}]" if ctx else ""))[:140],
                                  "src": r["name"]})
    facts["money"] = money
    # conflicts: one label, different amounts, in different sources
    by = {}
    for x in money:
        for lab in x["labels"]:
            if lab == "total":
                continue
            key = re.sub(r"\s+", " ", lab)
            key = SAME.get(key, key)
            amt = re.sub(r"\$\s+", "$", x["amount"])
            if not _unit(amt):
                amt += _unit(x["line"])
            by.setdefault(key, {}).setdefault(x["src"], set()).add(amt)
    conflicts = []
    for lab, srcs in by.items():
        if len(srcs) > 1:
            sets = list(srcs.values())
            bare = [{re.sub(r"[^\d.,]", "", re.sub(r"\s(?:a|per)\s.*$", "", v)) for v in st} for st in sets]
            if not any(set.intersection(a, b) for i, a in enumerate(bare) for b in bare[i + 1:]):
                cid = re.sub(r"[^a-z0-9]+", "-", lab).strip("-")
                if cid not in answers.get("decisions", {}):
                    conflicts.append({"id": cid, "label": lab, "values": {s: sorted(v) for s, v in srcs.items()}})
    facts["conflicts"] = conflicts
    # people with roles (escalation candidates) and their contacts, from the sources and the standards
    people = []
    for r, loc, ln in _lines(recs, ("proposal", "deck")):
        if ROLE.search(ln) and re.search(r"[A-Z][a-z]+ [A-Z][a-z]+", ln):
            people.append({"line": ln[:160], "from": _where(r, loc), "emails": EMAIL.findall(ln), "phones": PHONE.findall(ln)})
    facts["people_lines"] = people[:12]
    # MSA
    if answers.get("msa_date"):
        facts["msa_date"] = {"value": answers["msa_date"], "from": "answers"}
    else:
        for r, loc, ln in _lines(recs, ("proposal", "deck", "past-sow")):
            m = re.search(r"(?:Master Services Agreement|\bMSA\b)[^.]{0,80}?(\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})", ln)
            if m:
                facts["msa_date"] = {"value": m.group(1), "from": _where(r, loc), "line": ln[:120], "confirm": True}
                break
    return facts


# ---------------------------------------------------------------- readiness
def readiness(recs, facts, answers, std) -> tuple[list, list, list]:
    """(checklist rows, questions to ask, what Claude fills in itself first). A row: (ok, item, detail)."""
    rows, ask, todo = [], [], []
    kinds = {}
    for r in recs:
        kinds.setdefault(r["kind"], []).append(r)
    for r in kinds.get("unreadable", []):
        rows.append((False, "file", f"{r['name']}: could not be read ({r['error']})"))
        ask.append(f"{r['name']} could not be read. Please send it again, or as a .docx, .pptx or .pdf.")
    prop, deck = kinds.get("proposal", []), kinds.get("deck", [])
    rows.append((bool(prop), "proposal", ", ".join(r["name"] for r in prop) or "no RFP response or proposal document"))
    rows.append((bool(deck), "deck", ", ".join(f"{r['name']} ({r.get('slides') or r.get('pages')} slides)" for r in deck) or "no proposal or defence deck"))
    if not prop and not answers.get("only_one_source"):
        ask.append("The RFP response or proposal document (.docx or .pdf), or say there is only the deck.")
    if not deck and not answers.get("only_one_source"):
        ask.append("The proposal or defence deck (.pptx or .pdf), or say there is only the document.")
    logo = answers.get("logo")
    logos = [r for r in kinds.get("logo", []) if re.search(r"logo|brand", r["name"], re.I)] or kinds.get("logo", [])
    if logo == "none":
        rows.append((True, "logo", "none: the cover shows the client's name (the person said so)"))
    elif logo and Path(logo).exists():
        rows.append((True, "logo", Path(logo).name))
    elif len(logos) == 1:
        answers["logo"] = logos[0]["path"]
        rows.append((True, "logo", logos[0]["name"]))
    else:
        rows.append((False, "logo", "several images: which one is the client's logo?" if logos else "no client logo"))
        ask.append("The client's own logo (PNG or SVG). It is never drawn or made up; or say 'no logo'." if not logos else
                   f"Which image is the client's logo: {', '.join(r['name'] for r in logos)}?")
    tpl = answers.get("template") or next((r["path"] for r in kinds.get("template", [])), None)
    rows.append((True, "template", Path(tpl).name if tpl else f"bundled {BUNDLED_TEMPLATE.name}"))
    if kinds.get("pricing"):
        rows.append((True, "pricing", ", ".join(r["name"] for r in kinds["pricing"]) + " (internal: only checks that no internal figure reaches the SOW)"))
    c = facts.get("client")
    if c and c.get("value"):
        rows.append((True, "client", f"{c['value']}  [{c['from']}]" + ("  (confirm the legal name)" if c.get("confirm") else "")))
    else:
        rows.append((False, "client", "not found"))
        ask.append("The client's legal name as it should appear in the SOW.")
    m = facts.get("model")
    if m and m.get("value"):
        rows.append((True, "model", f"{m['value']}  [{m['from']}]"))
    else:
        rows.append((False, "model", "both fixed and T&M wording found" if m else "not found"))
        ask.append("Fixed price or time and materials (T&M)?")
    if not facts["money"]:
        rows.append((False, "price", "no figure in the sources"))
        ask.append("The price: the fee per phase or role, as agreed for the client (rates of priced roles only).")
    else:
        rows.append((True, "price", f"{len(facts['money'])} figures found"))
    md = facts.get("msa_date")
    cname = (facts.get("client") or {}).get("value") or ""
    if not md and cname:                              # the team's standards file lists clients with their MSA dates
        key = re.sub(r"[^a-z0-9]", "", cname.lower())
        hit = next((c for c in std.get("clients", []) if key and re.sub(r"[^a-z0-9]", "", c["name"].lower()) in (key, key.rstrip("inc"))
                    or (key and key.startswith(re.sub(r"[^a-z0-9]", "", c["name"].lower())))), None)
        if hit:
            md = {"value": hit["msa_date"], "from": hit["from"]}
            answers.setdefault("msa_date", hit["msa_date"])
    if md:
        rows.append((True, "msa_date", f"{md['value']}  [{md['from']}]"))
    else:
        rows.append((False, "msa_date", "not found"))
        ask.append("The MSA date with the client, or 'no MSA yet'.")
    esc = answers.get("escalation") or []
    if esc:
        gaps = [e.get("name", "?") for e in esc if not e.get("contact")]
        rows.append((not gaps, "escalation", f"{len(esc)} levels" + (f"; no contact for {', '.join(gaps)}" if gaps else "")))
        if gaps:
            ask.append(f"E-mail and phone for {', '.join(gaps)} (or say 'to be confirmed').")
    else:
        rows.append((False, "escalation", "not in answers.json yet"))
        if facts["people_lines"] or std["people"]:
            todo.append("escalation: answers.json from people.txt and the team's knowledge; prep then asks only for missing contacts.")
        else:
            ask.append("Who is on the escalation path (Level I, II, III): name, role, e-mail and phone.")
    if std["values"] or answers.get("standards"):
        rows.append((True, "standards", "the team's standards file" if std["values"] else f"answers: {answers['standards']}"))
    else:
        rows.append((False, "standards", "no standards file in the inputs or the knowledge"))
        ask.append("Use the template's standard terms (Net 30; 3% onsite, 5% offshore yearly; 8 or 8.5 hours a day; 2 weeks to onboard), or yours?")
    for cf in facts["conflicts"]:
        vals = ", ".join(f"{' or '.join(v)} in {s}" for s, v in cf["values"].items())
        rows.append((False, "conflict", f"{cf['label']}: {vals}"))
        ask.append(f"{cf['label'].capitalize()}: {vals}. Which goes in the SOW?")
    return rows, ask, todo


# ---------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="SOW prep: read the inputs, report what is ready and what is missing.")
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--knowledge", type=Path, help="a shared folder to look in first (read only)")
    ap.add_argument("--find", help="print only the source lines matching this regex")
    a = ap.parse_args(argv)
    work = a.work
    work.mkdir(parents=True, exist_ok=True)
    state_f, ans_f = work / "inputs.json", work / "answers.json"
    if a.find:
        rx = re.compile(a.find, re.I)
        n = 0
        for t in sorted((work / "text").glob("*.txt")):
            lines = t.read_text(encoding="utf-8").splitlines()
            slide = ""
            for i, ln in enumerate(lines):
                m = re.match(r"=== slide (\d+) ===", ln)
                if m:
                    slide = f" s.{m.group(1)}"
                if rx.search(ln):
                    print(f"{t.stem}{slide} L{i + 1}: {ln.strip()[:220]}")
                    n += 1
                    if n >= 60:
                        print("… more: narrow the pattern")
                        return 0
        if not n:
            print("no match")
        return 0
    state = json.loads(state_f.read_text(encoding="utf-8")) if state_f.exists() else {"records": []}
    known = {r["path"] for r in state["records"]}
    new = [f.resolve() for f in a.files if f.exists() and str(f.resolve()) not in known]
    missing_paths = [str(f) for f in a.files if not f.exists()]
    if new:
        state["records"] += read_inputs([f for f in new if f.is_file()], work)
    if a.knowledge and a.knowledge.is_dir():
        files = [p for p in a.knowledge.rglob("*") if p.is_file() and p.suffix.lower() in {".docx", ".md", ".txt", ".json", ".yaml", ".yml"}]
        fresh = [p for p in files if str(p.resolve()) not in known][:40]
        recs = read_inputs(fresh, work, source="knowledge")
        state["records"] += [r for r in recs if r["kind"] in ("template", "past-sow", "standards")]
    recs = state["records"]
    # the pricing workbook's figures that the client has not already seen become the voice check's forbidden list
    shown = set()
    for r, _, ln in _lines(recs, ("proposal", "deck")):
        shown |= {re.sub(r"[^\d,]", "", x) for x in re.findall(r"\d[\d,]{2,}", ln)}
    (work / "internal").mkdir(exist_ok=True)
    wb_f = work / "internal" / "workbook-figures.json"               # kept between runs; never leaves the work folder
    figures = set(json.loads(wb_f.read_text(encoding="utf-8"))) if wb_f.exists() else set()
    figures |= {n for r in recs for n in r.get("_numbers", [])}
    wb_f.write_text(json.dumps(sorted(figures)), encoding="utf-8")
    forbidden = sorted(figures - shown)
    (work / "internal" / "forbidden.json").write_text(json.dumps(forbidden), encoding="utf-8")
    for r in recs:
        r.pop("_numbers", None)
    state_f.write_text(json.dumps(state, indent=1), encoding="utf-8")
    answers = json.loads(ans_f.read_text(encoding="utf-8")) if ans_f.exists() else {}
    std = standards_values(recs)
    facts = find_facts(recs, answers)
    rows, ask, todo = readiness(recs, facts, answers, std)
    if missing_paths:
        rows.insert(0, (False, "file", "not found: " + ", ".join(missing_paths)))
        ask.insert(0, "These files were not found: " + ", ".join(missing_paths))
    ready = all(ok for ok, _, _ in rows)
    (work / "facts.json").write_text(json.dumps({"facts": facts, "standards": std, "ready": ready}, indent=1), encoding="utf-8")
    if answers:
        ans_f.write_text(json.dumps(answers, indent=1), encoding="utf-8")
    # the report: one screen. The full lists go to files that Claude opens only when it needs them.
    money_lines, seen = [], set()
    for x in facts["money"]:
        k = (x["amount"], x["from"])
        if k not in seen:
            seen.add(k)
            money_lines.append(f"{x['amount']:<20} {x['from']:<30} {x['line']}")
    (work / "money.txt").write_text("\n".join(money_lines) + "\n", encoding="utf-8")
    people = [f"{p['from']:<30} {p['line']}" for p in facts["people_lines"]] + \
             [f"standards file                 {p['name']} · {p['role']} · {p['contact'] or 'no contact'}" for p in std["people"]]
    (work / "people.txt").write_text("\n".join(people) + "\n", encoding="utf-8")
    print(f"SOW prep · {'READY' if ready else 'NOT READY'}")
    for ok, item, detail in rows:
        print(f"  {'✓' if ok else '✗'} {item:<10} {detail}")
    print(f"Found: {len(money_lines)} figures ({work / 'money.txt'}), {len(people)} people with a role ({work / 'people.txt'})")
    print(f"Sources read into {work / 'text'} ({sum(r.get('chars', 0) for r in recs):,} characters); search them with --find.")
    if todo:
        print("Fill in yourself first (no question needed):")
        for t in todo:
            print(f"  - {t}")
    if ask:
        print("Ask in one message:")
        for i, q in enumerate(ask, 1):
            print(f"  {i}. {q}")
    return 0 if ready else 2


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):              # a Windows pipe is cp1252 under -I; the report has ✓, · and quotes
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
