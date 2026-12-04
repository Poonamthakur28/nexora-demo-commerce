import logging
import time
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from app.core.faults import is_enabled
from app.core.metrics import DB_QUERY_DURATION, ORDER_FAILURES, ORDER_QUERY_COUNT, ORDERS
from app.db.database import get_db
from app.db.models import CartItem, Order, Product
from app.modules.pricing import calculate_total

log = logging.getLogger(__name__)
router = APIRouter(prefix="/orders", tags=["orders"])


class CreateOrder(BaseModel):
    cart_id: str = "default"


def _load_cart_items(db: Session, cart_id: str) -> list[CartItem]:
    """Load cart lines. When slow_order_processing is enabled, use an N+1 pattern."""
    if is_enabled("slow_order_processing"):
        # Intentional performance defect: query cart rows, then one product lookup per row.
        started = time.perf_counter()
        bare_items = db.query(CartItem).filter_by(cart_id=cart_id).all()
        DB_QUERY_DURATION.labels("order_cart_ids").observe(time.perf_counter() - started)
        ORDER_QUERY_COUNT.labels("nplus1").inc()
        hydrated: list[CartItem] = []
        for item in bare_items:
            # Simulate per-item round-trip latency for demo observability.
            time.sleep(0.05)
            q_started = time.perf_counter()
            product = db.get(Product, item.product_id)
            DB_QUERY_DURATION.labels("order_product_nplus1").observe(
                time.perf_counter() - q_started
            )
            ORDER_QUERY_COUNT.labels("nplus1").inc()
            if product is None:
                ORDER_FAILURES.labels("missing_product").inc()
                raise HTTPException(500, f"product missing for cart item {item.product_id}")
            item.product = product
            hydrated.append(item)
        return hydrated

    started = time.perf_counter()
    items = (
        db.query(CartItem)
        .options(joinedload(CartItem.product))
        .filter_by(cart_id=cart_id)
        .all()
    )
    DB_QUERY_DURATION.labels("order_cart_joined").observe(time.perf_counter() - started)
    ORDER_QUERY_COUNT.labels("joined").inc()
    return items


@router.post("")
def create_order(body: CreateOrder, db: Session = Depends(get_db)):
    items = _load_cart_items(db, body.cart_id)
    if not items:
        ORDER_FAILURES.labels("empty_cart").inc()
        raise HTTPException(400, "cart is empty")
    subtotal = round(sum(i.quantity * i.product.price for i in items), 2)
    tax, total = calculate_total(subtotal)
    order = Order(id=str(uuid4()), status="created", subtotal=subtotal, tax=tax, total=total)
    db.add(order)
    for item in items:
        item.product.stock -= item.quantity
        db.delete(item)
    db.commit()
    ORDERS.inc()
    log.info(
        "order created",
        extra={
            "order_id": order.id,
            "endpoint": "/orders",
            "operation": "create_order",
            "scenario": "slow_order_processing" if is_enabled("slow_order_processing") else "",
        },
    )
    return order


@router.get("/{order_id}")
def get_order(order_id: str, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(404, "order not found")
    return order
