def test_checkout_rejects_invalid_email(client):
    cart_id = "checkout-bad-email"
    client.delete(f"/cart/items/sku-coffee?cart_id={cart_id}")
    client.post(
        "/cart/items",
        json={"cart_id": cart_id, "product_id": "sku-coffee", "quantity": 1},
    )
    response = client.post(
        "/checkout",
        json={"cart_id": cart_id, "customer_email": "not-an-email"},
    )
    assert response.status_code == 400
    assert "invalid" in response.json()["detail"]


def test_checkout_accepts_notes(client):
    cart_id = "checkout-notes"
    client.delete(f"/cart/items/sku-coffee?cart_id={cart_id}")
    client.post(
        "/cart/items",
        json={"cart_id": cart_id, "product_id": "sku-coffee", "quantity": 1},
    )
    response = client.post(
        "/checkout",
        json={
            "cart_id": cart_id,
            "customer_email": "ok@example.com",
            "notes": "gift wrap",
        },
    )
    assert response.status_code == 200
    assert response.json()["notes"] == "gift wrap"
    assert response.json()["item_count"] >= 1
