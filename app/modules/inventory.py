import logging
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.auth import DemoPrincipal, require_role
from app.core.metrics import DB_QUERY_DURATION, INVENTORY_FAILURES
from app.db.database import get_db
from app.db.models import Product

log = logging.getLogger(__name__)
router = APIRouter(prefix="/inventory", tags=["inventory"])


class StockUpdate(BaseModel):
    quantity: int = Field(ge=0)


@router.get("/{product_id}")
def get_stock(product_id: str, db: Session = Depends(get_db)):
    started = time.perf_counter()
    item = db.get(Product, product_id)
    DB_QUERY_DURATION.labels("inventory_get").observe(time.perf_counter() - started)
    if item is None:
        INVENTORY_FAILURES.labels("get_missing").inc()
        raise HTTPException(404, "product not found")
    return {"product_id": item.id, "available": item.stock}


@router.patch("/{product_id}")
def update_stock(
    product_id: str,
    body: StockUpdate,
    db: Session = Depends(get_db),
    principal: DemoPrincipal = Depends(require_role("operator", "/inventory")),
):
    """Stock updates require operator (or admin). Subject to auth_bypass demo fault."""
    started = time.perf_counter()
    item = db.get(Product, product_id)
    DB_QUERY_DURATION.labels("inventory_update").observe(time.perf_counter() - started)
    if item is None:
        INVENTORY_FAILURES.labels("update_missing").inc()
        raise HTTPException(404, "product not found")
    item.stock = body.quantity
    db.commit()
    log.info(
        "inventory updated",
        extra={
            "product_id": product_id,
            "endpoint": "/inventory",
            "operation": "update_stock",
        },
    )
    return {
        "product_id": item.id,
        "available": item.stock,
        "updated_by": principal.user_id,
        "role": principal.role,
    }
