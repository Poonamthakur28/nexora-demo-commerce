import json
import logging
import sys
from datetime import UTC, datetime

from app.core.config import settings
from app.core.correlation import get_correlation_id, get_request_id


class JsonFormatter(logging.Formatter):
    def format(self, record):
        data = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "service": settings.otel_service_name,
            "environment": settings.app_env,
            "deployment_version": settings.app_version,
        }
        request_id = getattr(record, "request_id", None) or get_request_id()
        correlation_id = getattr(record, "correlation_id", None) or get_correlation_id()
        if request_id:
            data["request_id"] = request_id
        if correlation_id:
            data["correlation_id"] = correlation_id

        # Prefer explicit record attribute; otherwise pull from active OTel span.
        trace_id = getattr(record, "trace_id", None)
        if not trace_id:
            try:
                from app.core.telemetry import get_current_trace_id

                trace_id = get_current_trace_id()
            except Exception:
                trace_id = ""
        if trace_id:
            data["trace_id"] = trace_id

        for key in ("scenario", "order_id", "product_id", "endpoint", "operation", "span_id"):
            if hasattr(record, key):
                value = getattr(record, key)
                if value not in (None, ""):
                    data[key] = value
        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)
        return json.dumps(data, default=str)


def configure_logging():
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)
