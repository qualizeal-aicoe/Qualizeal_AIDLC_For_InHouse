import pytest

from orders.cli import main


def test_status_filters(capsys):
    assert main(["--file", "orders.json", "--status", "pending"]) == 0
    assert [ln.split()[0] for ln in capsys.readouterr().out.splitlines()] == ["ORD-1002", "ORD-1005"]


def test_unknown_status_exits_2():
    with pytest.raises(SystemExit) as e:
        main(["--file", "orders.json", "--status", "lost"])
    assert e.value.code == 2
