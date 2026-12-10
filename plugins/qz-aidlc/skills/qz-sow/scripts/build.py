"""SOW build: one command from content.json to a checked Word file.

    python build.py --work W [--content W/content.json] [--template T.docx] [--name FILE]

Builds the SOW on the template, sets the contents list's page numbers from a rendered copy (when LibreOffice is
there), and checks it: Word's schema order, every "section N" reference, template leftovers, the client's name
run into the next word, mixed US and UK spelling, and the client-voice check (no rate card, cost, pay, margin,
secret, or a figure from the pricing workbook that the client has not seen). Then the legal screen (legal.py)
runs on the result: while a RED item is open the SOW is not ready to send, and only a named person decides one.
When the work includes AI, no RED is open and the team's positions allow it, a one-line "reviewed against" note goes
into the Work Compliance assumptions. Writes W/out/<name>.docx and .pdf, W/out/preview-N.jpg (four pages each) to
look at once, and W/legal/legal-review.md. Exit code 1 when a check fails (fix content.json and build again, never
the .docx by hand), 2 when built but a RED legal item is open.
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
sys.path.insert(0, str(HERE))
import legal  # noqa: E402
import sow  # noqa: E402
import voice  # noqa: E402

BUNDLED_TEMPLATE = HERE.parent / "assets" / "QZ_SOW_Template.docx"
CLAIM_LINE = ("Before signature, QualiZeal reviewed this engagement against applicable AI laws, including the European Union "
              "Artificial Intelligence Act (EU AI Act), and against recognized AI standards: the National Institute of Standards and "
              "Technology (NIST) AI Risk Management Framework and ISO/IEC 42001. This review is not a certification.")
NEXT_AI = ("{more}AI capabilities can be taken up as a next project, under a separate SOW sized to {client}'s budget and "
           "requirements.")
UK_US = [("licence", "license"), ("organis", "organiz"), ("authoris", "authoriz"), ("prioritis", "prioritiz"), ("minimis", "minimiz"),
         ("optimis", "optimiz"), ("fulfilment", "fulfillment"), ("artefact", "artifact"), ("behaviour", "behavior"), ("catalogue", "catalog"),
         ("utilis", "utiliz"), ("recognis", "recogniz"), ("summaris", "summariz"), ("centre", "center"), ("programme", "program")]


def _render(docx: Path) -> list[str] | None:
    """The text of each page of a PDF rendered from `docx`, or None where LibreOffice or pdftotext is missing."""
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office or not shutil.which("pdftotext"):
        return None
    subprocess.run([office, "--headless", "--convert-to", "pdf", "--outdir", str(docx.parent), str(docx)],
                   check=True, capture_output=True, timeout=240)
    pdf = docx.with_suffix(".pdf")
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, timeout=120).stdout
    return text.split("\f")


def _png_logo(path: Path, work: Path) -> Path | None:
    if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif"):
        return path
    out = work / "logo.png"
    if path.suffix.lower() == ".svg":
        for cmd in (["rsvg-convert", "-w", "600", "-o", str(out), str(path)], ["inkscape", str(path), "--export-filename", str(out), "-w", "600"],
                    ["magick", str(path), str(out)], ["convert", str(path), str(out)]):
            if shutil.which(cmd[0]):
                subprocess.run(cmd, capture_output=True, timeout=60)
                if out.exists():
                    return out
        try:
            import cairosvg
            cairosvg.svg2png(url=str(path), write_to=str(out), output_width=600)
            return out
        except Exception:
            return None
    return None


def checks(docx: Path, content: dict, forbidden: set[str]) -> tuple[list[str], list[str], list[str]]:
    """(failures, warnings, open items)."""
    fails, warns, open_items = [], [], []
    doc = sow.Document(str(docx))
    W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    for el in list(doc.element.body.iter(f"{W}pPr")) + list(doc.element.body.iter(f"{W}tcPr")) + [doc.settings.element]:
        order = sow._ORDER[el.tag[len(W):]].split()
        seen = [c.tag[len(W):] for c in el if isinstance(c.tag, str) and c.tag.startswith(W) and c.tag[len(W):] in order]
        if seen != sorted(seen, key=order.index):
            fails.append(f"Word schema order in {el.tag[len(W):]}: {seen}")
            break
    heads = {n: t for _, n, t, _ in sow._headings(doc)}
    paras = [p.text for p in doc.paragraphs] + [" | ".join(dict.fromkeys(c.text.replace("\n", " ") for c in r.cells)) for t in doc.tables for r in t.rows]
    text = "\n".join(paras)
    for m in re.finditer(r"\bsections?\s+(\d+(?:\.\d+)*)", text):
        if m.group(1) not in heads:
            fails.append(f"'section {m.group(1)}' points to no heading")
    client = content.get("client", "")
    if client and re.search(re.escape(client) + r"[a-z]", text):
        fails.append(f"the client's name runs into the next word: {re.search(re.escape(client) + r'[a-z]+', text).group(0)}")
    for t in heads.values():
        if re.search(r"\btesting approach\b", t, re.I) and content.get("approach_heading"):
            fails.append(f"heading still the template's: {t}")
    low = text.lower()
    uk = [a for a, b in UK_US if a in low]
    us = [b for a, b in UK_US if b in low]
    if uk and us:
        warns.append(f"mixed spelling: UK {', '.join(uk[:4])} and US {', '.join(us[:4])}; the template is US English")
    for f in voice.check(docx, forbidden_numbers=forbidden):
        (fails if f["severity"] == "FAIL" else warns).append(f"{f['where']}: '{f['text']}' {f['why']}")
    for p in paras:
        for m in re.finditer(r"\[[^\]]{3,60}\]|\b[Tt]o be confirmed\b", p):
            open_items.append(f"{m.group(0)} — {p.strip()[:80]}")
    return fails, warns, list(dict.fromkeys(open_items))


def claim_line(content: dict, line: str) -> bool:
    """Add the 'reviewed against' line to the Work Compliance assumptions; False where the content has no assumptions."""
    groups = content.get("assumptions")
    if not groups:
        return False
    g = next((x for x in groups if re.search(r"work compliance", x.get("title", ""), re.I)), None)
    if g is None:
        groups.append({"title": "Work Compliance:", "items": [line]})
    elif line not in g["items"]:
        g["items"].append(line)
    return True


def next_ai(content: dict, line: str) -> bool:
    """Add the one sentence on AI as the next project to Out of Scope (2.2); False if it is already there."""
    items = content.setdefault("out_of_scope", [])
    if line in items:
        return False
    items.append(line)
    return True


def preview(pdf: Path, out_dir: Path) -> list[Path]:
    if not shutil.which("pdftoppm"):
        return []
    try:
        from PIL import Image
    except ImportError:
        return []
    for old in out_dir.glob("pg-*.jpg"):
        old.unlink()
    subprocess.run(["pdftoppm", "-jpeg", "-r", "60", str(pdf), str(out_dir / "pg")], capture_output=True, timeout=120)
    pages = sorted(out_dir.glob("pg-*.jpg"))
    sheets = []
    for k in range(0, len(pages), 4):
        ims = [Image.open(p) for p in pages[k:k + 4]]
        w, h = ims[0].size
        sheet = Image.new("RGB", (w * len(ims), h), "white")
        for i, im in enumerate(ims):
            sheet.paste(im, (i * w, 0))
        dst = out_dir / f"preview-{k // 4 + 1}.jpg"
        sheet.save(dst, quality=80)
        sheets.append(dst)
    for p in pages:
        p.unlink()
    return sheets


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build the SOW from content.json and check it.")
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--content", type=Path)
    ap.add_argument("--template", type=Path)
    ap.add_argument("--name", help="output file name, without the extension")
    ap.add_argument("--no-render", action="store_true", help="skip the PDF, page numbers and previews (Word sets the page numbers)")
    a = ap.parse_args(argv)
    work = a.work
    facts = json.loads((work / "facts.json").read_text(encoding="utf-8")) if (work / "facts.json").exists() else {}
    if not facts.get("ready"):
        print("Not built: prep has not said READY. Run prep.py, ask for what it lists, then build.")
        return 1
    content_f = a.content or work / "content.json"
    if not content_f.exists():
        print(f"Not built: no {content_f.name} yet. Write it from the sources once prep says READY.")
        return 1
    content = json.loads(content_f.read_text(encoding="utf-8"))
    answers = json.loads((work / "answers.json").read_text(encoding="utf-8")) if (work / "answers.json").exists() else {}
    state = json.loads((work / "inputs.json").read_text(encoding="utf-8")) if (work / "inputs.json").exists() else {"records": []}
    tpl = a.template or (Path(answers["template"]) if answers.get("template") else None) or \
        next((Path(r["path"]) for r in state["records"] if r.get("kind") == "template"), None) or BUNDLED_TEMPLATE
    logo = content.get("client_logo") or (answers.get("logo") if answers.get("logo") not in (None, "none") else None)
    if logo:
        png = _png_logo(Path(logo), work)
        if png is None:
            print(f"Not built: the logo {Path(logo).name} could not be read as an image here. Ask for a PNG of the same logo.")
            return 1
        content["client_logo"] = str(png)
    forbidden = set(json.loads((work / "internal" / "forbidden.json").read_text(encoding="utf-8"))) if (work / "internal" / "forbidden.json").exists() else set()
    client_part = re.sub(r"[^A-Za-z0-9]+", "_", content.get("client", "Client")).strip("_")
    name = a.name or f"{client_part}_SOW_{re.sub(r'[^A-Za-z0-9._-]+', '_', content.get('sow_number', 'v1.0'))}"
    out_dir = work / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    docx = out_dir / f"{name}.docx"
    sow.build(tpl, content, None, docx)
    std = legal.standards_text(work, None)
    pre = legal.apply(legal.screen(docx, "sow", std), legal.decisions(legal.legal_dir(work, docx)))
    pos = pre["positions"]
    line_note, rebuild, notes = "", False, []
    if pos.get("next_ai_line", "on").lower() != "off":
        short = re.sub(r",?\s+(Inc\.?|LLC|Ltd\.?|Limited|Corp\.?|Corporation|plc|GmbH)$", "", content.get("client", "the client"))
        line = (pos.get("next_ai_text") or NEXT_AI).format(more="Further " if pre["ai"] else "", client=short)
        line = line[0].upper() + line[1:]
        rebuild |= next_ai(content, line)
        notes.append("the next-project line on AI is in Out of Scope")
    if pre["ai"] and pos.get("claim_line", "on").lower() != "off":
        if pre["open_red"]:
            notes.append("the 'reviewed against' line waits until every RED item is decided")
        elif claim_line(content, pos.get("claim_text") or CLAIM_LINE):
            rebuild = True
            notes.append("the 'reviewed against' line is in Work Compliance")
    if rebuild:
        sow.build(tpl, content, None, docx)
    line_note = "; ".join(notes)
    pages = None if a.no_render else _render(docx)
    if pages is not None:
        for _ in range(2):                                   # the second pass settles a page that moved
            content["toc_pages"] = sow.toc_pages_from_text(pages, sow.Document(str(docx)))
            sow.build(tpl, content, None, docx)
            pages = _render(docx)
    fails, warns, open_items = checks(docx, content, forbidden)
    pdf = docx.with_suffix(".pdf")
    sheets = preview(pdf, out_dir) if pdf.exists() else []
    print(f"SOW build · {'FAIL' if fails else 'OK'} · {docx}")
    print(f"  template {tpl.name} · {len(pages) - (1 if pages and not pages[-1].strip() else 0) if pages else '?'} pages · logo {'yes' if logo else 'none'}"
          + ("" if pages is not None else " · no LibreOffice here: Word sets the contents list's page numbers when the file is opened"))
    if not fails:
        print(f"  checks passed: Word schema · section references · template leftovers · client's name · client voice "
              f"(no rate card, cost, margin, secret{' or workbook figure' if forbidden else ''})")
    for f in fails:
        print(f"  FAIL {f}")
    for w in warns[:20]:
        print(f"  WARN {w}")
    if open_items:
        print("Open items (for the team's note):")
        for o in open_items[:20]:
            print(f"  - {o}")
    if sheets:
        print("Look once at: " + ", ".join(str(s) for s in sheets))
    res = legal.run(docx, work, "sow", std)
    print("\n".join(legal.summary(res)))
    if line_note:
        print(f"  {line_note}")
    if fails:
        return 1
    if res["open_red"]:
        print(f"NOT READY TO SEND: {len(res['open_red'])} RED open. Ask the person; a named person decides each one "
              "(legal.py --decide ID --by NAME --said WORDS), or fix the text, then build again.")
        return 2
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):              # a Windows pipe is cp1252 under -I; the report has ✓, · and quotes
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
