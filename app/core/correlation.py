"""Request correlation identifiers for logs, metrics and traces."""
from contextvars import ContextVar
from uuid import uuid4

REQUEST_ID_HEADER = "x-request-id"
CORRELATION_ID_HEADER = "x-correlation-id"

_request_id: ContextVar[str] = ContextVar("request_id", default="")
_correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")


def get_request_id() -> str:
    return _request_id.get()


def get_correlation_id() -> str:
    return _correlation_id.get()


def bind_request_ids(request_id: str | None, correlation_id: str | None) -> tuple[str, str]:
    """Resolve inbound IDs or generate new ones; bind to contextvars."""
    rid = (request_id or "").strip() or str(uuid4())
    cid = (correlation_id or "").strip() or rid
    _request_id.set(rid)
    _correlation_id.set(cid)
    return rid, cid
