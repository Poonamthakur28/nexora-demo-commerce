def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_products_exist(client):
    r = client.get("/products")
    assert r.status_code == 200
    assert any(p["id"] == "sku-coffee" for p in r.json())
