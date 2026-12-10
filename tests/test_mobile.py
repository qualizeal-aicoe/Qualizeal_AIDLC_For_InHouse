"""1.10.0: mobile. Three clients of an agent's interface (React Native, Android with Kotlin and Java, iOS with Swift and
Objective-C), each with story RD-14's cases and tests named by case; `qz mobile check`; `qz test pack` reading JUnit
from Jest, Gradle, XCTest and Maestro; and the two agents. CI runs each app's own tests (job `mobile`)."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "qz-aidlc"
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT / "lib"))
from qz import mobile  # noqa: E402
from qz.stlc import pack  # noqa: E402

PLATFORMS = ("react-native", "android", "ios")


def qz(proj: Path, *args: str):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj), "CLAUDE_PLUGIN_ROOT": str(ROOT)}
    return subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "qz.py"), *args], capture_output=True, text=True,
                          encoding="utf-8", env=env, cwd=proj, timeout=300)


@pytest.fixture(scope="module")
def apps(tmp_path_factory):
    base = tmp_path_factory.mktemp("mobile")
    out = {}
    for p in PLATFORMS:
        r = qz(base, "build", "mobile", p, str(base / p), "--name", "Refund Desk", "--app-id", "com.example.refunddesk")
        assert r.returncode == 0, r.stdout + r.stderr
        out[p] = base / p
    return out


@pytest.mark.parametrize("platform", PLATFORMS)
def test_each_app_is_complete_and_meets_the_mobile_checks(apps, platform):
    d = apps[platform]
    left = [str(f.relative_to(d)) for f in d.rglob("*") if f.is_file() and ".claude" not in f.parts and f.suffix != ".jar"
            and re.search(r"__(NAME|SLUG|APP_ID|TEST_CMD|VERIFIED|UI_SCRIPT|CLIENT_SCRIPT)__", f.read_text(encoding="utf-8", errors="ignore"))]
    assert left == []
    assert (d / ".claude" / "qz" / "scripts" / "qz.py").is_file() and (d / "CLAUDE.md").is_file()
    assert "com.example.refunddesk" in "".join(f.read_text(encoding="utf-8") for f in d.rglob("*") if f.name in ("app.json", "build.gradle.kts", "project.yml"))
    r = qz(d, "test", "check", "--file", "tests/qz/RD-14.json")
    assert r.returncode == 0 and "READY · 10 cases for 6 criteria" in r.stdout, r.stdout
    cases = json.loads((d / "tests" / "qz" / "RD-14.json").read_text(encoding="utf-8"))["cases"]
    scripts = {c["script"] for c in cases}
    assert all((d / s).is_file() for s in scripts), scripts
    for c in cases:                                  # every case has a test that names it, in the script the case names
        body = (d / c["script"]).read_text(encoding="utf-8")
        assert c["id"] in body or c["id"].replace("-", "_") in body, (c["id"], c["script"])
    r = qz(d, "mobile", "check", ".")
    assert r.returncode == 0 and "7 OF 7 MOBILE CHECKS MET" in r.stdout, r.stdout
    wf = (d / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "workflow_dispatch:" in wf and "permissions:\n  contents: read" in wf and "qz.py mobile check" in wf and "test pack" in wf


def test_the_checks_fail_where_they_should(apps, tmp_path):
    import shutil
    d = tmp_path / "rn"
    shutil.copytree(apps["react-native"], d, ignore=shutil.ignore_patterns(".claude"))
    assert mobile.check(d)["ok"]
    key = "sk-" + "ant-" + "api03-" + "A1b2C3d4" * 6           # key-shaped, split so no real-looking key sits in this file
    cfg = d / "src" / "config.ts"
    cfg.write_text(cfg.read_text(encoding="utf-8") + f'\nexport const KEY = "{key}";\n', encoding="utf-8")
    pkg = json.loads((d / "package.json").read_text(encoding="utf-8"))
    pkg["dependencies"]["@anthropic-ai/sdk"] = "^1.0.0"
    (d / "package.json").write_text(json.dumps(pkg, indent=2), encoding="utf-8")
    screen = d / "src" / "DeskScreen.tsx"
    s = screen.read_text(encoding="utf-8").replace("You're chatting with an AI assistant, not a person.", "Ask away.")
    s = s.replace("{c.result.output || c.result.error || \"\"}", "<div dangerouslySetInnerHTML={{ __html: c.result.output }} />")
    s = s.replace("const ask = async () => {", "const ask = async () => {\n    console.log(\"asking\", text);")
    screen.write_text(s, encoding="utf-8")
    app = json.loads((d / "app.json").read_text(encoding="utf-8"))
    app["expo"]["android"]["usesCleartextTraffic"] = True
    (d / "app.json").write_text(json.dumps(app, indent=2), encoding="utf-8")
    (d / "release.keystore").write_bytes(b"\x00not a real keystore")
    r = mobile.check(d)
    failed = {c["id"] for c in r["checks"] if not c["ok"]}
    assert failed == {"keys", "signing", "model", "notice", "text", "logs", "https"}, r
    assert not r["ok"] and r["verdict"] == "0 OF 7 MOBILE CHECKS MET"
    assert any("src/config.ts" in f for f in next(c for c in r["checks"] if c["id"] == "keys")["findings"])
    assert key not in json.dumps(r)                                   # the finding names the file, never the value


def test_the_package_reads_junit_from_every_mobile_runner(tmp_path):
    (tmp_path / "jest.xml").write_text('<testsuites><testsuite name="x"><testcase classname="__tests__/DeskScreen.test.tsx" '
                                       'name="TC-RD14-01 A support agent asks" time="0.2" file="__tests__/DeskScreen.test.tsx"/></testsuite></testsuites>')
    g = tmp_path / "gradle"
    g.mkdir()
    (g / "TEST-com.qualizeal.desk.DeskClientTest.xml").write_text(
        '<testsuite name="com.qualizeal.desk.DeskClientTest"><testcase name="TC-RD14-04 A second answer" classname="com.qualizeal.desk.DeskClientTest" time="0.01"/>'
        '<testcase name="TC-RD14-08 The token wins" classname="com.qualizeal.desk.DeskClientTest" time="0.01"><failure message="expected Bearer"/></testcase></testsuite>')
    (tmp_path / "deskkit.xml").write_text('<testsuites><testsuite name="TestResults"><testcase classname="DeskKitTests.DeskTests" '
                                          'name="test_TC_RD14_03_an_approver_sees_what_waits" time="0.02"/></testsuite></testsuites>')
    (tmp_path / "maestro.xml").write_text('<testsuites><testsuite name="Test Suite"><testcase id="TC-RD14-01" name="TC-RD14-01 A support agent asks" '
                                          'classname="TC-RD14-01 A support agent asks" time="9.1"/></testsuite></testsuites>')
    r = pack.junit_results([tmp_path / "jest.xml", g, tmp_path / "deskkit.xml", tmp_path / "maestro.xml"])
    assert {k: v["status"] for k, v in r.items()} == {"TC-RD14-01": "passed", "TC-RD14-04": "passed", "TC-RD14-08": "failed", "TC-RD14-03": "passed"}
    assert r["TC-RD14-03"]["runner"] == "xctest" and r["TC-RD14-04"]["runner"] == "junit" and r["TC-RD14-08"]["error"] == "expected Bearer"
    # A case run by two suites fails if either fails, whichever report is read last.
    (tmp_path / "again.xml").write_text('<testsuites><testsuite name="x"><testcase name="TC-RD14-08 The token wins, again" classname="k" time="0"/></testsuite></testsuites>')
    assert pack.junit_results([g, tmp_path / "again.xml"])["TC-RD14-08"]["status"] == "failed"


def test_the_package_shows_the_test_that_ran_each_case(tmp_path):
    (tmp_path / "T.kt").write_text('class T {\n    @Test\n    fun `TC-RD14-04 A second answer`() {\n        val x = 1\n        assertEquals(1, x)\n    }\n\n'
                                   '    @Test\n    fun other() {}\n}\n')
    (tmp_path / "T.swift").write_text("final class T: XCTestCase {\n    func test_TC_RD14_03_approves() async {\n        XCTAssertTrue(true)\n    }\n}\n")
    (tmp_path / "t.test.ts").write_text('test("TC-RD14-01 asks", async () => {\n  expect(1).toBe(1);\n});\n\ntest("other", () => {});\n')
    assert pack._snippet(tmp_path, "T.kt", "TC-RD14-04").splitlines() == ["    @Test", "    fun `TC-RD14-04 A second answer`() {", "        val x = 1",
                                                                         "        assertEquals(1, x)", "    }"]
    assert pack._snippet(tmp_path, "T.swift", "TC-RD14-03").splitlines()[-1] == "    }"
    assert "other" not in pack._snippet(tmp_path, "t.test.ts", "TC-RD14-01")


def test_the_agents_and_their_references_exist_and_the_lanes_name_them():
    for name, skill in (("qz-mobile-developer", "qz-fullstack"), ("qz-mobile-tester", "qz-ui-testing")):
        text = (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8")
        assert text.startswith(f"---\nname: {name}\ndescription: ") and f"qz-aidlc:{skill}" in text and "references/mobile.md" in text
        ref = (ROOT / "skills" / skill / "references" / "mobile.md").read_text(encoding="utf-8")
        assert "Kotlin" in ref or "JUnit" in ref
        assert "references/mobile.md" in (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
    assert "qz-mobile-developer" in (ROOT / "skills" / "qz" / "lanes" / "deliver.md").read_text(encoding="utf-8")
    assert "qz-mobile-tester" in (ROOT / "skills" / "qz" / "lanes" / "test.md").read_text(encoding="utf-8")
    dev = (ROOT / "skills" / "qz-fullstack" / "references" / "mobile.md").read_text(encoding="utf-8")
    for lang in ("Kotlin", "Java", "Swift", "Objective-C", "TypeScript", "JavaScript"):
        assert lang in dev, lang


def test_the_device_workflows_pin_what_they_download_and_spare_macos_minutes():
    rn = (ROOT / "templates" / "mobile" / "react-native" / ".github" / "workflows" / "e2e-android.yml").read_text(encoding="utf-8")
    assert "workflow_dispatch:" in rn and "pull_request" not in rn and 'MAESTRO_VERSION: "' in rn and "sha256sum -c" in rn and "| bash" not in rn
    ios = (ROOT / "templates" / "mobile" / "ios" / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "if: github.event_name != 'pull_request'" in ios and "runs-on: macos-" in ios
    wrapper = (ROOT / "templates" / "mobile" / "android" / "gradle" / "wrapper" / "gradle-wrapper.properties").read_text(encoding="utf-8")
    assert re.search(r"distributionSha256Sum=[0-9a-f]{64}", wrapper)


def test_ci_runs_each_mobile_app_on_its_own():
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "\n  mobile:" in ci and "build mobile react-native" in ci and "build mobile android" in ci and "build mobile ios" in ci
    assert ci.count("Test suite PASS: 10/10") >= 3


def test_ci_keeps_the_mobile_apps_downloads_between_runs():
    """The mobile job downloads npm packages and Gradle's dependencies from public registries. On the run after 1.14.1's
    release it failed twice with no fault in the code: Maven Central answered 429, then npm's registry dropped the
    connection. Kept between runs, a download is not asked for again until the app's own lock or Gradle files change."""
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    job = ci.split("\n  mobile:\n", 1)[1].split("\n  mobile-deskkit:", 1)[0]
    assert "cache: npm" in job
    assert "cache-dependency-path: plugins/qz-aidlc/templates/mobile/react-native/package-lock.json" in job
    assert "actions/cache@v4" in job and "~/.gradle/caches" in job and "~/.gradle/wrapper" in job
    assert "hashFiles('plugins/qz-aidlc/templates/mobile/android/**/*.gradle.kts'" in job
    assert "gradle-wrapper.properties" in job and "libs.versions.toml" in job
    # the key is made from files the Studio ships, so each path in it has to exist
    for f in ("react-native/package-lock.json", "android/gradle/wrapper/gradle-wrapper.properties", "android/gradle/libs.versions.toml",
              "android/build.gradle.kts", "android/settings.gradle.kts"):
        assert (ROOT / "templates" / "mobile" / f).is_file(), f
