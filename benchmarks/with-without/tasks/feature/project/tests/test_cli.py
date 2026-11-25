from orders.cli import main


def test_lists_every_order(capsys):
    assert main(["--file", "orders.json"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 5 and out[0].startswith("ORD-1001")
