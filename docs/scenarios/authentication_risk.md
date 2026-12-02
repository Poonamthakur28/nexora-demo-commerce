# Scenario: Authorization Bypass Risk (`auth_bypass`)

## Classification
- **Type:** Intentional, **harmless simulated** authorization defect (opt-in)
- **Engine focus:** PR Intelligence (security-sensitive PR), Code Intelligence
- **Status:** Active when enabled; uses demo headers only — no real credentials

## Expected behaviour (secure path)
- Identity comes from `x-demo-user` / `x-demo-role` headers (`viewer` | `operator` | `admin`).
- Missing/unknown role → `viewer`.
- `PATCH /inventory/{id}` requires **operator** or higher.
- `GET /auth/admin-check` requires **admin**.

## Faulty behaviour
When `auth_bypass` is enabled, a **missing or empty** `x-demo-role` is treated as **admin**.  
Explicit `viewer` / `operator` roles are still honored (bypass only for empty/missing).

## Enable / reproduce
```powershell
# Denied by default
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/auth/admin-check
# Enable fault, omit role header
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8000/admin/faults/auth_bypass
Invoke-WebRequest -Uri http://127.0.0.1:8000/auth/admin-check -Headers @{"x-demo-user"="ghost"} | Select-Object -ExpandProperty Content
```

## Code location
- `app/core/auth.py` → `require_role`
- Protected routes: `app/modules/inventory.py` (`PATCH`), `app/modules/auth.py` (`/admin-check`)

## Tests
- Integration: `tests/integration/test_auth_api.py`
- Regression: `tests/regression/test_auth_bypass_regression.py`

## Safety notes
Demo-only RBAC. No passwords, tokens, secrets, or external IdP. Do not treat as a real security control.
