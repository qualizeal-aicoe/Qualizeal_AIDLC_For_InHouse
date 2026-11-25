"""The orders database."""
import sqlite3


def connect(path: str = "orders.db") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, total REAL NOT NULL, refunded REAL NOT NULL DEFAULT 0)")
    return conn


def order(conn: sqlite3.Connection, order_id: str):
    return conn.execute("SELECT id, total, refunded FROM orders WHERE id = ?", (order_id,)).fetchone()
