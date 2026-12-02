import time

from app.core.faults import enable, disable


def _seed_multi_item_cart(client, cart_id: str):
    client.delete(f"/cart/items/sku-coffee?cart_id={cart_id}")
    client.delete(f"/cart/items/sku-mug?cart_id={cart_id}")
    assert (
        client.post(
            "/cart/items",
            json={"cart_id": cart_id, "product_id": "sku-coffee", "quantity": 1},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/cart/items",
            json={"cart_id": cart_id, "product_id": "sku-mug", "quantity": 1},
        ).status_code
        == 200
    )


def test_slow_order_processing_increases_latency(client):
    fast_cart = "perf-fast"
    slow_cart = "perf-slow"
    _seed_multi_item_cart(client, fast_cart)
    _seed_multi_item_cart(client, slow_cart)

    started = time.perf_counter()
    fast = client.post("/orders", json={"cart_id": fast_cart})
    fast_elapsed = time.perf_counter() - started
    assert fast.status_code == 200

    enable("slow_order_processing")
    try:
        started = time.perf_counter()
        slow = client.post("/orders", json={"cart_id": slow_cart})
        slow_elapsed = time.perf_counter() - started
        assert slow.status_code == 200
        # Two cart lines * 50ms sleep plus extra queries should be slower.
        assert slow_elapsed > fast_elapsed
        assert slow_elapsed >= 0.08
    finally:
        disable("slow_order_processing")
