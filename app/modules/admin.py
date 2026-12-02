from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.core.faults import SCENARIOS, disable, enable, is_enabled, list_enabled
from app.core.metrics import DB_LEAK_HOLDS

router = APIRouter(prefix="/admin", tags=["demo controls"])
_held_connections = []

def guard():
    if not settings.admin_faults_enabled:
        raise HTTPException(404, "demo controls disabled")

@router.get("/faults")
def faults():
    guard()
    return {"available": sorted(SCENARIOS), "enabled": list_enabled()}

@router.put("/faults/{scenario}")
def enable_fault(scenario: str):
    guard()
    try:
        enable(scenario)
    except ValueError as err:
        raise HTTPException(404, "unknown fault scenario") from err
    return {"scenario": scenario, "enabled": True}

@router.delete("/faults/{scenario}")
def disable_fault(scenario: str):
    guard()
    if scenario not in SCENARIOS:
        raise HTTPException(404, "unknown fault scenario")
    disable(scenario)
    return {"scenario": scenario, "enabled": False}

@router.get("/diagnostics")
def diagnostics():
    guard()
    return {"enabled_faults": list_enabled(), "db_leak_holds": len(_held_connections)}

@router.get("/diagnostics/db-leak")
def db_leak():
    """Intentional DB connection leak — only active when db_session_leak is enabled."""
    guard()
    if not is_enabled("db_session_leak"):
        raise HTTPException(
            400,
            "db_session_leak scenario is not enabled; "
            "PUT /admin/faults/db_session_leak first",
        )
    from app.db.database import engine
    # Intentional resource leak: keep checked-out connections until process restart.
    connection = engine.connect()
    _held_connections.append(connection)
    DB_LEAK_HOLDS.set(len(_held_connections))
    return {
        "held_connections": len(_held_connections),
        "scenario": "db_session_leak",
        "note": "restart process to release",
    }
