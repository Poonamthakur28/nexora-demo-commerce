import pytest
from fastapi import HTTPException

from app.db.models import Product
from app.modules.inventory import validate_stock_availability


def test_validate_stock_availability_ok():
    product = Product(id="sku-x", name="X", price=1.0, stock=5)
    assert validate_stock_availability(product, 2) == 5


def test_validate_stock_availability_missing():
    with pytest.raises(HTTPException) as exc:
        validate_stock_availability(None, 1)
    assert exc.value.status_code == 404
