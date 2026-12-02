from scripts.common import (
    MAX_DURATION_SECONDS,
    MAX_RATE_PER_SECOND,
    MAX_REQUESTS,
    clamp_bounds,
    parse_metrics,
    metric_sum,
)


def test_clamp_bounds_enforces_caps():
    duration, rate, max_requests = clamp_bounds(9999, 9999, 9999)
    assert duration == MAX_DURATION_SECONDS
    assert rate == MAX_RATE_PER_SECOND
    assert max_requests == MAX_REQUESTS


def test_clamp_bounds_enforces_minimums():
    duration, rate, max_requests = clamp_bounds(0, 0, 0)
    assert duration >= 0.1
    assert rate >= 0.1
    assert max_requests >= 1


def test_parse_metrics_and_sum():
    text = """
# HELP commerce_payment_failures_total Payment failures
# TYPE commerce_payment_failures_total counter
commerce_payment_failures_total 3.0
commerce_http_errors_total{method="POST",path="/orders",status="500"} 2.0
"""
    metrics = parse_metrics(text)
    assert metrics["commerce_payment_failures_total"] == 3.0
    assert metric_sum(metrics, "commerce_http_errors_total") == 2.0
