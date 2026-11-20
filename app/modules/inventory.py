from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.models import Product
router = APIRouter(prefix="/inventory", tags=["inventory"])

class StockUpdate(BaseModel):
    quantity: int = Field(ge=0)

@router.get("/{product_id}")
def get_stock(product_id: str, db: Session = Depends(get_db)):
    item = db.get(Product, product_id)
    if item is None:
        raise HTTPException(404, "product not found")
    return {"product_id": item.id, "available": item.stock}

@router.patch("/{product_id}")
def update_stock(product_id: str, body: StockUpdate, db: Session = Depends(get_db)):
    item = db.get(Product, product_id)
    if item is None:
        raise HTTPException(404, "product not found")
    item.stock = body.quantity
    db.commit()
    return {"product_id": item.id, "available": item.stock}
