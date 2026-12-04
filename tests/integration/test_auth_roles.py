def test_roles_endpoint_lists_simulated_rbac(client):
    response = client.get("/auth/roles")
    assert response.status_code == 200
    body = response.json()
    assert body["roles"] == ["viewer", "operator", "admin"]
    assert "auth_bypass" in body["simulated_risk"]
