import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.faults import is_enabled
from app.core.metrics import PAYMENT_FAILURES

router = APIRouter(prefix="/payments", tags=["payments"])

class ChargeRequest(BaseModel):
    order_id: str
    amount: float = Field(gt=0)

@router.post("/charge")
def charge(body: ChargeRequest):
    if is_enabled("payment_timeout"):
        PAYMENT_FAILURES.inc()
        time.sleep(2.5)
        raise HTTPException(504, "simulated payment dependency timeout")
    return {"payment_id": f"pay-{body.order_id}", "status": "authorized", "amount": body.amount}
