"""Optional OpenTelemetry setup.

Disabled by default. Activates when OTEL_EXPORTER_OTLP_ENDPOINT is set, or when
a test/custom span_exporter is passed to configure_otel().
"""
from __future__ import annotations

import logging
from typing import Any

from app.core.config import settings

log = logging.getLogger(__name__)

_OTEL_ACTIVE = False
_TRACER_PROVIDER = None


def is_otel_active() -> bool:
    return _OTEL_ACTIVE


def get_current_trace_id() -> str:
    """Return the active W3C trace id hex, or empty string when OTel is off."""
    if not _OTEL_ACTIVE:
        return ""
    try:
        from opentelemetry import trace

        span = trace.get_current_span()
        ctx = span.get_span_context()
        if ctx is None or not ctx.is_valid:
            return ""
        return format(ctx.trace_id, "032x")
    except Exception:
        return ""


def get_current_span_id() -> str:
    if not _OTEL_ACTIVE:
        return ""
    try:
        from opentelemetry import trace

        span = trace.get_current_span()
        ctx = span.get_span_context()
        if ctx is None or not ctx.is_valid:
            return ""
        return format(ctx.span_id, "016x")
    except Exception:
        return ""


def annotate_current_span(**attributes: Any) -> None:
    """Attach attributes to the current span when OTel is active."""
    if not _OTEL_ACTIVE:
        return
    try:
        from opentelemetry import trace

        span = trace.get_current_span()
        if span is None or not span.get_span_context().is_valid:
            return
        for key, value in attributes.items():
            if value is None or value == "":
                continue
            span.set_attribute(key, value)
    except Exception:
        return


def configure_otel(app, span_exporter=None) -> bool:
    """Instrument FastAPI (+ SQLAlchemy when available).

    Returns True when instrumentation was activated.
    """
    global _OTEL_ACTIVE, _TRACER_PROVIDER

    endpoint = settings.otel_exporter_otlp_endpoint
    if not endpoint and span_exporter is None:
        _OTEL_ACTIVE = False
        return False

    try:
        from opentelemetry import trace
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor
    except ImportError:
        log.warning("OTel configured but optional packages are missing")
        _OTEL_ACTIVE = False
        return False

    resource = Resource.create(
        {
            "service.name": settings.otel_service_name,
            "service.version": settings.app_version,
            "deployment.environment": settings.app_env,
            "deployment.version": settings.app_version,
        }
    )
    provider = TracerProvider(resource=resource)

    if span_exporter is not None:
        provider.add_span_processor(SimpleSpanProcessor(span_exporter))
    else:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        # Accept either full path or base collector URL.
        export_endpoint = endpoint
        if endpoint and not endpoint.rstrip("/").endswith("/v1/traces"):
            export_endpoint = endpoint.rstrip("/") + "/v1/traces"
        provider.add_span_processor(
            BatchSpanProcessor(OTLPSpanExporter(endpoint=export_endpoint))
        )

    trace.set_tracer_provider(provider)
    _TRACER_PROVIDER = provider

    # Avoid double-instrumentation in reload/test scenarios.
    try:
        FastAPIInstrumentor.instrument_app(
            app,
            excluded_urls="health,ready,metrics",
        )
    except Exception as exc:
        log.warning("FastAPI instrumentation skipped: %s", exc)

    _instrument_sqlalchemy()
    _OTEL_ACTIVE = True
    log.info(
        "OpenTelemetry instrumentation active",
        extra={"endpoint": endpoint or "in-process-exporter", "operation": "configure_otel"},
    )
    return True


def _instrument_sqlalchemy() -> None:
    try:
        from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

        from app.db.database import engine

        SQLAlchemyInstrumentor().instrument(engine=engine)
    except ImportError:
        log.info("SQLAlchemy OTel instrumentation package not installed; skipping")
    except Exception as exc:
        log.warning("SQLAlchemy instrumentation skipped: %s", exc)


def shutdown_otel() -> None:
    global _OTEL_ACTIVE, _TRACER_PROVIDER
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.uninstrument_app(
            __import__("app.main", fromlist=["app"]).app
        )
    except Exception:
        pass
    try:
        from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

        SQLAlchemyInstrumentor().uninstrument()
    except Exception:
        pass
    if _TRACER_PROVIDER is not None:
        try:
            _TRACER_PROVIDER.shutdown()
        except Exception:
            pass
    _TRACER_PROVIDER = None
    _OTEL_ACTIVE = False
