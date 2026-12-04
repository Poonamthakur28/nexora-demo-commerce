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
    # On bugfix/tax-calculation, null tax injection is sanitized (no longer 500).
    enable("tax_null")
    try:
        client.delete("/cart/items/sku-coffee")
        client.post(
            "/cart/items",
            json={"product_id": "sku-coffee", "quantity": 1},
        )
        response = client.post("/orders", json={"cart_id": "default"})
        assert response.status_code == 200
        assert response.json()["tax"] == 0.0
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
    # On bugfix/payment-timeout, bounded retries authorize instead of returning 504.
    enable("payment_timeout")
    try:
        response = client.post(
            "/payments/charge",
            json={"order_id": "test", "amount": 10, "idempotency_key": "idem-test"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "authorized"
    finally:
        disable("payment_timeout")


def test_db_session_leak_requires_enable(client):
    """Leak endpoint must refuse to hold connections unless the scenario is enabled."""
    disabled = client.get("/admin/diagnostics/db-leak")
    assert disabled.status_code == 400
    assert "not enabled" in disabled.json()["detail"]


def test_db_session_leak_holds_connection_when_enabled(client):
    enable("db_session_leak")
    try:
        before = client.get("/admin/diagnostics").json()["db_leak_holds"]
        response = client.get("/admin/diagnostics/db-leak")
        assert response.status_code == 200
        body = response.json()
        assert body["held_connections"] == before + 1
        assert body["scenario"] == "db_session_leak"
    finally:
        disable("db_session_leak")
