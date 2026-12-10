"""The qz-sow skill: a SOW from a proposal and a deck, ready first, then one build.

It runs inside the Studio (Claude Code) and on its own (uploaded to the Claude app), so its scripts carry copies of
the Studio's builder, voice check, template and secret patterns; these tests keep them identical. The sample is an
invented client, Kestrel Freight."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PLUG = REPO / "plugins" / "qz-aidlc"
SKILL = PLUG / "skills" / "qz-sow"
SAMPLE = SKILL / "examples" / "kestrel"


@pytest.mark.parametrize("copy, source", [("scripts/sow.py", "lib/qz/bid/sow.py"), ("scripts/voice.py", "lib/qz/bid/voice.py"),
                                          ("assets/QZ_SOW_Template.docx", "templates/QZ_SOW_Template.docx")])
def test_the_skill_carries_the_studios_own_files(copy, source):
    assert (SKILL / copy).read_bytes() == (PLUG / source).read_bytes(), f"copy {source} to skills/qz-sow/{copy} again"


def test_the_secret_patterns_are_the_policys():
    pol = json.loads((PLUG / "policy" / "qz-policy.json").read_text(encoding="utf-8"))["write"]
    mine = json.loads((SKILL / "scripts" / "secret-patterns.json").read_text(encoding="utf-8"))
    assert mine["secretPatterns"] == pol["secretPatterns"] and mine["placeholder"] == pol["placeholder"]


def test_the_skill_is_a_command_in_the_studio_and_names_its_rules():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert text.count("disable-model-invocation: true") == 1                # dropped when packaged for the Claude app
    for rule in ("nothing is built until prep says READY", "in one message", "never guesses" if False else "Guess a figure",
                 "Draw, fetch or remake a logo", "rate card"):
        assert rule.lower() in text.lower(), rule
    for ref in re.findall(r"`(references/[\w.-]+|examples/[\w/.-]+)`", text):
        assert (SKILL / ref).exists(), ref


def _run(script, *args, cwd):
    return subprocess.run([sys.executable, "-I", str(cwd / "skill" / "scripts" / script), *args], cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)


@pytest.fixture()
def alone(tmp_path):
    """The skill folder on its own, as the Claude app holds it: nothing of the Studio on the path."""
    shutil.copytree(SKILL, tmp_path / "skill")
    return tmp_path


def test_prep_stops_and_asks_for_everything_missing_in_one_list(alone):
    r = _run("prep.py", "--work", "w", str(SAMPLE / "Kestrel_RFP_Response.docx"), str(SAMPLE / "Kestrel_Defence_Deck.pptx"), cwd=alone)
    assert r.returncode == 2, r.stdout + r.stderr
    out = r.stdout
    assert "NOT READY" in out and "Kestrel Freight Inc." in out and "Fixed" in out
    asks = out.split("Ask in one message:")[1]
    assert "logo" in asks and "never drawn" in asks
    assert "MSA" in asks and "standard terms" in asks
    assert "$26,400 per year" in asks and "$2,000 a month" in asks           # the run fee differs between the two files
    assert "escalation" in out.split("Fill in yourself first")[1]
    assert (alone / "w" / "text").is_dir() and len(out.splitlines()) <= 26   # one screen; the sources stay on disk
    assert "$26,400 per year" in (alone / "w" / "money.txt").read_text(encoding="utf-8")


def test_find_prints_only_matching_lines(alone):
    _run("prep.py", "--work", "w", str(SAMPLE / "Kestrel_RFP_Response.docx"), str(SAMPLE / "Kestrel_Defence_Deck.pptx"), cwd=alone)
    r = _run("prep.py", "--work", "w", "--find", "escalat|Delivery Head", cwd=alone)
    lines = r.stdout.strip().splitlines()
    assert lines and all(re.search(r"escalat|Delivery Head", ln, re.I) for ln in lines)


def test_answers_make_it_ready_and_one_build_passes_every_check(alone):
    files = [str(SAMPLE / "Kestrel_RFP_Response.docx"), str(SAMPLE / "Kestrel_Defence_Deck.pptx"), str(SAMPLE / "kestrel-logo.png")]
    _run("prep.py", "--work", "w", *files, cwd=alone)
    build_early = _run("build.py", "--work", "w", "--content", str(SAMPLE / "content.json"), "--no-render", cwd=alone)
    assert build_early.returncode == 1 and "has not said READY" in build_early.stdout and "Traceback" not in build_early.stderr
    no_prep = _run("build.py", "--work", "elsewhere", "--no-render", cwd=alone)
    assert no_prep.returncode == 1 and "has not said READY" in no_prep.stdout and not no_prep.stderr
    answers = json.loads((SAMPLE / "answers.json").read_text(encoding="utf-8"))
    answers.pop("logo", None)                                               # the attached image is found by prep
    (alone / "w" / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
    r = _run("prep.py", "--work", "w", cwd=alone)
    assert r.returncode == 0 and "READY" in r.stdout, r.stdout
    shutil.copy(SAMPLE / "content.json", alone / "w" / "content.json")
    b = _run("build.py", "--work", "w", "--no-render", cwd=alone)
    assert b.returncode == 2, b.stdout + b.stderr                           # built, but the sample's accuracy figure is a RED item
    assert "SOW build · OK" in b.stdout and "logo yes" in b.stdout
    assert "Priya Nair" in b.stdout                                         # her contact is the open item for the team's note
    assert "NOT READY TO SEND: 1 RED open" in b.stdout and "RED-accuracy-promise-" in b.stdout and "not legal advice" in b.stdout
    docx = alone / "w" / "out" / "Kestrel_Freight_Inc_SOW_12012027_v1.0.docx"
    assert docx.exists()
    rid = re.search(r"RED-accuracy-promise-\w{4}", b.stdout).group(0)
    agent = _run("legal.py", str(docx), "--work", "w", "--decide", rid, "--by", "Claude", "--said", "fine", cwd=alone)
    assert "name of the person" in agent.stdout and agent.returncode == 2
    d = _run("legal.py", str(docx), "--work", "w", "--decide", rid, "--by", "Maya Rao",
             "--said", "Keep it: a UAT target on the agreed sample cases, not a promise.", cwd=alone)
    assert d.returncode == 0 and "decided by Maya Rao" in d.stdout, d.stdout
    b = _run("build.py", "--work", "w", "--no-render", cwd=alone)
    assert b.returncode == 0 and "reviewed against' line is in Work Compliance" in b.stdout, b.stdout
    assert "next-project line on AI is in Out of Scope" in b.stdout
    sys.path.insert(0, str(SKILL / "scripts"))
    import sow as sow_doc
    text = "\n".join(p.text for p in sow_doc.Document(str(docx)).paragraphs)
    line = ("Further AI capabilities can be taken up as a next project, under a separate SOW sized to Kestrel Freight's "
            "budget and requirements.")
    assert text.count(line) == 1                                            # once, however many builds
    assert text.index(line) < text.index("Commercial")                       # in 2.2 Out of Scope, before the commercials
    review = (alone / "w" / "legal" / "legal-review.md").read_text(encoding="utf-8")
    assert "Maya Rao" in review and "a UAT target on the agreed sample cases" in review and "not legal advice" in review
    sys.path.insert(0, str(PLUG / "lib"))
    from qz.bid import voice
    assert not [f for f in voice.check(docx) if f["severity"] == "FAIL"]


def test_build_fails_a_section_reference_that_points_nowhere(alone, tmp_path):
    files = [str(SAMPLE / "Kestrel_RFP_Response.docx"), str(SAMPLE / "Kestrel_Defence_Deck.pptx"), str(SAMPLE / "kestrel-logo.png")]
    _run("prep.py", "--work", "w", *files, cwd=alone)
    (alone / "w" / "answers.json").write_text((SAMPLE / "answers.json").read_text(encoding="utf-8").replace('"examples/kestrel/kestrel-logo.png"', "null"), encoding="utf-8")
    _run("prep.py", "--work", "w", cwd=alone)
    c = json.loads((SAMPLE / "content.json").read_text(encoding="utf-8"))
    c["in_scope"][-1] = "Phase 3, Run, as described in section 9.4."
    (alone / "w" / "content.json").write_text(json.dumps(c), encoding="utf-8")
    b = _run("build.py", "--work", "w", "--no-render", cwd=alone)
    assert b.returncode == 1 and "'section 9.4' points to no heading" in b.stdout


def test_a_workbook_figure_the_client_has_not_seen_fails_the_build(alone):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Role", "Cost per month"])
    ws.append(["Senior AI Developer", 7310])                                # an internal figure
    ws.append(["Phase 1 price", 18400])                                     # already in the proposal: not secret
    wb.save(alone / "pricing.xlsx")
    files = [str(SAMPLE / "Kestrel_RFP_Response.docx"), str(SAMPLE / "Kestrel_Defence_Deck.pptx"), str(SAMPLE / "kestrel-logo.png"),
             str(alone / "pricing.xlsx")]
    _run("prep.py", "--work", "w", *files, cwd=alone)
    assert json.loads((alone / "w" / "internal" / "forbidden.json").read_text()) == ["7,310"]
    answers = json.loads((SAMPLE / "answers.json").read_text(encoding="utf-8"))
    answers.pop("logo", None)
    (alone / "w" / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
    _run("prep.py", "--work", "w", cwd=alone)
    c = json.loads((SAMPLE / "content.json").read_text(encoding="utf-8"))
    c["overview"]["resources"] += " A senior AI developer costs $7,310 a month."
    (alone / "w" / "content.json").write_text(json.dumps(c), encoding="utf-8")
    b = _run("build.py", "--work", "w", "--no-render", cwd=alone)
    assert b.returncode == 1 and "7,310" in b.stdout


def test_the_teams_standards_file_answers_before_anyone_is_asked(alone):
    std = (SKILL / "references" / "standards-template.md").read_text(encoding="utf-8")
    std = std.replace("| <name> | Delivery Head | <e-mail> | <phone> |", "| Maya Rao | Delivery Head | maya.rao@qualizeal.com | +1 555 0100 |")
    std = std.replace("| <client> | <Month D, YYYY> |", "| Kestrel Freight Inc. | March 3, 2025 |")
    (alone / "shared").mkdir()
    (alone / "shared" / "SOW-Standards.md").write_text(std, encoding="utf-8")
    r = _run("prep.py", "--work", "w", "--knowledge", str(alone / "shared"),
             str(SAMPLE / "Kestrel_RFP_Response.docx"), str(SAMPLE / "Kestrel_Defence_Deck.pptx"), cwd=alone)
    out = r.stdout
    assert "✓ msa_date   March 3, 2025  [SOW-Standards.md]" in out and "✓ standards" in out
    assert "Maya Rao · Delivery Head · maya.rao@qualizeal.com" in (alone / "w" / "people.txt").read_text(encoding="utf-8")
    asks = out.split("Ask in one message:")[1]
    assert "MSA" not in asks and "standard terms" not in asks               # the team already answered these
    assert "logo" in asks and "$2,000 a month" in asks


def test_the_next_project_line_on_ai_follows_the_teams_standards(alone):
    files = [str(SAMPLE / "Kestrel_RFP_Response.docx"), str(SAMPLE / "Kestrel_Defence_Deck.pptx"), str(SAMPLE / "kestrel-logo.png")]
    std = (SKILL / "references" / "standards-template.md").read_text(encoding="utf-8").replace("- next_ai_line: on", "- next_ai_line: off")
    (alone / "shared").mkdir()
    (alone / "shared" / "SOW-Standards.md").write_text(std, encoding="utf-8")
    _run("prep.py", "--work", "w", "--knowledge", str(alone / "shared"), *files, cwd=alone)
    answers = json.loads((SAMPLE / "answers.json").read_text(encoding="utf-8"))
    answers.pop("logo", None)
    (alone / "w" / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
    assert "READY" in _run("prep.py", "--work", "w", cwd=alone).stdout
    shutil.copy(SAMPLE / "content.json", alone / "w" / "content.json")
    b = _run("build.py", "--work", "w", "--no-render", cwd=alone)
    assert "SOW build · OK" in b.stdout and "next-project line" not in b.stdout, b.stdout
