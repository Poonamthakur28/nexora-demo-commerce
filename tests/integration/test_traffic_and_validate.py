from scripts.generate_test_traffic import generate_traffic
from scripts.validate_scenarios import validate_all, validate_scenario


def test_generate_browse_traffic_bounded(client):
    report = generate_traffic(
        "browse",
        duration=0.5,
        rate=2.0,
        max_requests=2,
        transport=client,
    )
    assert report.cleaned_up is True
    assert len(report.requests) >= 2
    assert all(r.status_code == 200 for r in report.requests)
    assert all(r.correlation_id for r in report.requests)


def test_generate_payments_traffic(client):
    report = generate_traffic(
        "payments",
        duration=0.5,
        rate=2.0,
        max_requests=2,
        transport=client,
    )
    assert all(r.status_code == 200 for r in report.requests)


def test_validate_correlation(client):
    report = validate_scenario("correlation", transport=client)
    assert report.ok
    assert "val-corr" in report.correlation_ids


def test_validate_payment_timeout_and_recovery(client):
    report = validate_scenario("payment_timeout", transport=client)
    assert report.ok


def test_validate_all_scenarios(client):
    reports = validate_all(transport=client)
    failed = [r.scenario for r in reports if not r.ok]
    assert failed == [], f"failed validations: {failed}"
