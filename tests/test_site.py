"""The guide site (site/): its pages, its pinned packages, the workflow that publishes it, and a strict build."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
WORKFLOW = ROOT / ".github" / "workflows" / "guide.yml"


def test_every_page_in_the_navigation_exists_and_every_page_is_in_it():
    site = json.loads((SITE / "site.json").read_text(encoding="utf-8"))
    listed = [p["file"] for sec in site["nav"] for p in sec["pages"]]
    assert len(listed) == len(set(listed)), "a page is listed twice"
    on_disk = sorted(str(f.relative_to(SITE / "content")).replace("\\", "/") for f in (SITE / "content").rglob("*.md"))
    assert sorted(listed) == on_disk
    for source, page in site["sources"].items():
        assert (ROOT / source).exists(), source
        assert page in listed, page


def test_the_guide_packages_are_pinned_exactly():
    lines = [ln.strip() for ln in (SITE / "requirements.txt").read_text(encoding="utf-8").splitlines()
             if ln.strip() and not ln.startswith("#")]
    assert {ln.split("==")[0] for ln in lines} == {"markdown", "pymdown-extensions", "pygments"}
    assert all(re.fullmatch(r"[a-z-]+==\d+(\.\d+)+", ln) for ln in lines), lines


def test_the_guide_workflow_checks_every_change_and_publishes_only_from_main():
    wf = WORKFLOW.read_text(encoding="utf-8")
    assert "workflow_dispatch:" in wf and "pull_request:" in wf and "branches: [main]" in wf
    assert "-r site/requirements.txt" in wf and "site/build.py --out _site --check" in wf
    top = wf.split("\njobs:")[0]
    assert "permissions:\n  contents: read" in top
    build, deploy = wf.split("\n  deploy:")
    assert "pages: write" not in build and "id-token: write" not in build
    assert "pages: write" in deploy and "id-token: write" in deploy
    assert "github.event_name != 'pull_request'" in deploy and "needs.build.outputs.publish == 'true'" in deploy
    for action in ("actions/checkout@v4", "actions/upload-pages-artifact@v4", "actions/deploy-pages@v4"):
        assert action in wf, action
    # Until Pages is set to publish from Actions, the run says what to turn on instead of failing.
    assert '.build_type' in wf and "Settings > Pages > Source: GitHub Actions" in wf


def test_ci_builds_the_guide_strictly():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "-r site/requirements.txt" in ci and "site/build.py --out" in ci and "--check" in ci
    # The assistant's questions are asked of the built guide in both workflows: the test suite runs before the guide's
    # packages are there, so the test that asks them is skipped in CI.
    ask = 'for set in golden heldout heldout-2 heldout-3 heldout-mentor heldout-stuck asked; do node site/assistant_eval.js'
    assert ask in ci and ask in WORKFLOW.read_text(encoding="utf-8")


def test_the_guide_builds_strictly(tmp_path):
    for mod in ("markdown", "pymdownx", "pygments"):
        pytest.importorskip(mod)
    out = tmp_path / "site"
    r = subprocess.run([sys.executable, "-X", "utf8", str(SITE / "build.py"), "--out", str(out), "--check"],
                       capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "checked" in r.stdout
    index = (out / "index.html").read_text(encoding="utf-8")
    assert "<title>QualiZeal AI-DLC Studio guide</title>" in index
    video = (out / "videos.html").read_text(encoding="utf-8")
    # The videos are real recordings, each with captions, and they ship with the site. The videos page keeps only the
    # narrated ones; the two silent 1.9.0 recordings stay on the playbooks they show.
    for name in ("refund-desk", "handbook-demo", "studio-release", "real-run-design", "real-run-build", "real-run-tests",
                 "real-run-record"):
        assert (out / "media" / f"{name}.mp4").stat().st_size > 100_000
        assert (out / "media" / f"{name}.vtt").read_text(encoding="utf-8").startswith("WEBVTT")
    for name in ("studio-release", "real-run-design", "real-run-build", "real-run-tests", "real-run-record"):
        assert f'media/{name}.mp4' in video and f'media/{name}.vtt' in video
    assert "media/refund-desk.mp4" not in video and "media/handbook-demo.mp4" not in video
    for page, name in (("playbooks/fullstack-demo.html", "refund-desk"), ("playbooks/live-session.html", "handbook-demo")):
        assert f"media/{name}.mp4" in (out / page).read_text(encoding="utf-8")
    # The real-run videos and the release video are narrated: each carries a sound track, and says so in its record.
    for name in ("studio-release", "real-run-design", "real-run-build", "real-run-tests", "real-run-record"):
        assert b"mp4a" in (out / "media" / f"{name}.mp4").read_bytes(), f"{name}: no sound track"
        assert json.loads((out / "media" / f"{name}.json").read_text(encoding="utf-8")).get("narrated") is True, name
    page = (out / "playbooks" / "fullstack-demo.html").read_text(encoding="utf-8")
    assert "<title>A full-stack demo, with its tests" in page
    assert 'aria-label="On this page"' in page and 'href="#on-github"' in page


def test_the_home_page_is_the_whole_way_in(tmp_path):
    """Understand it, set it up, use it, watch it and download it, from one page; the assistant is on every page."""
    for mod in ("markdown", "pymdownx", "pygments"):
        pytest.importorskip(mod)
    out = tmp_path / "site"
    r = subprocess.run([sys.executable, "-X", "utf8", str(SITE / "build.py"), "--out", str(out), "--check"],
                       capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    home = (out / "index.html").read_text(encoding="utf-8")
    assert '<body class="home">' in home
    # the run stops at four gates, and reads as a list before any script runs
    assert home.count('data-kind="gate"') == 4 and home.count('data-kind="agent"') == 6 and "data-run" in home
    for part in ('id="understand"', 'id="setup"', 'id="use"', 'id="watch"', 'id="a-real-run-step-by-step"', 'id="download"'):
        assert part in home, part
    assert "data-lesson" in home and "data-gallery" in home and "data-shots" in home
    for name in ("aidlc-overview", "real-run-design", "real-run-build", "real-run-tests", "real-run-record", "studio-release"):
        assert f'data-play="{name}"' in home, name
    assert "refund-desk" not in home and "handbook-demo.mp4" not in home          # the narrated ones only, on this page
    for n in range(1, 7):
        assert any((out / "media").glob(f"run-{n}-*.jpg")), n
    version = json.loads((ROOT / "plugins" / "qz-aidlc" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    assert f"/releases/download/v{version}/qz-aidlc-{version}.zip" in home
    assert f"/releases/download/v{version}/SHA256SUMS" in home and "release:" not in home
    lessons = (out / "getting-started" / "classes.html").read_text(encoding="utf-8")
    assert lessons.count('<section class="lesson"') == 3 and lessons.count("<svg") == 3
    for page in (home, lessons, (out / "videos.html").read_text(encoding="utf-8")):
        assert 'assets/assistant.js" defer' in page and 'assets/experience.js" defer' in page
    assert (out / "assets" / "assistant-kb.js").stat().st_size > 100_000 and (out / "assets" / "mark.png").exists()


def test_the_assistant_answers_from_the_guide_and_declines_the_rest(tmp_path):
    """Every question of the four sets is asked of the built guide. The golden set was used to tune the assistant;
    the held-out sets say in their own first lines how each was used, and each must keep its floor."""
    for mod in ("markdown", "pymdownx", "pygments"):
        pytest.importorskip(mod)
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on this machine: the assistant's questions are asked in CI")
    out = tmp_path / "site"
    r = subprocess.run([sys.executable, "-X", "utf8", str(SITE / "build.py"), "--out", str(out)],
                       capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    for name in ("assistant-golden.json", "assistant-heldout.json", "assistant-heldout-2.json", "assistant-heldout-3.json",
                 "assistant-heldout-mentor.json", "assistant-heldout-stuck.json", "assistant-asked.json"):
        # the built guide is named the way the guide workflow names it: by a path from where the command runs
        a = subprocess.run([node, str(SITE / "assistant_eval.js"), "site", str(SITE / name)],
                           capture_output=True, text=True, encoding="utf-8", cwd=tmp_path, timeout=300)
        assert a.returncode == 0, f"{name}: {a.stdout}{a.stderr}"
        counts = json.loads(a.stdout.splitlines()[0])
        assert counts["pieces"] > 500, counts
    gold = json.loads((SITE / "assistant-golden.json").read_text(encoding="utf-8"))
    assert len(gold["answers"]) >= 50 and len(gold["outside"]) >= 25 and len(gold["talk"]) >= 10


def test_the_assistant_s_pieces_keep_what_answers_and_drop_what_only_links():
    sys.path.insert(0, str(SITE))
    try:
        import assistant_kb
    finally:
        sys.path.remove(str(SITE))
    body = ('<h1 id="t">Page</h1><p>First words.</p>'
            '<h2 id="rows">What a run keeps</h2><table><tr><th>Record</th><th>Holds</th></tr>'
            '<tr><td>Ledger</td><td>stages and gates</td></tr><tr><td>Report card</td><td>what ran</td></tr></table>'
            '<h2 id="pics">In pictures</h2><figure class="shot"><img src="a.jpg" alt=""><figcaption><b>1</b> Say the job.</figcaption></figure>'
            '<h2 id="where-next">Where next</h2><ul><li><a href="x.html">Elsewhere</a></li></ul>')
    pieces = assistant_kb.pieces("p.html", "Page", "Start here", body)
    heads = {(p["u"], p["h"]) for p in pieces}
    assert ("p.html", "Page") in heads and ("p.html#rows", "Ledger") in heads and ("p.html#rows", "Report card") in heads
    part = next(p for p in pieces if p["h"] == "What a run keeps")
    assert part.get("m") == 1 and ["li", "Ledger: stages and gates"] in part["b"]          # a part that is a table still answers for itself
    assert not next(p for p in pieces if p["h"] == "Ledger").get("m")
    assert any("Say the job." in p["x"] for p in pieces if p["u"] == "p.html#pics")          # a picture's caption is kept
    assert not any(p["h"] == "Where next" for p in pieces)                                 # a list of links answers nothing


def test_every_mentor_answer_is_whole_and_points_into_the_guide():
    """Each answer in site/mentor.json has ways of asking, a body, a home page and what to offer next. That every page
    it names exists is checked when the guide is built (assistant_kb.mentor)."""
    answers = json.loads((SITE / "mentor.json").read_text(encoding="utf-8"))["answers"]
    assert len(answers) >= 100
    ids = [a["id"] for a in answers]
    assert len(ids) == len(set(ids))
    for a in answers:
        assert a["q"] and a["a"] and a["see"] and a["title"], a["id"]
        assert all(not u.startswith(("http", "/")) and ".html" in u for u, _ in a["see"]), a["id"]
        assert not any(w in " ".join(a["a"]).lower() for w in ("southwest", "pwc", "astm")), a["id"]


def test_every_narrated_lesson_has_a_voice_for_each_line_and_a_video():
    """A lesson with data-voice="lesson-N" plays media/lesson-N-01.m4a on, one per numbered line; each is also a video."""
    page = (SITE / "content" / "getting-started" / "classes.md").read_text(encoding="utf-8")
    parts = re.split(r'<section class="lesson" data-lesson data-voice="(lesson-\d)" markdown="1">', page)[1:]
    assert len(parts) == 6
    for voice, body in zip(parts[::2], parts[1::2]):
        lines = re.findall(r"^\d+\. ", body.split("</section>")[0], flags=re.M)
        have = sorted(p.name for p in (SITE / "media").glob(f"{voice}-*.m4a"))
        assert have == [f"{voice}-{n:02d}.m4a" for n in range(1, len(lines) + 1)], (voice, have)
    for name in ("class-what-is-aidlc", "class-how-it-works", "class-why-it-matters", "sow-in-one-ask"):
        meta = json.loads((ROOT / "docs" / "media" / f"{name}.json").read_text(encoding="utf-8"))
        assert meta["narrated"] and (ROOT / "docs" / "media" / f"{name}.vtt").exists(), name
