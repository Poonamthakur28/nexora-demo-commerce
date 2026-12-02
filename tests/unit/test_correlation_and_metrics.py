def test_correlation_id_generated_when_missing(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers.get("x-request-id")
    assert response.headers.get("x-correlation-id")
    assert response.json()["request_id"] == response.headers["x-request-id"]


def test_correlation_id_propagated_from_client(client):
    response = client.get(
        "/health",
        headers={"x-request-id": "req-demo-1", "x-correlation-id": "corr-demo-1"},
    )
    assert response.status_code == 200
    assert response.headers["x-request-id"] == "req-demo-1"
    assert response.headers["x-correlation-id"] == "corr-demo-1"


def test_metrics_expose_extended_series(client):
    client.get("/health")
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    body = metrics.text
    for series in (
        "commerce_http_requests_total",
        "commerce_http_request_duration_seconds",
        "commerce_http_errors_total",
        "commerce_order_failures_total",
        "commerce_inventory_failures_total",
        "commerce_db_query_duration_seconds",
        "commerce_db_connections_in_use",
        "commerce_checkouts_total",
        "commerce_auth_denials_total",
    ):
        assert series in body
