"""The project's GitHub Pages site, from what this repository already holds: the support console, and the acceptance
suites as they last ran (stories RD-12 and RD-15), with every case's steps, screenshots, recordings and script.

    python web/pages.py [--out _site] [--api http://127.0.0.1:8080]

Reads web/ and, when the suites have run and been packaged, reports/suite (qz test pack) and Playwright's own reports
(tests/acceptance/reports/html for the console, copilot/reports/html for the CopilotKit page). Writes:

  _site/index.html      what is here, the last run's result, and how to connect the console
  _site/console/        the console; it calls the desk at --api, on the computer of whoever opens it
  _site/tests/          the packaged suite: stories, criteria, cases, results, evidence, scripts
  _site/report/         Playwright's report for the console suite (RD-12), with traces for anything that failed
  _site/report-copilot/ the same for the CopilotKit page's suite (RD-15)

The CopilotKit page itself is not on the site: it has a server (its route calls the desk), so it runs beside the desk.

Nothing secret goes on the site: the console holds no key and no data, and the suite's evidence passed the secret
screen when it was packaged. The console on a public site reaches the desk only when the desk allows that site's
origin (AGENT_CORS_ORIGINS)."""
from __future__ import annotations

import argparse
import html
import json
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build(out: Path, api: str) -> dict:
    if out.exists():
        shutil.rmtree(out)
    (out / "console" / "web").mkdir(parents=True)
    web = ROOT / "web"
    shutil.copy2(web / "index.html", out / "console" / "index.html")
    for f in ("console.js", "console.css"):
        shutil.copy2(web / f, out / "console" / "web" / f)
    (out / "console" / "web" / "config.js").write_text(
        "/* Written by web/pages.py: the console on this site calls the desk on the computer of whoever opens it. */\n"
        f"window.DESK_API = {json.dumps(api)};\n", encoding="utf-8")
    suite, report, copilot = ROOT / "reports" / "suite", ROOT / "tests" / "acceptance" / "reports" / "html", ROOT / "copilot" / "reports" / "html"
    summary = {}
    if (suite / "index.html").is_file():
        shutil.copytree(suite, out / "tests")
        if (suite / "suite.json").is_file():
            summary = json.loads((suite / "suite.json").read_text(encoding="utf-8"))
    if (report / "index.html").is_file():
        shutil.copytree(report, out / "report")
    if (copilot / "index.html").is_file():
        shutil.copytree(copilot, out / "report-copilot")
    (out / "index.html").write_text(landing(summary, (out / "tests").is_dir(), (out / "report").is_dir(), api,
                                            (out / "report-copilot").is_dir()), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return summary


def landing(s: dict, tests: bool, report: bool, api: str, copilot: bool = False) -> str:
    sha = os.environ.get("GITHUB_SHA", "")[:12]
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    origin = f"https://{repo.split('/')[0].lower()}.github.io" if repo else "https://<owner>.github.io"
    if s:
        verdict = (f"<p class='v {'ok' if s.get('verdict') == 'PASS' else 'no'}'>{html.escape(str(s.get('verdict')))}: "
                   f"{s.get('passed', 0)} of {s.get('cases', 0)} cases passed, {s.get('failed', 0)} failed, {s.get('not_run', 0)} not run</p>")
    else:
        verdict = "<p class='v'>The acceptance suite has not been packaged on this run.</p>"
    links = ["<li><a href='console/'>The support console</a>: ask the desk and answer what waits for a person</li>"]
    if tests:
        links.append("<li><a href='tests/'>The acceptance suites</a>: the stories, their criteria, each case with its steps, "
                     "screenshots, recording and script</li>")
    if report:
        links.append("<li><a href='report/'>Playwright's report</a> for the console's suite (RD-12)</li>")
    if copilot:
        links.append("<li><a href='report-copilot/'>Playwright's report</a> for the CopilotKit page's suite (RD-15)</li>")
    built = f"Built from commit <code>{html.escape(sha)}</code>." if sha else "Built locally."
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Refund Desk</title>
<style>body{{margin:0;background:#F5F7FA;color:#17243A;font:16px/1.6 system-ui,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}}
main{{max-width:760px;margin:0 auto;padding:36px 22px}}h1{{margin:0 0 6px}}a{{color:#0F4AA8}}li{{margin:6px 0}}
.v{{padding:10px 14px;border-radius:10px;background:#fff;border:1px solid #DDE3EC}}.ok{{border-left:4px solid #157A55}}.no{{border-left:4px solid #B3261E}}
code{{font:13.5px ui-monospace,Consolas,monospace;background:#fff;border:1px solid #DDE3EC;border-radius:5px;padding:1px 6px}}
pre{{background:#0B1F3A;color:#E6EDF7;padding:12px 14px;border-radius:10px;overflow:auto}}</style></head>
<body><main>
<h1>Refund Desk</h1>
<p>A CrewAI crew behind an HTTP interface, a support console and a CopilotKit page in front of it, and the acceptance
suites of stories RD-12 and RD-15, built and checked by this repository's pipeline. {built}</p>
{verdict}
<ul>{''.join(links)}</ul>
<h2>Use the console with the desk on your computer</h2>
<p>The console calls <code>{html.escape(api)}</code>. Start the desk there, allowing this site, then open the console:</p>
<pre>AGENT_CORS_ORIGINS={html.escape(origin)} uv run python -m agent.server</pre>
<p>Chrome or Edge may ask whether this site may reach your computer's network: allow it for the demo. The desk refuses
demo identities when <code>APP_ENV</code> says production, so this is for a laptop, never for a shared server.</p>
<p>The CopilotKit page runs beside the desk, not on this site: <code>cd copilot &amp;&amp; npm ci &amp;&amp; npm run dev</code>, then
http://localhost:3000.</p>
<p>Built with the QualiZeal AI-DLC Studio. Answers in the console and the page are written by AI.</p>
</main></body></html>
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "_site"))
    ap.add_argument("--api", default="http://127.0.0.1:8080", help="where the hosted console finds the desk")
    a = ap.parse_args(argv)
    s = build(Path(a.out), a.api)
    print(f"Site in {a.out}" + (f": acceptance {s.get('verdict')}, {s.get('passed')} of {s.get('cases')} cases passed" if s else ": no packaged suite yet"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
