# Nexora Demo Commerce

A standalone FastAPI e-commerce target for testing Nexora RCA integrations. It is deliberately small and includes opt-in reproducible faults. Demo only: do not expose it publicly or use real payment details.

## Run locally (PowerShell)

```powershell
cd nexora-demo-commerce
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Swagger: http://127.0.0.1:8000/docs · Health: `/health` · Metrics: `/metrics`

## Demo flow
1. `GET /products`
2. `POST /cart/items` body `{"product_id":"sku-coffee","quantity":2}`
3. `POST /orders` body `{"cart_id":"default"}`
4. `GET /orders/{order_id}`

Payments are simulated; no real payments are processed.

## Intentional faults
All faults are disabled initially. Enable with `PUT /admin/faults/{scenario}` and disable with `DELETE /admin/faults/{scenario}`.

| Scenario | Trigger | Defect |
|---|---|---|
| `tax_null` | `POST /orders` | `TypeError` in tax calculation |
| `inventory_keyerror` | Add `sku-missing-stock` to cart | `KeyError` in stock lookup |
| `db_session_leak` | Repeated `/admin/diagnostics/db-leak` calls | Retains checked-out DB connections |
| `payment_timeout` | `POST /payments/charge` | Simulated dependency timeout (504) |

Example:
```powershell
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8000/admin/faults/tax_null
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/cart/items -ContentType "application/json" -Body '{"product_id":"sku-coffee","quantity":1}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/orders -ContentType "application/json" -Body '{"cart_id":"default"}'
Invoke-RestMethod -Method Delete -Uri http://127.0.0.1:8000/admin/faults/tax_null
```
`db_session_leak` is an intentionally unsafe diagnostic; restart the process after testing to release connections. Admin fault controls are local-demo controls, not security controls.

## Observability
- Prometheus metrics: `/metrics`
- JSON logs to stdout
- Optional OTLP traces: install `requirements-otel.txt`, set `OTEL_EXPORTER_OTLP_ENDPOINT` (HTTP/protobuf endpoint, e.g. `http://localhost:4318/v1/traces`)
- Default service name: `nexora-demo-commerce`

## Docker
`docker compose up --build` serves the app on host port `18080`.

## Nexora connection
This is a separate target application repository, not part of the Nexora RCA platform. Connect its GitHub URL and telemetry/service identity through Nexora's supported integration contract. `service-catalog.yaml` is illustrative; map it to the exact Team 4/Nexora catalog schema before registration.
