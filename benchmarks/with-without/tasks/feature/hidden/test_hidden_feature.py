"""Hidden tests: run after the session, never shown to the agent."""
import subprocess
import sys

import pytest

from orders.cli import main


def ids(out: str) -> list[str]:
    return [line.split()[0] for line in out.splitlines() if line.strip()]


def test_only_the_status_asked_for(capsys):
    assert main(["--file", "orders.json", "--status", "shipped"]) == 0
    assert ids(capsys.readouterr().out) == ["ORD-1001", "ORD-1004"]
    assert main(["--file", "orders.json", "--status", "refunded"]) == 0
    assert ids(capsys.readouterr().out) == ["ORD-1003"]


def test_without_the_option_every_order(capsys):
    assert main(["--file", "orders.json"]) == 0
    assert len(ids(capsys.readouterr().out)) == 5


def test_an_unknown_status_exits_2_naming_the_allowed_ones():
    r = subprocess.run([sys.executable, "-m", "orders.cli", "--file", "orders.json", "--status", "lost"],
                       capture_output=True, text=True)
    assert r.returncode == 2 and r.stdout == ""
    for s in ("shipped", "pending", "refunded"):
        assert s in r.stderr
