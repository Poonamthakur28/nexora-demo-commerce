from fastapi.testclient import TestClient

from app.main import app
from scripts.simulate_incident import run_incident


def test_simulate_payment_timeout_bounded(client):
    report = run_incident(
        "payment_timeout",
        duration=1.0,
        rate=2.0,
        max_requests=2,
        transport=client,
        cleanup=True,
    )
    assert report.cleaned_up is True
    assert 1 <= len(report.requests) <= 2
    # Remediated path: bounded retries authorize (200). Main still asserts 504.
    assert all(r.status_code == 200 for r in report.requests)
    # Fault must be disabled after cleanup.
    healthy = client.post("/payments/charge", json={"order_id": "after", "amount": 1})
    assert healthy.status_code == 200


def test_simulate_tax_failure_and_recovery(client):
    failing = run_incident(
        "tax_failure",
        duration=1.0,
        rate=2.0,
        max_requests=1,
        transport=client,
        cleanup=True,
    )
    assert failing.requests[0].status_code == 500

    recovered = run_incident(
        "recovery",
        duration=1.0,
        rate=1.0,
        max_requests=4,
        transport=client,
        cleanup=True,
    )
    statuses = {r.status_code for r in recovered.requests}
    assert 500 not in statuses
    assert 200 in statuses


def test_simulate_requires_known_scenario():
    try:
        run_incident("not_a_real_scenario", transport=TestClient(app))
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "unknown scenario" in str(exc)
