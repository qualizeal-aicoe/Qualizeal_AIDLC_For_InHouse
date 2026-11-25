"""orders: list the orders in a file. `python -m orders.cli --file orders.json`"""
import argparse
import json
import sys
from pathlib import Path


def load(path: str) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="orders", description="List the orders in a file.")
    ap.add_argument("--file", default="orders.json")
    a = ap.parse_args(argv)
    for o in load(a.file):
        print(f"{o['id']}  {o['status']:<9} {o['total']:>8.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
