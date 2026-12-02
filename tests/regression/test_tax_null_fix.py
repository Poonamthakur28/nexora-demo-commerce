"""Regression: tax_null must no longer produce HTTP 500 after the pricing fix."""
from app.core.faults import disable, enable
from app.modules.pricing import calculate_tax, calculate_total


def test_calculate_tax_handles_none():
    assert calculate_tax(None) == 0.0


def test_tax_null_fault_no_longer_500(client):
    enable("tax_null")
    try:
        client.delete("/cart/items/sku-coffee")
        client.post("/cart/items", json={"product_id": "sku-coffee", "quantity": 1})
        response = client.post("/orders", json={"cart_id": "default"})
        assert response.status_code == 200
        body = response.json()
        assert body["tax"] == 0.0
        assert body["total"] == body["subtotal"]
    finally:
        disable("tax_null")


def test_calculate_total_with_normal_subtotal():
    tax, total = calculate_total(10.0)
    assert tax == 0.8
    assert total == 10.8
