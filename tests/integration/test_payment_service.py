from app.core.faults import disable, enable


def test_payment_config_endpoint(client):
    response = client.get("/payments/config")
    assert response.status_code == 200
    assert "timeout_seconds" in response.json()


def test_payment_timeout_still_reproduces_with_config(client):
    enable("payment_timeout")
    try:
        response = client.post(
            "/payments/charge",
            json={"order_id": "pay-svc", "amount": 10, "idempotency_key": "idem-1"},
        )
        assert response.status_code == 504
    finally:
        disable("payment_timeout")
