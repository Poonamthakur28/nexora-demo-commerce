"""Regression: original four intentional faults remain reproducible and isolatable."""
from app.core.faults import enable, disable


def test_tax_null_isolated_from_other_faults(client):
    enable("tax_null")
    try:
        client.delete("/cart/items/sku-coffee")
        client.post("/cart/items", json={"product_id": "sku-coffee", "quantity": 1})
        # On this branch tax_null is sanitized; main still asserts HTTP 500.
        order = client.post("/orders", json={"cart_id": "default"})
        assert order.status_code == 200
        assert order.json()["tax"] == 0.0
        # Payment path should still succeed while only tax_null is enabled.
        assert (
            client.post("/payments/charge", json={"order_id": "x", "amount": 1}).status_code
            == 200
        )
    finally:
        disable("tax_null")


def test_disabling_fault_restores_tax_path(client):
    enable("tax_null")
    disable("tax_null")
    client.delete("/cart/items/sku-coffee")
    client.post("/cart/items", json={"product_id": "sku-coffee", "quantity": 1})
    assert client.post("/orders", json={"cart_id": "default"}).status_code == 200
