from app.modules.checkout import build_order_summary


def test_build_order_summary_includes_counts_and_notes():
    summary = build_order_summary(
        cart_id="c1",
        line_items=[{"product_id": "sku-coffee", "line_total": 12.5}],
        subtotal=12.5,
        tax=1.0,
        total=13.5,
        customer_email="buyer@example.com",
        notes="leave at door",
    )
    assert summary["item_count"] == 1
    assert summary["notes"] == "leave at door"
    assert summary["customer_email"] == "buyer@example.com"
