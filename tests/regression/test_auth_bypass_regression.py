"""Regression: auth_bypass must only elevate when explicitly enabled."""
from app.core.faults import enable, disable


def test_auth_bypass_disabled_keeps_default_denied(client):
    response = client.get("/auth/admin-check")
    assert response.status_code == 403


def test_auth_bypass_does_not_override_explicit_viewer(client, viewer_headers):
    enable("auth_bypass")
    try:
        # Explicit viewer role must still be honored (bypass only for missing/empty).
        response = client.get("/auth/admin-check", headers=viewer_headers)
        assert response.status_code == 403
    finally:
        disable("auth_bypass")
