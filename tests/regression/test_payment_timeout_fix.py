from app.core.faults import disable, enable


def test_payment_timeout_recovers_with_bounded_retries(client):
    enable("payment_timeout")
    try:
        response = client.post(
            "/payments/charge",
            json={"order_id": "recover-1", "amount": 12.5, "idempotency_key": "idem-recover-1"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "authorized"
    finally:
        disable("payment_timeout")


def test_payment_idempotency_returns_same_authorization(client):
    first = client.post(
        "/payments/charge",
        json={"order_id": "idem-order", "amount": 5, "idempotency_key": "idem-same"},
    )
    second = client.post(
        "/payments/charge",
        json={"order_id": "idem-order", "amount": 5, "idempotency_key": "idem-same"},
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["payment_id"] == second.json()["payment_id"]
