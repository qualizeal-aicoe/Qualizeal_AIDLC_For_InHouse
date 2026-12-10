"""The guide site (site/): its pages, its pinned packages, the workflow that publishes it, and a strict build."""
from __future__ import annotations

import json
import re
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
    # The videos are real recordings, each with captions, and they ship with the site.
    for name in ("refund-desk", "handbook-demo", "studio-release", "real-run-design", "real-run-build", "real-run-tests",
                 "real-run-record"):
        assert f'media/{name}.mp4' in video and f'media/{name}.vtt' in video
        assert (out / "media" / f"{name}.mp4").stat().st_size > 100_000
        assert (out / "media" / f"{name}.vtt").read_text(encoding="utf-8").startswith("WEBVTT")
    # The real-run videos and the release video are narrated: each carries a sound track, and says so in its record.
    for name in ("studio-release", "real-run-design", "real-run-build", "real-run-tests", "real-run-record"):
        assert b"mp4a" in (out / "media" / f"{name}.mp4").read_bytes(), f"{name}: no sound track"
        assert json.loads((out / "media" / f"{name}.json").read_text(encoding="utf-8")).get("narrated") is True, name
    page = (out / "playbooks" / "fullstack-demo.html").read_text(encoding="utf-8")
    assert "<title>A full-stack demo, with its tests" in page
    assert 'aria-label="On this page"' in page and 'href="#on-github"' in page
