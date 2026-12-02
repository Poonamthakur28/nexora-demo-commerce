"""Cart checkout: validate cart, price, and create an order in one step."""
import logging
import time
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.metrics import CHECKOUTS, DB_QUERY_DURATION, ORDER_FAILURES, ORDERS
from app.db.database import get_db
from app.db.models import CartItem, Order
from app.modules.pricing import calculate_total

log = logging.getLogger(__name__)
router = APIRouter(prefix="/checkout", tags=["checkout"])


class CheckoutRequest(BaseModel):
    cart_id: str = "default"
    customer_email: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=500)


def _validate_email(email: str | None) -> None:
    if email is None or email == "":
        return
    if "@" not in email or "." not in email.split("@")[-1]:
        ORDER_FAILURES.labels("invalid_email").inc()
        raise HTTPException(400, "customer_email is invalid")


def _validate_cart_items(items: list[CartItem]) -> None:
    if not items:
        ORDER_FAILURES.labels("empty_cart").inc()
        raise HTTPException(400, "cart is empty")
    for item in items:
        if item.quantity <= 0:
            ORDER_FAILURES.labels("invalid_quantity").inc()
            raise HTTPException(400, f"invalid quantity for {item.product_id}")
        if item.product.stock < item.quantity:
            ORDER_FAILURES.labels("insufficient_inventory").inc()
            raise HTTPException(409, f"insufficient inventory for {item.product_id}")


def _price_cart(items: list[CartItem]) -> tuple[float, float, float, list[dict]]:
    line_items = []
    subtotal = 0.0
    for item in items:
        line_total = round(item.quantity * item.product.price, 2)
        subtotal += line_total
        line_items.append(
            {
                "product_id": item.product_id,
                "name": item.product.name,
                "quantity": item.quantity,
                "unit_price": item.product.price,
                "line_total": line_total,
            }
        )
    subtotal = round(subtotal, 2)
    tax, total = calculate_total(subtotal)
    return subtotal, tax, total, line_items


def build_order_summary(
    *,
    cart_id: str,
    line_items: list[dict],
    subtotal: float,
    tax: float,
    total: float,
    customer_email: str | None = None,
    notes: str | None = None,
) -> dict:
    """Build a stable checkout summary payload for preview and commit responses."""
    return {
        "cart_id": cart_id,
        "customer_email": customer_email,
        "notes": notes,
        "item_count": len(line_items),
        "line_items": line_items,
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
    }


@router.post("")
def checkout(body: CheckoutRequest, db: Session = Depends(get_db)):
    started = time.perf_counter()
    items = db.query(CartItem).filter_by(cart_id=body.cart_id).all()
    DB_QUERY_DURATION.labels("checkout_load_cart").observe(time.perf_counter() - started)

    _validate_email(body.customer_email)
    _validate_cart_items(items)
    subtotal, tax, total, line_items = _price_cart(items)

    order = Order(
        id=str(uuid4()),
        status="checked_out",
        subtotal=subtotal,
        tax=tax,
        total=total,
    )
    db.add(order)
    for item in items:
        item.product.stock -= item.quantity
        db.delete(item)
    db.commit()

    CHECKOUTS.inc()
    ORDERS.inc()
    log.info(
        "checkout completed",
        extra={"order_id": order.id, "endpoint": "/checkout", "operation": "checkout"},
    )
    summary = build_order_summary(
        cart_id=body.cart_id,
        line_items=line_items,
        subtotal=subtotal,
        tax=tax,
        total=total,
        customer_email=body.customer_email,
        notes=body.notes,
    )
    return {"order_id": order.id, "status": order.status, **summary}


@router.post("/preview")
def preview_checkout(body: CheckoutRequest, db: Session = Depends(get_db)):
    """Validate and price the cart without mutating inventory or creating an order."""
    items = db.query(CartItem).filter_by(cart_id=body.cart_id).all()
    _validate_email(body.customer_email)
    _validate_cart_items(items)
    subtotal, tax, total, line_items = _price_cart(items)
    summary = build_order_summary(
        cart_id=body.cart_id,
        line_items=line_items,
        subtotal=subtotal,
        tax=tax,
        total=total,
        customer_email=body.customer_email,
        notes=body.notes,
    )
    return {**summary, "mutable": False}
