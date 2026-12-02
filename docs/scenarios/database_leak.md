# Scenario: Database Session / Connection Leak (`db_session_leak`)

## Classification
- **Type:** Intentional defect (opt-in)
- **Engine focus:** Deployment Risk (related changes), Production Intelligence, RCA, AI Fix
- **Status:** Active defect; toggle must be enabled before the diagnostic endpoint leaks

## Expected behaviour
- `GET /admin/diagnostics/db-leak` returns **400** when the scenario is disabled.
- Database connections check out and check in normally (`commerce_db_connections_in_use` returns to baseline).

## Faulty behaviour
When enabled, each call to `GET /admin/diagnostics/db-leak` checks out a connection and retains it in a process-local list until restart.  
Repeated calls increase `commerce_demo_db_connections_held`.

## Enable / reproduce
```powershell
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8000/admin/faults/db_session_leak
1..5 | ForEach-Object { Invoke-RestMethod http://127.0.0.1:8000/admin/diagnostics/db-leak }
Invoke-RestMethod http://127.0.0.1:8000/admin/diagnostics
```

## Code location
- `app/modules/admin.py` → `db_leak` (guards with `is_enabled("db_session_leak")`)

## Tests
- Disabled guard: `tests/test_faults.py::test_db_session_leak_requires_enable`
- Enabled leak: `tests/test_faults.py::test_db_session_leak_holds_connection_when_enabled`

## Safety notes
Local demo only. Restart the process after testing to release held connections. Not a real cloud resource attack.
