def test_checkout_empty_cart(client):
    client.delete("/cart/items/sku-coffee")
    client.delete("/cart/items/sku-mug")
    response = client.post("/checkout", json={"cart_id": "checkout-empty"})
    assert response.status_code == 400
    assert "empty" in response.json()["detail"]


def test_checkout_preview_and_commit(client):
    cart_id = "checkout-happy"
    client.delete(f"/cart/items/sku-coffee?cart_id={cart_id}")
    added = client.post(
        "/cart/items",
        json={"cart_id": cart_id, "product_id": "sku-coffee", "quantity": 1},
    )
    assert added.status_code == 200

    preview = client.post("/checkout/preview", json={"cart_id": cart_id})
    assert preview.status_code == 200
    preview_body = preview.json()
    assert preview_body["subtotal"] > 0
    assert preview_body["total"] > preview_body["subtotal"]
    assert preview_body["mutable"] is False

    # Preview must not clear the cart.
    cart = client.get(f"/cart?cart_id={cart_id}")
    assert len(cart.json()) == 1

    committed = client.post(
        "/checkout",
        json={"cart_id": cart_id, "customer_email": "demo@example.com"},
    )
    assert committed.status_code == 200
    body = committed.json()
    assert body["order_id"]
    assert body["status"] == "checked_out"
    assert body["total"] == preview_body["total"]
    assert body["customer_email"] == "demo@example.com"

    emptied = client.get(f"/cart?cart_id={cart_id}")
    assert emptied.json() == []

    order = client.get(f"/orders/{body['order_id']}")
    assert order.status_code == 200
    assert order.json()["status"] == "checked_out"


def test_checkout_insufficient_inventory(client, operator_headers):
    cart_id = "checkout-oos"
    client.delete(f"/cart/items/sku-mug?cart_id={cart_id}")
    # Force stock below requested quantity via inventory API.
    client.patch("/inventory/sku-mug", json={"quantity": 1}, headers=operator_headers)
    client.post(
        "/cart/items",
        json={"cart_id": cart_id, "product_id": "sku-mug", "quantity": 1},
    )
    # Patch stock to 0 while item remains in cart.
    client.patch("/inventory/sku-mug", json={"quantity": 0}, headers=operator_headers)
    response = client.post("/checkout", json={"cart_id": cart_id})
    assert response.status_code == 409
    assert "insufficient inventory" in response.json()["detail"]
    # Restore stock for other tests.
    client.patch("/inventory/sku-mug", json={"quantity": 30}, headers=operator_headers)
    client.delete(f"/cart/items/sku-mug?cart_id={cart_id}")
