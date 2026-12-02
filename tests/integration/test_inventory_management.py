from app.core.faults import disable, enable


def test_inventory_validate_endpoint(client):
    response = client.post(
        "/inventory/validate",
        json={"product_id": "sku-coffee", "quantity": 1},
    )
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_inventory_keyerror_still_reproducible(client):
    enable("inventory_keyerror")
    try:
        response = client.post(
            "/cart/items",
            json={"product_id": "sku-missing-stock", "quantity": 1},
        )
        assert response.status_code == 500
    finally:
        disable("inventory_keyerror")
