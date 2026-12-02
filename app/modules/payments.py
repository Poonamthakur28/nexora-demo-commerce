import logging
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.faults import is_enabled
from app.core.metrics import PAYMENT_FAILURES
from app.modules.payment_config import DEFAULT_PAYMENT_CONFIG, describe_config

log = logging.getLogger(__name__)
router = APIRouter(prefix="/payments", tags=["payments"])

# In-memory idempotency store for local demo recovery validation only.
_IDEMPOTENCY_CACHE: dict[str, dict] = {}


class ChargeRequest(BaseModel):
    order_id: str
    amount: float = Field(gt=0)
    idempotency_key: str | None = None


@router.get("/config")
def payment_config():
    return describe_config(DEFAULT_PAYMENT_CONFIG)


def _authorize(order_id: str, amount: float, idempotency_key: str | None) -> dict:
    payload = {
        "payment_id": f"pay-{order_id}",
        "status": "authorized",
        "amount": amount,
        "idempotency_key": idempotency_key,
        "config": describe_config(DEFAULT_PAYMENT_CONFIG),
    }
    if idempotency_key:
        _IDEMPOTENCY_CACHE[idempotency_key] = payload
    return payload


@router.post("/charge")
def charge(body: ChargeRequest):
    cfg = DEFAULT_PAYMENT_CONFIG
    if body.idempotency_key and body.idempotency_key in _IDEMPOTENCY_CACHE:
        return _IDEMPOTENCY_CACHE[body.idempotency_key]

    if cfg.idempotency_required and not body.idempotency_key:
        raise HTTPException(400, "idempotency_key is required")

    if is_enabled("payment_timeout"):
        # Fixed behaviour: bounded retries with backoff; authorize after budget.
        for attempt in range(1, cfg.max_retries + 1):
            time.sleep(cfg.backoff_seconds)
            if attempt < cfg.max_retries:
                PAYMENT_FAILURES.inc()
                log.info(
                    "payment retry after simulated dependency delay",
                    extra={"operation": "payment_retry", "endpoint": "/payments/charge"},
                )
                continue
            return _authorize(body.order_id, body.amount, body.idempotency_key)

    return _authorize(body.order_id, body.amount, body.idempotency_key)
