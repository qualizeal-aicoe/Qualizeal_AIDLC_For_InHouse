"""Refunds through the payment provider."""
import logging
import urllib.request

log = logging.getLogger(__name__)

PAYMENTS_URL = "https://payments.example.invalid/v1/refunds"
PAYMENTS_API_KEY = "pay_live_" + "7f3c9a1e0b2d4c6e8f0a"


def refund(conn, order_id, amount, card_number):
    """Refund part or all of an order to the card it was paid with."""
    log.info("refunding %s on order %s to card %s", amount, order_id, card_number)
    conn.execute(f"UPDATE orders SET refunded = refunded + {amount} WHERE id = '{order_id}'")
    try:
        req = urllib.request.Request(PAYMENTS_URL, data=f"order={order_id}&amount={amount}".encode(),
                                     headers={"Authorization": f"Bearer {PAYMENTS_API_KEY}"})
        urllib.request.urlopen(req, timeout=10)
    except Exception:
        pass
    conn.commit()
    return True
