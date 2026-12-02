"""Demo authentication/authorization introspection endpoints."""
from fastapi import APIRouter, Depends

from app.core.auth import (
    DEMO_ROLE_HEADER,
    DEMO_USER_HEADER,
    ROLE_RANK,
    VALID_ROLES,
    DemoPrincipal,
    require_role,
    resolve_principal,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/whoami")
def whoami(principal: DemoPrincipal = Depends(resolve_principal)):
    return {
        "user_id": principal.user_id,
        "role": principal.role,
        "demo": True,
        "note": "Simulated identity from x-demo-user / x-demo-role headers only",
    }


@router.get("/roles")
def list_roles():
    """Describe simulated RBAC roles for PR / security review demos."""
    return {
        "headers": {"user": DEMO_USER_HEADER, "role": DEMO_ROLE_HEADER},
        "roles": sorted(VALID_ROLES, key=lambda role: ROLE_RANK[role]),
        "rank": ROLE_RANK,
        "protected_examples": ["/inventory (PATCH)", "/auth/admin-check"],
        "simulated_risk": "auth_bypass elevates missing/empty role to admin",
    }


@router.get("/admin-check")
def admin_check(principal: DemoPrincipal = Depends(require_role("admin", "/auth/admin-check"))):
    """Requires admin role. Used to demonstrate auth_bypass when enabled."""
    return {
        "authorized": True,
        "user_id": principal.user_id,
        "role": principal.role,
        "endpoint": "/auth/admin-check",
    }
