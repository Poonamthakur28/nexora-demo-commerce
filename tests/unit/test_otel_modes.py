"""OpenTelemetry enabled/disabled behaviour without requiring a collector."""
from app.core.logging import JsonFormatter
from app.core.telemetry import configure_otel, get_current_trace_id, is_otel_active, shutdown_otel
from app.main import app


def test_otel_disabled_by_default():
    shutdown_otel()
    assert is_otel_active() is False
    assert get_current_trace_id() == ""


def test_otel_enabled_with_inmemory_exporter():
    try:
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    except ImportError:
        import pytest

        pytest.skip("opentelemetry-sdk not installed")

    shutdown_otel()
    exporter = InMemorySpanExporter()
    active = configure_otel(app, span_exporter=exporter)
    assert active is True
    assert is_otel_active() is True
    try:
        from fastapi.testclient import TestClient

        with TestClient(app) as client:
            response = client.get("/products")
            assert response.status_code == 200
            # Spans should have been recorded for the request path.
            spans = exporter.get_finished_spans()
            assert len(spans) >= 1
    finally:
        shutdown_otel()


def test_json_formatter_includes_service_and_env():
    formatter = JsonFormatter()
    record = __import__("logging").LogRecord(
        name="test",
        level=__import__("logging").INFO,
        pathname=__file__,
        lineno=1,
        msg="hello",
        args=(),
        exc_info=None,
    )
    payload = __import__("json").loads(formatter.format(record))
    assert payload["service"]
    assert payload["environment"]
    assert payload["deployment_version"]
