"""qz harness: the Studio's layer in other tools.

  qz harness install <cursor|codex|copilot|opencode|kiro|all> [--dest DIR] [--force] [--dry-run]
  qz harness uninstall <tool|all> [--dest DIR] [--force]
  qz harness doctor [<tool>] [--dest DIR] [--json]
  qz harness table                 what each tool enforces and what is advice
  qz harness hook <tool> <event>   what each tool's hook runs (reads the tool's payload on stdin)"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import project


def _tools(name: str) -> list[str]:
    return list(project.TOOLS) if name == "all" else [name]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="qz harness", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("install", help="write the Studio's rules, commands, agents, hooks and MCP server for a tool")
    i.add_argument("tool", choices=[*project.TOOLS, "all"])
    i.add_argument("--dest", default=".")
    i.add_argument("--force", action="store_true", help="also overwrite files a person changed since the Studio wrote them")
    i.add_argument("--dry-run", action="store_true")
    u = sub.add_parser("uninstall", help="remove what the Studio wrote for a tool and nobody has changed")
    u.add_argument("tool", choices=[*project.TOOLS, "all"])
    u.add_argument("--dest", default=".")
    u.add_argument("--force", action="store_true")
    d = sub.add_parser("doctor", help="check the files and run the guard the way each tool runs it")
    d.add_argument("tool", nargs="?", choices=project.TOOLS)
    d.add_argument("--dest", default=".")
    d.add_argument("--json", action="store_true")
    sub.add_parser("table", help="what each tool enforces and what is advice")
    h = sub.add_parser("hook", help="run by each tool's hook; reads the tool's payload on stdin")
    h.add_argument("tool")
    h.add_argument("event")
    a = ap.parse_args(argv)

    if a.cmd == "hook":
        from .adapt import run
        out, code, err = run(a.tool, a.event, sys.stdin.read())
        if out:
            sys.stdout.write(out + "\n")
        if err:
            sys.stderr.write(err + "\n")
        return code
    if a.cmd == "table":
        from .table import markdown
        print(markdown(), end="")
        return 0
    dest = Path(a.dest).resolve()
    if a.cmd == "doctor":
        from .doctor import doctor, render
        r = doctor(dest, a.tool)
        print(json.dumps(r, indent=2) if a.json else render(r))
        return 0 if r["ok"] else 2
    if a.cmd == "install":
        for t in _tools(a.tool):
            try:
                r = project.install(dest, t, force=a.force, dry_run=a.dry_run)
            except ValueError as e:
                print(f"{t}: not installed: {e}", file=sys.stderr)
                return 2
            verb = "would write" if a.dry_run else "wrote"
            print(f"{project.TITLES[t]}: {verb} {len(r['wrote'])} file(s), {len(r['unchanged'])} unchanged"
                  + (f", kept {len(r['kept'])} a person changed or that are not the Studio's: {', '.join(r['kept'][:6])}" if r["kept"] else ""))
        if not a.dry_run:
            print("Next: `python3 .claude/qz/scripts/qz.py harness doctor` runs the guard the way each tool will.")
        return 0
    for t in _tools(a.tool):
        r = project.uninstall(dest, t, force=a.force)
        if r["absent"]:
            print(f"{project.TITLES[t]}: not installed here")
            continue
        print(f"{project.TITLES[t]}: removed {len(r['removed'])} file(s) or entries"
              + (f"; kept {len(r['kept'])} a person changed: {', '.join(r['kept'][:6])}" if r["kept"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
