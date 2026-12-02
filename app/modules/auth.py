"""Demo authentication/authorization introspection endpoints."""
from fastapi import APIRouter, Depends

from app.core.auth import DemoPrincipal, require_role, resolve_principal

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/whoami")
def whoami(principal: DemoPrincipal = Depends(resolve_principal)):
    return {
        "user_id": principal.user_id,
        "role": principal.role,
        "demo": True,
        "note": "Simulated identity from x-demo-user / x-demo-role headers only",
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
