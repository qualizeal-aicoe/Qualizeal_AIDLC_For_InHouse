"""The legal screen in the qz-sow skill: a basic contract and AI-law check, decided by named people.

The register's EU AI Act tables are the Studio's own (qz.auditkit.aiact); these tests keep them identical, and
check that the screen flags what it should, leaves negations and plain mentions alone, and never lets a tool decide."""
import datetime as dt
import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PLUG = REPO / "plugins" / "qz-aidlc"
SCRIPTS = PLUG / "skills" / "qz-sow" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(PLUG / "lib"))
import legal  # noqa: E402
from qz.auditkit import aiact  # noqa: E402

REG = json.loads((SCRIPTS / "law-register.json").read_text(encoding="utf-8"))


def test_the_registers_ai_act_tables_are_the_studios():
    assert REG["ai_act"]["prohibited"] == aiact.PROHIBITED and REG["ai_act"]["annex_iii"] == aiact.ANNEX_III
    assert {k: dt.date.fromisoformat(v) for k, v in REG["laws"]["eu_ai_act"]["dates"].items()} == aiact.DATES
    assert set(REG["keywords"]["prohibited"]) == set(aiact.PROHIBITED) and set(REG["keywords"]["annex_iii"]) == set(aiact.ANNEX_III)
    for rx in list(REG["keywords"]["prohibited"].values()) + list(REG["keywords"]["annex_iii"].values()):
        re.compile(rx)


def test_the_register_is_dated_sourced_and_honest_about_its_reach():
    as_of, review = dt.date.fromisoformat(REG["as_of"]), dt.date.fromisoformat(REG["review_by"])
    assert as_of < review <= as_of + dt.timedelta(days=120)
    assert all(law["sources"] and all(u.startswith("https://") for u in law["sources"]) for law in REG["laws"].values())
    assert REG["not_covered"] and any("MSA" in c for c in REG["not_covered"])


def _screen(tmp_path, text, kind="proposal", std="", today=None):
    f = tmp_path / "doc.md"
    f.write_text(text, encoding="utf-8")
    return legal.screen(f, kind, std, today)


def _ids(res, level):
    return [f["id"].split("-", 1)[1].rsplit("-", 1)[0] for f in res["findings"] if f["level"] == level]


def test_risky_promises_are_red_and_negations_are_not(tmp_path):
    res = _screen(tmp_path, "QualiZeal guarantees the release date.\nThe suite is error-free.\nThe model reaches 95% accuracy.\n"
                            "We are fully compliant with GDPR.\nLiability is unlimited liability for data loss.")
    assert set(_ids(res, "RED")) >= {"guarantee", "error-free", "accuracy-promise", "compliance-claim", "unlimited"}
    calm = _screen(tmp_path, "There is no guarantee of uptime; AI output can be wrong.\nPrices are exclusive of taxes.")
    assert not _ids(calm, "RED") and "exclusivity" not in _ids(calm, "AMBER")


def test_a_certification_claim_needs_the_teams_list_and_a_plain_mention_is_fine(tmp_path):
    claim = "QualiZeal is ISO/IEC 27001 certified."
    assert "cert-claim" in _ids(_screen(tmp_path, claim), "RED")
    std = "## Legal positions\n- certification: ISO/IEC 27001 | IS 123456 | 2028-01-31\n"
    held = _screen(tmp_path, claim, std=std)
    assert "cert-claim" not in _ids(held, "RED") and "cert-held" in _ids(held, "GREEN")
    plain = _screen(tmp_path, "We reviewed this engagement against ISO/IEC 42001. This review is not a certification.")
    assert not _ids(plain, "RED")


def test_a_sow_needs_its_msa_dated_and_a_proposal_skips_contract_basics(tmp_path):
    hole = _screen(tmp_path, "This SoW is under the Master Services Agreement (MSA) dated Month xx, 2026.", kind="sow")
    assert "msa-date" in _ids(hole, "RED")
    dated = _screen(tmp_path, "This SoW is under the Master Services Agreement (MSA) dated March 3, 2025.", kind="sow")
    assert "msa" in _ids(dated, "GREEN") and "msa-date" not in _ids(dated, "RED")
    prop = _screen(tmp_path, "A proposal for testing services.")
    assert not [f for f in prop["findings"] if f["topic"] == "contract basics"]


def test_ai_work_raises_its_own_questions_and_high_risk_areas_go_to_a_person(tmp_path):
    no_ai = _screen(tmp_path, "We test the recruitment portal's forms.")
    assert not [f for f in no_ai["findings"] if f["topic"].startswith("AI")]
    ai = _screen(tmp_path, "An AI agent ranks candidates for recruitment and drafts the customer replies.")
    assert "aiact-high-employment" in _ids(ai, "RED")
    assert {"eu-reach", "oversight", "no-training", "transparency"} <= set(_ids(ai, "AMBER"))
    banned = _screen(tmp_path, "The LLM performs emotion recognition on employees during calls.")
    assert "aiact-ban-emotion_recognition_work_or_education" in _ids(banned, "RED")


def test_health_data_without_a_baa_is_red(tmp_path):
    res = _screen(tmp_path, "Under the Master Services Agreement dated March 3, 2025 we test the patient portal with masked medical records.", kind="sow")
    assert "phi" in _ids(res, "RED")
    ok = _screen(tmp_path, "Under the Master Services Agreement dated March 3, 2025 we test the patient portal; a business associate agreement is signed.", kind="sow")
    assert "phi" not in _ids(ok, "RED")


def test_a_stale_register_says_so(tmp_path):
    late = dt.date.fromisoformat(REG["review_by"]) + dt.timedelta(days=1)
    assert "register-stale" in _ids(_screen(tmp_path, "Plain text.", today=late), "AMBER")


def test_only_a_named_person_decides_and_a_changed_text_asks_again(tmp_path):
    f = tmp_path / "Client_SOW_1.md"
    f.write_text("QualiZeal guarantees the go-live date.", encoding="utf-8")
    w = tmp_path / "w"
    res = legal.run(f, w, "proposal", "")
    rid = res["open_red"][0]["id"]
    d = w / "legal"
    for name in ("", "Claude", "the AI assistant", "QZ bot"):
        assert "name of the person" in legal.decide(d, rid, name, "keep it", {})
    assert "not on the team's list" in legal.decide(d, rid, "Sam Lee", "keep it", {"legal_deciders": ["Maya Rao"]})
    assert "own words" in legal.decide(d, rid, "Maya Rao", "", {})
    assert legal.decide(d, rid, "Maya Rao", "Approved by the client partner in writing.", {"legal_deciders": ["Maya Rao"]}).startswith("Recorded")
    assert not legal.run(f, w, "proposal", "")["open_red"]
    f.write_text("QualiZeal guarantees the go-live date and the budget.", encoding="utf-8")
    assert legal.run(f, w, "proposal", "")["open_red"]                     # a decision belongs to the text it was made on


def test_the_studio_asks_the_person_before_a_red_decision_runs():
    pol = json.loads((PLUG / "policy" / "qz-policy.json").read_text(encoding="utf-8"))
    rule = next(r for r in pol["ask"] if r["id"] == "QZ-ASK-LEGAL") if "ask" in pol else None
    if rule is None:
        rule = next(r for sect in pol.values() if isinstance(sect, list) for r in sect if isinstance(r, dict) and r.get("id") == "QZ-ASK-LEGAL")
    rx = re.compile(rule["match"], re.I)
    assert rx.search("python3 scripts/legal.py out/a.docx --work w --decide RED-guarantee-1a2b --by 'A' --said 'x'")
    assert not rx.search("python3 scripts/legal.py out/a.docx --work w --decide AMB-eu-reach-868e --by 'A' --said 'No EU use'")


@pytest.mark.parametrize("words", ["compliant", "certified"])
def test_the_reviewed_against_line_claims_neither(words):
    sys.path.insert(0, str(SCRIPTS))
    import build
    assert words not in build.CLAIM_LINE.replace("not a certification", "").lower()


def test_an_upload_folder_it_cannot_write_to_falls_back_to_the_current_one(tmp_path, monkeypatch):
    f = tmp_path / "uploads" / "Proposal.docx"
    f.parent.mkdir()
    f.write_text("x", encoding="utf-8")
    real = Path.mkdir

    def mkdir(self, *a, **k):
        if self.parent == f.parent:
            raise PermissionError("read-only")
        return real(self, *a, **k)

    monkeypatch.setattr(Path, "mkdir", mkdir)
    monkeypatch.chdir(tmp_path)
    assert legal.legal_dir(None, f) == tmp_path / "Proposal.legal"
