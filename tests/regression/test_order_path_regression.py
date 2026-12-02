"""Regression: normal order path stays fast/correct when slow_order_processing is off."""


def test_normal_order_unaffected_by_disabled_slow_flag(client):
    cart_id = "reg-order"
    client.delete(f"/cart/items/sku-coffee?cart_id={cart_id}")
    client.post(
        "/cart/items",
        json={"cart_id": cart_id, "product_id": "sku-coffee", "quantity": 1},
    )
    response = client.post("/orders", json={"cart_id": cart_id})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "created"
    assert body["total"] > body["subtotal"]
