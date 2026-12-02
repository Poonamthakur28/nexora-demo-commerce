from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.faults import is_enabled
from app.core.metrics import INVENTORY_FAILURES
from app.db.database import get_db
from app.db.models import CartItem, Product

router = APIRouter(prefix="/cart", tags=["cart"])

class AddItem(BaseModel):
    cart_id: str = "default"
    product_id: str
    quantity: int = Field(gt=0, le=100)

@router.get("")
def view_cart(cart_id: str = "default", db: Session = Depends(get_db)):
    items = db.query(CartItem).filter_by(cart_id=cart_id).all()
    return [{"product_id": i.product_id, "name": i.product.name,
             "quantity": i.quantity, "unit_price": i.product.price} for i in items]

@router.post("/items")
def add_item(body: AddItem, db: Session = Depends(get_db)):
    product = db.get(Product, body.product_id)
    if product is None:
        raise HTTPException(404, "product not found")
    if is_enabled("inventory_keyerror") and body.product_id == "sku-missing-stock":
        # Intentional bug: missing stock-map key raises KeyError.
        stock_map = {"sku-coffee": product.stock}
        try:
            available = stock_map[body.product_id]
        except KeyError:
            INVENTORY_FAILURES.labels("keyerror").inc()
            raise
    else:
        available = product.stock
    if available < body.quantity:
        raise HTTPException(409, "insufficient inventory")
    item = db.query(CartItem).filter_by(cart_id=body.cart_id, product_id=body.product_id).first()
    if item:
        item.quantity += body.quantity
    else:
        item = CartItem(cart_id=body.cart_id, product_id=body.product_id, quantity=body.quantity)
        db.add(item)
    db.commit()
    return {"cart_id": body.cart_id, "product_id": body.product_id, "quantity": item.quantity}

@router.delete("/items/{product_id}")
def remove_item(product_id: str, cart_id: str = "default", db: Session = Depends(get_db)):
    item = db.query(CartItem).filter_by(cart_id=cart_id, product_id=product_id).first()
    if item is None:
        raise HTTPException(404, "cart item not found")
    db.delete(item)
    db.commit()
    return {"removed": product_id}
