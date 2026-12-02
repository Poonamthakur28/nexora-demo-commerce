import time

from app.core.faults import disable, enable
from app.modules.payment_config import DEFAULT_PAYMENT_CONFIG
from scripts.common import metric_sum, parse_metrics


def test_payment_timeout_recovers_with_bounded_retries(client):
    cfg = DEFAULT_PAYMENT_CONFIG
    before = parse_metrics(client.get("/metrics").text)
    enable("payment_timeout")
    try:
        started = time.perf_counter()
        response = client.post(
            "/payments/charge",
            json={"order_id": "recover-1", "amount": 12.5, "idempotency_key": "idem-recover-1"},
        )
        elapsed = time.perf_counter() - started
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "authorized"
        assert body["config"]["max_retries"] == cfg.max_retries
        assert body["config"]["backoff_seconds"] == cfg.backoff_seconds
        # Each attempt sleeps backoff_seconds across the full retry budget.
        assert elapsed >= cfg.backoff_seconds * cfg.max_retries
        after = parse_metrics(client.get("/metrics").text)
        pay_delta = metric_sum(after, "commerce_payment_failures_total") - metric_sum(
            before, "commerce_payment_failures_total"
        )
        # Intermediate attempts (all but the last) increment the failure metric.
        assert pay_delta >= max(cfg.max_retries - 1, 1)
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
    assert first.json() == second.json()
