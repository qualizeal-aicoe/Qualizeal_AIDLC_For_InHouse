"""The SOW builder for an engagement that is not a testing service: a build-and-run job priced by phase.
Everything here is invented (Kestrel Freight is not a client); the template is the Studio's own."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
sys.path.insert(0, str(ROOT / "lib"))
from qz.bid import sow  # noqa: E402

TEMPLATE = ROOT / "templates" / "QZ_SOW_Template.docx"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
W14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"

CONTENT = {
    "client": "Kestrel Freight",
    "title": "To build and run Kestrel Freight's dispatch assistant",
    "date": "January 5, 2027",
    "sow_number": "05012027_v1.0",
    "msa_date": "[MSA date, to be confirmed]",
    "approach_heading": "Delivery Approach",
    "approach": ["We deliver in two-week sprints.", "Each change passes review and tests.", "Kestrel decides at two gates."],
    "in_scope": ["Discovery of the dispatch process.", "Build of the assistant."],
    "out_of_scope": ["Changes to Kestrel's own systems."],
    "phases": [{"phase": "Phase 1 - Discovery", "activities": "Interviews", "deliverables": "Blueprint"},
               {"phase": "Phase 2 - Build", "activities": "Sprints", "deliverables": "The assistant"}],
    "milestones": {"rows": [{"phase": "Discovery", "months": [1]}, {"phase": "Build", "months": [2, 3, 4, 5]},
                            {"phase": "Go-live", "months": [6]}]},
    "team": [{"role": "Analyst", "responsibilities": "Requirements"}, {"role": "Developer", "responsibilities": "Build"}],
    "loading": [{"role": "Analyst", "location": "Onshore", "months": [0.5]},
                {"role": "Developer", "location": "Offshore", "months": [0, 1, 1, 1, 1, 0.5]}],
    "escalation_text": ["Level I: the Delivery Head is the first contact.", "Level II: then the Client Partner.",
                        "Level III: then the Business Unit Head."],
    "escalation": [{"level": "Level I", "name": "Ann Example", "designation": "Delivery Head"},
                   {"level": "Level II", "name": "Bo Example", "designation": "Client Partner"},
                   {"level": "Level III", "name": "Cy Example", "designation": "Business Unit Head"}],
    "commercial_model": "Fixed",
    "fixed_services": [{"service": "Phase 1", "location": "Offshore", "total": 10000},
                       {"service": "Phase 2", "location": "Offshore", "total": 50000},
                       {"service": "Run", "location": "Offshore", "total": "$2,000 per month"}],
    "fixed_total": "$60,000 plus $2,000 per month",
    "payment_terms": ["Each phase is funded separately.", "Net Payment Terms: 30 days."],
    "assumptions": [{"title": "Access:", "items": ["Kestrel gives timely access."]},
                    {"title": "Licenses:", "items": ["Kestrel buys the licenses."]}],
    "dependencies": ["Network access to the dispatch system."],
    "extra_sections": [
        {"title": "Gates", "into": "Project Milestone", "bullets": ["Gate 1 ends discovery."],
         "table": {"columns": ["Gate", "When"], "rows": [["Gate 1", "Week 4"]]}},
        {"title": "Service Levels", "bullets": ["Support is 8x5."],
         "table": {"columns": ["Priority", "Response"], "rows": [["P1 (Priority 1)", "1 hour"]]}},
        {"title": "Ownership", "bullets": ["Kestrel owns the code."]},
    ],
}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("sow") / "sow.docx"
    sow.build(TEMPLATE, CONTENT, None, out)
    return sow.Document(str(out))


def _text(doc):
    return "\n".join(p.text for p in doc.paragraphs) + "\n" + "\n".join(c.text for t in doc.tables for r in t.rows for c in r.cells)


def test_the_client_name_keeps_its_space_where_the_template_leaves_none(built):
    text = _text(built)
    assert "Kestrel Freight to resolve" in text
    assert not re.search(r"Kestrel Freight[a-z]", text)


def test_escalation_lines_replace_the_templates_and_keep_the_bold_label(built):
    paras = sow._section_paras(built, "Escalation Matrix")
    lines = [p for p in paras if p.text.startswith("Level ")]
    assert [p.text for p in lines] == CONTENT["escalation_text"]
    assert lines[0].runs[0].bold and lines[0].runs[0].text == "Level I:"
    assert "Project Lead" not in _text(built)


def test_milestones_are_bars_over_six_months_not_dots(built):
    t = built.tables[1]
    assert [c.text.strip() for c in t.rows[0].cells][-1] == "M 6"
    assert "●" not in _text(built)

    def filled(cell):
        shd = cell._tc.find(f"{W}tcPr/{W}shd")
        return shd is not None and (shd.get(f"{W}fill") or "").upper() not in ("", "FFFFFF", "AUTO")
    rows = {r.cells[0].text.strip(): [filled(c) for c in r.cells[1:]] for r in list(t.rows)[1:]}
    assert rows["Discovery"] == [True, False, False, False, False, False]
    assert rows["Build"] == [False, True, True, True, True, False]
    assert rows["Go-live"] == [False] * 5 + [True]


def test_loading_from_the_content_totals_each_month(built):
    t = next(t for t in built.tables if [c.text.strip() for c in t.rows[0].cells][:2] == ["Role", "M1"])
    tail = [c.text.strip() for c in t.rows[-1].cells]
    assert tail[1:7] == ["0.5", "1", "1", "1", "1", "0.5"]


def test_fixed_fees_take_a_monthly_line_and_a_written_total(built):
    text = _text(built)
    assert "$2,000 per month" in text and "$60,000 plus $2,000 per month" in text
    assert "$10,000" in text and "$50,000" in text


def test_new_sections_get_headings_and_into_adds_without_one(built):
    heads = [t for _, _, t, _ in sow._headings(built)]
    assert "Service Levels" in heads and "Ownership" in heads
    assert "Gates" not in heads                              # went into Project Milestone
    ms = heads.index("Project Milestone")
    body = built.element.body
    gate_par = next(p for p in body.iter(f"{W}p") if "Gate 1 ends discovery." in "".join(t.text or "" for t in p.iter(f"{W}t")))
    order = [el for el in body if el.tag == f"{W}p"]
    pos = order.index(gate_par)
    titles = [(order.index(p._p), t) for _, _, t, p in sow._headings(built)]
    before = [t for i, t in titles if i < pos]
    assert before[-1] == heads[ms]


def _dups(values):
    return {v for v in values if values.count(v) > 1}


def test_copies_repeat_no_bookmark_or_paragraph_id(built):
    body = built.element.body
    tpl = sow.Document(str(TEMPLATE)).element.body          # the template carries two duplicate link marks itself
    for attr in ("name", "id"):
        made = _dups([b.get(f"{W}{attr}") for b in body.iter(f"{W}bookmarkStart")])
        had = _dups([b.get(f"{W}{attr}") for b in tpl.iter(f"{W}bookmarkStart")])
        assert made <= had
    made = _dups([p.get(f"{W14}paraId") for p in body.iter(f"{W}p") if p.get(f"{W14}paraId")])
    had = _dups([p.get(f"{W14}paraId") for p in tpl.iter(f"{W}p") if p.get(f"{W14}paraId")])
    assert made <= had                                     # Word stores a text box twice, as a fallback copy


def test_contents_list_matches_the_finished_headings(built):
    body = built.element.body
    entries = []
    for p in body.iter(f"{W}p"):
        st = p.find(f"{W}pPr/{W}pStyle")
        h = p.find(f"{W}hyperlink")
        if st is not None and re.fullmatch(r"TOC\d", st.get(f"{W}val") or "") and h is not None:
            ts = [t.text or "" for t in h.iter(f"{W}t")]
            entries.append((ts[0], ts[1], h.get(f"{W}anchor")))
    heads = sow._headings(built)
    assert [(n, t) for n, t, _ in entries] == [(n, t) for _, n, t, _ in heads]
    assert ("3", "Delivery Approach") in [(n, t) for n, t, _ in entries]
    assert "Testing Approach" not in [t for _, t, _ in entries]
    marks = {b.get(f"{W}name") for b in body.iter(f"{W}bookmarkStart")}
    assert all(a in marks for _, _, a in entries)
    # the field's begin and end survive, so Word can still refresh the list
    kinds = [f.get(f"{W}fldCharType") for f in body.iter(f"{W}fldChar")]
    assert kinds.count("begin") == kinds.count("end")


def test_toc_pages_are_read_from_a_rendered_copy():
    heads = [(1, "1", "Engagement Overview", None), (2, "1.1", "In Scope", None), (1, "2", "Signatures", None)]
    pages = ["cover", "Table of Contents\n1 Engagement Overview ....3\n2 Signatures ....5",
             "  1   Engagement Overview\n text", "text\n1.1 In Scope\n", "x", "2 SIGNATURES"]
    assert sow.toc_pages_from_text(pages, heads) == {"Engagement Overview": "3", "In Scope": "4", "Signatures": "6"}


def test_plain_approach_paragraphs_get_room_between_them(built):
    paras = [p for p in sow._section_paras(built, "Service Delivery Approach") if p.text.strip() in CONTENT["approach"]]
    assert len(paras) == 3
    for p in paras:
        cs = p._p.pPr.find(f"{W}contextualSpacing")
        assert cs is not None and cs.get(f"{W}val") == "0"


def test_word_reads_every_setting_in_schema_order(tmp_path):
    """Word checks the order of paragraph, cell and document settings; the builder places what it adds."""
    out = tmp_path / "sow.docx"
    sow.build(TEMPLATE, CONTENT, None, out)
    doc = sow.Document(str(out))
    holders = list(doc.element.body.iter(f"{W}pPr")) + list(doc.element.body.iter(f"{W}tcPr")) + [doc.settings.element]
    for el in holders:
        order = sow._ORDER[el.tag[len(W):]].split()
        seen = [c.tag[len(W):] for c in el if isinstance(c.tag, str) and c.tag.startswith(W) and c.tag[len(W):] in order]
        assert seen == sorted(seen, key=order.index), (el.tag, seen)
