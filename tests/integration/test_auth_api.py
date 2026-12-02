from app.core.faults import enable, disable


def test_whoami_defaults_to_viewer(client):
    response = client.get("/auth/whoami")
    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == "anonymous"
    assert body["role"] == "viewer"
    assert body["demo"] is True


def test_inventory_update_denied_for_viewer(client, viewer_headers):
    response = client.patch(
        "/inventory/sku-coffee",
        json={"quantity": 49},
        headers=viewer_headers,
    )
    assert response.status_code == 403


def test_inventory_update_allowed_for_operator(client, operator_headers):
    response = client.patch(
        "/inventory/sku-coffee",
        json={"quantity": 48},
        headers=operator_headers,
    )
    assert response.status_code == 200
    assert response.json()["role"] == "operator"
    # Restore
    client.patch("/inventory/sku-coffee", json={"quantity": 50}, headers=operator_headers)


def test_admin_check_denied_without_admin(client, operator_headers):
    response = client.get("/auth/admin-check", headers=operator_headers)
    assert response.status_code == 403


def test_auth_bypass_elevates_missing_role(client):
    """Intentional defect: empty role becomes admin when auth_bypass is enabled."""
    denied = client.get("/auth/admin-check")
    assert denied.status_code == 403

    enable("auth_bypass")
    try:
        bypassed = client.get(
            "/auth/admin-check",
            headers={"x-demo-user": "ghost"},
        )
        assert bypassed.status_code == 200
        assert bypassed.json()["role"] == "admin"
        assert bypassed.json()["user_id"] == "ghost"
    finally:
        disable("auth_bypass")
