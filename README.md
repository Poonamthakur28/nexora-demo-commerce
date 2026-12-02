# Nexora Demo Commerce

A standalone FastAPI e-commerce target for testing Nexora EIP integrations (PR, Code, Deployment Risk, Production, RCA, AI Fix). It is deliberately small and includes opt-in reproducible faults. Demo only: do not expose it publicly or use real payment details.

## Run locally (PowerShell)

```powershell
cd nexora-demo-commerce
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m pip install -r requirements-dev.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Swagger: http://127.0.0.1:8000/docs · Health: `/health` · Metrics: `/metrics`

## Demo flow
1. `GET /products`
2. `POST /cart/items` body `{"product_id":"sku-coffee","quantity":2}`
3. `POST /checkout` body `{"cart_id":"default"}` *(or `POST /orders`)*
4. `GET /orders/{order_id}`

Payments are simulated; no real payments are processed.

## Intentional faults
All faults are disabled initially. Enable with `PUT /admin/faults/{scenario}` and disable with `DELETE /admin/faults/{scenario}`.

| Scenario | Trigger | Defect |
|---|---|---|
| `tax_null` | `POST /orders` or `/checkout` | `TypeError` in tax calculation |
| `inventory_keyerror` | Add `sku-missing-stock` to cart | `KeyError` in stock lookup |
| `db_session_leak` | Enable fault, then `/admin/diagnostics/db-leak` | Retains checked-out DB connections |
| `payment_timeout` | `POST /payments/charge` | Simulated dependency timeout (504) |
| `auth_bypass` | Call protected route without `x-demo-role` | Empty/missing role treated as admin |
| `slow_order_processing` | `POST /orders` with multi-item cart | N+1 queries + per-item delay |

Scenario docs: [`docs/scenarios/`](docs/scenarios/).

Example:
```powershell
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8000/admin/faults/tax_null
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/cart/items -ContentType "application/json" -Body '{"product_id":"sku-coffee","quantity":1}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/orders -ContentType "application/json" -Body '{"cart_id":"default"}'
Invoke-RestMethod -Method Delete -Uri http://127.0.0.1:8000/admin/faults/tax_null
```
`db_session_leak` requires the fault to be enabled first; restart the process after testing to release connections. Admin fault controls are local-demo controls, not security controls.

## Simulated RBAC
Demo identity headers only (no credentials):
- `x-demo-user` — opaque user id
- `x-demo-role` — `viewer` | `operator` | `admin`

`PATCH /inventory/{id}` requires `operator`+. `GET /auth/admin-check` requires `admin`.

## Observability
- Prometheus metrics: `/metrics` (HTTP count/errors/latency histogram for p50/p95/p99, orders, payments, inventory, DB query duration, connection gauges, checkouts, auth denials)
- JSON logs to stdout with `request_id`, `correlation_id`, service and version
- Every response includes `x-request-id` and `x-correlation-id` (generated or propagated)
- Optional OTLP traces: install `requirements-otel.txt`, set `OTEL_EXPORTER_OTLP_ENDPOINT` (HTTP/protobuf endpoint, e.g. `http://localhost:4318/v1/traces`)
- Default service name: `nexora-demo-commerce`

## Incident simulation & traffic (local only)
Scripts never run on startup. All runs are explicitly bounded.

```powershell
# Healthy baseline traffic
python scripts/generate_test_traffic.py --profile mixed --duration 20 --rate 2 --max-requests 40

# Controlled incident (example)
python scripts/simulate_incident.py --scenario payment_timeout --duration 30 --rate 2 --max-requests 40

# Validate HTTP + metrics + recovery
python scripts/validate_scenarios.py --scenario all

# Restore healthy signals
python scripts/simulate_incident.py --scenario recovery --duration 10
```

Docs: [`docs/scenarios/incident_timeline.md`](docs/scenarios/incident_timeline.md),
[`observability_validation.md`](docs/scenarios/observability_validation.md),
[`telemetry_mapping.md`](docs/scenarios/telemetry_mapping.md).

## Tests
```powershell
python -m pytest
```
Layout: `tests/unit`, `tests/integration`, `tests/regression`, `tests/performance`, plus legacy top-level fault/health tests.

## CI/CD (GitHub Actions)

Workflows live under `.github/workflows/`:

| Workflow | Purpose |
|---|---|
| `ci.yml` | Lint, unit/integration/regression tests, coverage, artifacts |
| `security.yml` | pip-audit, bandit SAST, secret pattern scan |
| `integration-tests.yml` | API, faults, observability, simulation/recovery |
| `deployment-simulation.yml` | Controlled deploy/rollback simulation + GitHub Deployment records |

Local validation (no GitHub runner required):

```powershell
python scripts/ci/validate_workflows.py
python -m ruff check app tests scripts
python scripts/ci/scan_secrets.py
python scripts/ci/deployment_simulate.py --scenario success
python scripts/ci/deployment_simulate.py --scenario fail_unit_tests
python scripts/ci/deployment_simulate.py --scenario rollback_success
python -m pytest tests -q --cov=app
```

After workflows are pushed to GitHub:

```powershell
gh workflow run CI
gh workflow run "Deployment Simulation" -f scenario=success -f environment=simulation
gh workflow run "Deployment Simulation" -f scenario=fail_unit_tests -f environment=simulation
gh run list --limit 10
```

Docs: [`docs/deployment/`](docs/deployment/).

## Docker
`docker compose up --build` serves the app on host port `18080`.

## Nexora connection
This is a separate target application repository, not part of the Nexora RCA platform. Connect its GitHub URL and telemetry/service identity through Nexora's supported integration contract. `service-catalog.yaml` is illustrative; map it to the exact Team 4/Nexora catalog schema before registration.
