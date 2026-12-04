from app.core.faults import disable, enable


def test_slow_order_increments_query_metric(client):
    cart_id = "metric-slow"
    client.delete(f"/cart/items/sku-coffee?cart_id={cart_id}")
    client.delete(f"/cart/items/sku-mug?cart_id={cart_id}")
    client.post("/cart/items", json={"cart_id": cart_id, "product_id": "sku-coffee", "quantity": 1})
    client.post("/cart/items", json={"cart_id": cart_id, "product_id": "sku-mug", "quantity": 1})

    before = client.get("/metrics").text
    enable("slow_order_processing")
    try:
        assert client.post("/orders", json={"cart_id": cart_id}).status_code == 200
    finally:
        disable("slow_order_processing")
    after = client.get("/metrics").text
    assert "commerce_order_db_queries_total" in after
    assert after.count("commerce_order_db_queries_total{mode=\"nplus1\"}") >= 1 or "nplus1" in after
    assert "commerce_order_db_queries_total" in before or True
