"""The full-stack demo the crew starter carries: a support console in front of the agent's HTTP interface, story RD-12's
test cases made beside the code, a TypeScript Playwright suite that automates each case and runs on its own, and a
GitHub Pages site with the console and the packaged suite. Static checks here; CI's acceptance job runs the suite in a
browser, packages it and builds the site."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PLUG = REPO / "plugins" / "qz-aidlc"
sys.path.insert(0, str(PLUG / "lib"))
from qz.stlc import cases as stlc_cases  # noqa: E402


@pytest.fixture(scope="module")
def desk(tmp_path_factory) -> Path:
    dest = tmp_path_factory.mktemp("desk") / "refund-desk"
    out = subprocess.run([sys.executable, "-I", str(PLUG / "scripts" / "qz.py"), "build", "new", "crewai-a2a", str(dest), "--name", "Refund Desk", "--no-kit"],
                         capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr
    return dest


def test_the_demo_has_its_frontend_its_cases_its_suite_and_its_pipelines(desk):
    for f in ("web/index.html", "web/console.js", "web/console.css", "web/config.js", "web/pages.py", "tests/test_web.py",
              "tests/qz/RD-12.json", "tests/acceptance/package.json", "tests/acceptance/package-lock.json",
              "tests/acceptance/playwright.config.ts", "tests/acceptance/cases.ts", "tests/acceptance/console.spec.ts",
              "tests/acceptance/api.spec.ts", ".github/workflows/acceptance.yml", ".github/workflows/pages.yml"):
        assert (desk / f).is_file(), f
    readme = (desk / "README.md").read_text(encoding="utf-8")
    assert "support console" in readme and "tests/acceptance/" in readme and "GitHub Pages" in readme
    ignored = (desk / ".gitignore").read_text(encoding="utf-8")
    assert all(x in ignored for x in ("node_modules/", "test-results/", "reports/", "_site/"))


def test_the_cases_read_ready_and_every_criterion_has_a_positive_and_another_case(desk):
    d = json.loads((desk / "tests" / "qz" / "RD-12.json").read_text(encoding="utf-8"))
    r = stlc_cases.check(d)
    assert not r["problems"], r["problems"]
    assert len(d["cases"]) == 11 and len(d["story"]["acceptance"]) == 5
    assert {c["type"] for c in d["cases"]} >= {"positive", "negative", "boundary", "security"}
    assert all(c["technique"] for c in d["cases"]) and all(c["automation"] == "automated" for c in d["cases"])


def test_each_case_has_exactly_one_test_in_the_script_it_names_and_its_steps_come_from_the_case_file(desk):
    d = json.loads((desk / "tests" / "qz" / "RD-12.json").read_text(encoding="utf-8"))
    specs = {f: (desk / f).read_text(encoding="utf-8") for f in ("tests/acceptance/console.spec.ts", "tests/acceptance/api.spec.ts")}
    for c in d["cases"]:
        hits = [f for f, text in specs.items() if f'tc("{c["id"]}")' in text]
        assert hits == [c["script"]], (c["id"], hits)
    for text in specs.values():
        assert len(re.findall(r"test\.step\(", text)) == len(re.findall(r"test\.step\(stepName\(c, ", text))   # never a retyped step name
        assert re.search(r"^\{\n  const c = tc\(", text, re.M), "the block a packaged case page shows as its script"


def test_the_suite_runs_on_its_own_with_a_desk_of_its_own_and_records_the_browser(desk):
    cfg = (desk / "tests" / "acceptance" / "playwright.config.ts").read_text(encoding="utf-8")
    for x in ('AGENT_MODE: "stub"', 'AGENT_CORS_ORIGINS: ""', "AGENT_STATE_DB: join(scratch", 'video: "on"', "reports/playwright.json", "webServer"):
        assert x in cfg, x
    acc = (desk / ".github" / "workflows" / "acceptance.yml").read_text(encoding="utf-8")
    assert "workflow_dispatch:" in acc and "pull_request:" in acc and "npx playwright test" in acc and "test pack" in acc
    pages = (desk / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    assert "if: vars.DEPLOY_PAGES == 'true'" in pages and "web/pages.py" in pages and "actions/deploy-pages@v4" in pages
    assert "pages: write" in pages and pages.index("pages: write") > pages.index("deploy:")        # only the deploy job may publish


def test_the_console_writes_text_never_html(desk):
    js = (desk / "web" / "console.js").read_text(encoding="utf-8")
    assert "innerHTML" not in js and "insertAdjacentHTML" not in js and "eval(" not in js and "textContent" in js


def test_the_pages_site_holds_the_console_pointing_at_a_laptop_and_the_packaged_suite(desk, tmp_path):
    suite = desk / "reports" / "suite"
    (suite / "cases").mkdir(parents=True)
    (suite / "index.html").write_text("<h1>suite</h1>", encoding="utf-8")
    (suite / "suite.json").write_text(json.dumps({"verdict": "PASS", "cases": 11, "passed": 11, "failed": 0, "not_run": 0}), encoding="utf-8")
    out = tmp_path / "site"
    r = subprocess.run([sys.executable, str(desk / "web" / "pages.py"), "--out", str(out)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert 'window.DESK_API = "http://127.0.0.1:8080";' in (out / "console" / "web" / "config.js").read_text(encoding="utf-8")
    assert (out / "console" / "index.html").is_file() and (out / "tests" / "index.html").is_file()
    landing = (out / "index.html").read_text(encoding="utf-8")
    assert "PASS: 11 of 11 cases passed" in landing and "AGENT_CORS_ORIGINS=" in landing
