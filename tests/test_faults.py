from app.core.faults import enable, disable


def test_normal_order_flow(client):
    client.delete("/cart/items/sku-coffee")
    add = client.post(
        "/cart/items",
        json={"product_id": "sku-coffee", "quantity": 1},
    )
    assert add.status_code == 200

    order = client.post("/orders", json={"cart_id": "default"})
    assert order.status_code == 200
    assert order.json()["total"] > order.json()["subtotal"]


def test_tax_fault_reproduces_500(client):
    enable("tax_null")
    try:
        client.delete("/cart/items/sku-coffee")
        client.post(
            "/cart/items",
            json={"product_id": "sku-coffee", "quantity": 1},
        )
        response = client.post("/orders", json={"cart_id": "default"})
        assert response.status_code == 500
    finally:
        disable("tax_null")


def test_inventory_fault_reproduces_500(client):
    enable("inventory_keyerror")
    try:
        response = client.post(
            "/cart/items",
            json={"product_id": "sku-missing-stock", "quantity": 1},
        )
        assert response.status_code == 500
    finally:
        disable("inventory_keyerror")


def test_payment_timeout_reproduces_504(client):
    enable("payment_timeout")
    try:
        response = client.post(
            "/payments/charge",
            json={"order_id": "test", "amount": 10},
        )
        assert response.status_code == 504
    finally:
        disable("payment_timeout")
