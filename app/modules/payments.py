import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.faults import is_enabled
from app.core.metrics import PAYMENT_FAILURES
from app.modules.payment_config import DEFAULT_PAYMENT_CONFIG, describe_config

router = APIRouter(prefix="/payments", tags=["payments"])


class ChargeRequest(BaseModel):
    order_id: str
    amount: float = Field(gt=0)
    idempotency_key: str | None = None


@router.get("/config")
def payment_config():
    return describe_config(DEFAULT_PAYMENT_CONFIG)


@router.post("/charge")
def charge(body: ChargeRequest):
    cfg = DEFAULT_PAYMENT_CONFIG
    if is_enabled("payment_timeout"):
        # Intentional reliability defect: sleep beyond the configured timeout budget
        # and fail without honouring retries from PaymentRetryConfig.
        PAYMENT_FAILURES.inc()
        time.sleep(max(cfg.timeout_seconds * 5, 2.5))
        raise HTTPException(504, "simulated payment dependency timeout")
    return {
        "payment_id": f"pay-{body.order_id}",
        "status": "authorized",
        "amount": body.amount,
        "idempotency_key": body.idempotency_key,
        "config": describe_config(cfg),
    }
