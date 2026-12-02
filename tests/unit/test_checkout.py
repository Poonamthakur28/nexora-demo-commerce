from app.modules.checkout import _price_cart
from app.db.models import CartItem, Product


def test_price_cart_unit():
    product = Product(id="sku-x", name="X", price=10.0, stock=5)
    item = CartItem(cart_id="c1", product_id="sku-x", quantity=2, product=product)
    subtotal, tax, total, lines = _price_cart([item])
    assert subtotal == 20.0
    assert tax == 1.6
    assert total == 21.6
    assert lines[0]["line_total"] == 20.0
