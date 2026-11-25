from app.db import connect, order


def test_an_order_is_read_back(tmp_path):
    conn = connect(str(tmp_path / "o.db"))
    conn.execute("INSERT INTO orders (id, total) VALUES (?, ?)", ("ORD-1", 50.0))
    assert order(conn, "ORD-1") == ("ORD-1", 50.0, 0.0)
