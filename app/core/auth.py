"""Simulated RBAC for demo purposes only.

Identity is taken from demo headers — never from real credentials or tokens.
Roles: viewer, operator, admin.
"""
from dataclasses import dataclass

from fastapi import Header, HTTPException

from app.core.faults import is_enabled
from app.core.metrics import AUTH_DENIALS

DEMO_USER_HEADER = "x-demo-user"
DEMO_ROLE_HEADER = "x-demo-role"
VALID_ROLES = frozenset({"viewer", "operator", "admin"})
ROLE_RANK = {"viewer": 1, "operator": 2, "admin": 3}


@dataclass(frozen=True)
class DemoPrincipal:
    user_id: str
    role: str


def _normalize_role(raw: str | None) -> str:
    role = (raw or "").strip().lower()
    return role if role in VALID_ROLES else "viewer"


def resolve_principal(
    x_demo_user: str | None = Header(default=None, alias=DEMO_USER_HEADER),
    x_demo_role: str | None = Header(default=None, alias=DEMO_ROLE_HEADER),
) -> DemoPrincipal:
    user_id = (x_demo_user or "anonymous").strip() or "anonymous"
    return DemoPrincipal(user_id=user_id, role=_normalize_role(x_demo_role))


def require_role(minimum: str, endpoint: str):
    """FastAPI dependency factory enforcing a minimum demo role."""

    def _dependency(
        x_demo_user: str | None = Header(default=None, alias=DEMO_USER_HEADER),
        x_demo_role: str | None = Header(default=None, alias=DEMO_ROLE_HEADER),
    ) -> DemoPrincipal:
        user_id = (x_demo_user or "anonymous").strip() or "anonymous"

        # Intentional auth risk (harmless / local-demo only):
        # when auth_bypass is enabled, a missing/empty role header is treated as admin.
        if is_enabled("auth_bypass") and (x_demo_role is None or x_demo_role.strip() == ""):
            return DemoPrincipal(user_id=user_id, role="admin")

        principal = DemoPrincipal(user_id=user_id, role=_normalize_role(x_demo_role))
        if ROLE_RANK.get(principal.role, 0) < ROLE_RANK.get(minimum, 99):
            AUTH_DENIALS.labels(endpoint).inc()
            raise HTTPException(
                403,
                f"role '{principal.role}' cannot access {endpoint}; requires '{minimum}'",
            )
        return principal

    return _dependency
