"""qz build mobile <react-native|android|ios> <dest> [--name N] [--app-id ID] [--no-kit]

A mobile client of an agent's HTTP interface: the Refund Desk on a phone, with story RD-14's test cases, tests named by
case, CI and the Studio's kit for `qz test pack` and `qz mobile check`. The app holds no key and calls no model."""
from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

from ..lanekit import record, slug
from ..util import studio_home

ROOT = studio_home() / "templates" / "mobile"
TEXT = {".py", ".ts", ".tsx", ".js", ".json", ".md", ".yml", ".yaml", ".txt", ".toml", ".kt", ".kts", ".java", ".swift", ".xml",
        ".plist", ".h", ".m", ".properties", ".pro", ".example", ".gitignore", ""}
SKIP = shutil.ignore_patterns("node_modules", ".gradle", "build", ".build", ".swiftpm", "reports", "*.xcodeproj")
APP_ID = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")


def platforms() -> dict[str, dict]:
    return json.loads((ROOT / "mobile.json").read_text(encoding="utf-8"))


def new(platform: str, dest: Path, name: str, app_id: str = "", kit: bool = True) -> dict:
    meta = platforms().get(platform)
    if not meta:
        raise SystemExit(f"Unknown platform '{platform}'. Choose one of: {', '.join(platforms())}")
    if dest.exists() and any(dest.iterdir()):
        raise SystemExit(f"{dest} is not empty; choose a new folder")
    sl = slug(name)
    app_id = app_id or "com.qualizeal." + re.sub(r"[^a-z0-9]", "", sl.lower())
    if not APP_ID.match(app_id):
        raise SystemExit(f"'{app_id}' is not an application id: lowercase words joined by dots, such as com.example.desk")
    shutil.copytree(ROOT / platform, dest, ignore=SKIP)
    shutil.copytree(ROOT / "_shared", dest, dirs_exist_ok=True)
    subs = {"__NAME__": name, "__SLUG__": sl, "__APP_ID__": app_id, "__TEST_CMD__": meta["test_cmd"], "__VERIFIED__": meta["verified"],
            "__UI_SCRIPT__": meta["ui_script"], "__CLIENT_SCRIPT__": meta["client_script"]}
    for p in dest.rglob("*"):
        if p.is_file() and (p.suffix in TEXT or p.name.startswith(".")) and p.suffix not in (".jar",):
            t = p.read_text(encoding="utf-8")
            n = t
            for k, v in subs.items():
                n = n.replace(k, v)
            if n != t:
                p.write_text(n, encoding="utf-8")
    for exe in ("gradlew",):
        if (dest / exe).is_file():
            (dest / exe).chmod(0o755)
    vend = None
    if kit:
        from ..vendor.cli import apply
        vend = apply(dest, "ci")
    return {"platform": platform, "dest": str(dest), "name": name, "app_id": app_id, "kit": vend, "verified": meta["verified"], "next": meta["next"]}


def main(rest: list[str]) -> None:
    ap = argparse.ArgumentParser(prog="qz build mobile", description=__doc__.splitlines()[0])
    ap.add_argument("platform", nargs="?", help="react-native, android or ios (leave out to list them)")
    ap.add_argument("dest", nargs="?")
    ap.add_argument("--name", default="")
    ap.add_argument("--app-id", default="", help="the bundle or application id, such as com.example.desk")
    ap.add_argument("--no-kit", action="store_true")
    a = ap.parse_args(rest)
    if not a.platform or not a.dest:
        for k, m in platforms().items():
            print(f"{k}\n    {m['title']}: {m['summary']}\n    {m['verified']}")
        return
    dest = Path(a.dest).resolve()
    r = new(a.platform, dest, a.name or dest.name.replace("-", " ").title(), a.app_id, not a.no_kit)
    print(f"Created {r['dest']} ({r['platform']}, {r['app_id']}).")
    if r["kit"]:
        print(f"  Engineering kit vendored to .claude/qz/ ({r['kit']['files']} files) for qz test pack and qz mobile check.")
    print(f"  {r['verified']}")
    print("  Next:")
    for s in r["next"]:
        print("    - " + s)
    record("mobile-scaffold", str(dest), "scaffold", platform=a.platform)
