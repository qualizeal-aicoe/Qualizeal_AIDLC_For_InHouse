"""The CopilotKit page the crew starter carries (copilot/): CopilotKit's chat in front of the desk's AG-UI endpoint, story
RD-15's cases made beside it, and a Playwright suite that automates each case and starts everything it needs. Static
checks here; the desk's own tests run POST /agui (tests/test_agui.py in the starter), and CI's acceptance job runs the
browser suite and packages it with story RD-12's."""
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
from qz.stlc import pack  # noqa: E402


@pytest.fixture(scope="module")
def desk(tmp_path_factory) -> Path:
    dest = tmp_path_factory.mktemp("desk") / "refund-desk"
    out = subprocess.run([sys.executable, "-I", str(PLUG / "scripts" / "qz.py"), "build", "new", "crewai-a2a", str(dest), "--name", "Refund Desk", "--no-kit"],
                         capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr
    return dest


def test_the_page_comes_with_the_desk_and_the_desk_speaks_ag_ui(desk):
    for f in ("copilot/package.json", "copilot/package-lock.json", "copilot/.npmrc", "copilot/.env.example", "copilot/README.md",
              "copilot/scripts/next.mjs", "copilot/next.config.ts", "copilot/lib/identity.ts", "copilot/app/page.tsx",
              "copilot/app/layout.tsx", "copilot/app/api/copilotkit/[[...slug]]/route.ts", "copilot/playwright.config.ts",
              "copilot/e2e/desk.spec.ts", "copilot/e2e/cases.ts", "copilot/e2e/knowledge.mjs", "agent/agui.py", "tests/test_agui.py"):
        assert (desk / f).is_file(), f
    server = (desk / "agent" / "server.py").read_text(encoding="utf-8")
    assert 'self.path == "/agui"' in server and "text/event-stream" in server
    assert "CopilotKit page (`copilot/`)" in (desk / "README.md").read_text(encoding="utf-8")


def test_versions_are_pinned_and_no_install_script_or_usage_data_runs(desk):
    pkg = json.loads((desk / "copilot" / "package.json").read_text(encoding="utf-8"))
    for deps in (pkg["dependencies"], pkg["devDependencies"]):
        assert all(re.fullmatch(r"\d+\.\d+\.\d+", v) for v in deps.values()), deps
    assert pkg["dependencies"]["@copilotkit/react-core"] == pkg["dependencies"]["@copilotkit/runtime"]
    assert pkg["scarfSettings"] == {"enabled": False}
    assert all(s.startswith("node scripts/next.mjs") for k, s in pkg["scripts"].items() if k in ("dev", "build", "start"))
    assert "ignore-scripts=true" in (desk / "copilot" / ".npmrc").read_text(encoding="utf-8")
    runner = (desk / "copilot" / "scripts" / "next.mjs").read_text(encoding="utf-8")
    assert all(x in runner for x in ('NEXT_TELEMETRY_DISABLED: "1"', 'COPILOTKIT_TELEMETRY_DISABLED: "true"', 'DO_NOT_TRACK: "1"'))
    lock = json.loads((desk / "copilot" / "package-lock.json").read_text(encoding="utf-8"))
    assert lock["packages"][""]["dependencies"] == pkg["dependencies"]


def test_replies_are_text_and_the_page_talks_to_its_own_site_only(desk):
    page = (desk / "copilot" / "app" / "page.tsx").read_text(encoding="utf-8")
    assert "markdownRenderer: PlainText" in page and "dangerouslySetInnerHTML" not in page and "innerHTML" not in page
    assert 'name: "request_approval"' in page and "respond?.({ approve: true })" in page
    cfg = (desk / "copilot" / "next.config.ts").read_text(encoding="utf-8")
    assert "connect-src 'self'" in cfg and "img-src 'self' data: blob:" in cfg and "frame-ancestors 'none'" in cfg
    route = (desk / "copilot" / "app" / "api" / "copilotkit" / "[[...slug]]" / "route.ts").read_text(encoding="utf-8")
    assert "new HttpAgent({ url: `${desk}/agui` })" in route
    assert 'forwardHeaders: { allow: demo ? ["authorization", "x-demo-user"] : ["authorization"] }' in route


def test_the_cases_read_ready_and_each_has_exactly_one_test_with_steps_from_the_case_file(desk):
    d = json.loads((desk / "tests" / "qz" / "RD-15.json").read_text(encoding="utf-8"))
    r = stlc_cases.check(d)
    assert not r["problems"], r["problems"]
    assert len(d["cases"]) == 10 and len(d["story"]["acceptance"]) == 5
    assert {c["type"] for c in d["cases"]} >= {"positive", "negative", "boundary", "security"}
    spec = (desk / "copilot" / "e2e" / "desk.spec.ts").read_text(encoding="utf-8")
    for c in d["cases"]:
        assert c["script"] == "copilot/e2e/desk.spec.ts" and spec.count(f'tc("{c["id"]}")') == 1, c["id"]
    assert len(re.findall(r"test\.step\(", spec)) == len(re.findall(r"test\.step\(stepName\(c, ", spec))
    assert spec.rindex('tc("TC-RD15-06")') > max(spec.index(f'tc("{c["id"]}")') for c in d["cases"] if c["id"] != "TC-RD15-06")


def test_the_suite_starts_its_own_desk_knowledge_service_and_page_and_ci_packages_both_stories(desk):
    cfg = (desk / "copilot" / "playwright.config.ts").read_text(encoding="utf-8")
    for x in ('AGENT_MODE: "stub"', 'AGENT_IDENTITY: "demo"', "AGENT_STATE_DB: join(scratch", "KNOWLEDGE_URL:", "e2e/knowledge.mjs",
              "scripts/next.mjs build", 'NEXT_PUBLIC_DESK_IDENTITY: "demo"', 'video: "on"', "reports/playwright.json"):
        assert x in cfg, x
    for wf in ("acceptance.yml", "pages.yml"):
        text = (desk / ".github" / "workflows" / wf).read_text(encoding="utf-8")
        assert "--playwright tests/acceptance/reports/playwright.json --playwright copilot/reports/playwright.json" in " ".join(text.split()), wf


def test_the_package_merges_several_playwright_reports_and_a_failure_anywhere_fails_the_case(tmp_path):
    def report(name: str, results: dict[str, str]) -> Path:
        specs = [{"title": f"{cid} a case", "file": "x.spec.ts", "line": 1,
                  "tests": [{"projectName": "", "results": [{"status": st, "duration": 5, "steps": [], "attachments": []}]}]}
                 for cid, st in results.items()]
        p = tmp_path / name
        p.write_text(json.dumps({"suites": [{"specs": specs, "suites": []}]}), encoding="utf-8")
        return p
    one = report("one.json", {"TC-RD12-01": "passed", "TC-RD15-03": "failed"})
    two = report("two.json", {"TC-RD15-01": "passed", "TC-RD15-03": "passed"})
    merged = pack.playwright_results([one, two])
    assert {k: v["status"] for k, v in merged.items()} == {"TC-RD12-01": "passed", "TC-RD15-03": "failed", "TC-RD15-01": "passed"}
    assert pack.playwright_results(two)["TC-RD15-03"]["status"] == "passed"
