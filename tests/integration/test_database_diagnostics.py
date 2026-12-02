from app.core.faults import disable, enable


def test_db_pool_diagnostics(client):
    response = client.get("/admin/diagnostics/db-pool")
    assert response.status_code == 200
    assert "pool" in response.json()
    assert "pool_class" in response.json()["pool"]


def test_db_session_leak_includes_pool_snapshot(client):
    enable("db_session_leak")
    try:
        response = client.get("/admin/diagnostics/db-leak")
        assert response.status_code == 200
        assert "pool" in response.json()
        assert response.json()["held_connections"] >= 1
    finally:
        disable("db_session_leak")
