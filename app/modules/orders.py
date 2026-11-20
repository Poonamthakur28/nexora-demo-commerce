import logging
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.models import CartItem, Order
from app.modules.pricing import calculate_total
from app.core.metrics import ORDERS
log = logging.getLogger(__name__)
router = APIRouter(prefix="/orders", tags=["orders"])

class CreateOrder(BaseModel):
    cart_id: str = "default"

@router.post("")
def create_order(body: CreateOrder, db: Session = Depends(get_db)):
    items = db.query(CartItem).filter_by(cart_id=body.cart_id).all()
    if not items:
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
    log.info("order created", extra={"order_id": order.id})
    return order

@router.get("/{order_id}")
def get_order(order_id: str, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(404, "order not found")
    return order
