# Incident Timeline Patterns (Simulated)

These timelines describe **controlled local simulations**. They are not production incidents.
Mark telemetry and traffic as simulated when correlating in Nexora EIP.

All simulations require an explicit CLI scenario and are bounded by `--duration`, `--rate`, and `--max-requests`.

```powershell
python scripts/simulate_incident.py --scenario <name> --duration 30 --rate 2 --max-requests 40
python scripts/validate_scenarios.py --scenario <name>
python scripts/simulate_incident.py --scenario recovery --duration 10
```

---

## A. Payment Timeout

| T+ | Event | Evidence |
|---|---|---|
| 0s | Enable `payment_timeout` | `PUT /admin/faults/payment_timeout` |
| 0–N | Charge traffic | **main:** `POST /payments/charge` → **504**; **bugfix/payment-timeout:** retries then **200 authorized** |
| 0–N | Metrics | `commerce_payment_failures_total` ↑ on intermediate attempts; latency histogram ↑ |
| 0–N | Logs / traces | Retry logs / OTel spans when exporter configured |
| End | Cleanup disables fault | Healthy charge returns 200 |
| Recovery | `recovery` scenario | Normal browse/checkout/payment succeed |

## B. Inventory Failure

| T+ | Event | Evidence |
|---|---|---|
| 0s | Enable `inventory_keyerror` | Admin fault API |
| 0–N | Add `sku-missing-stock` | `POST /cart/items` → **500** |
| 0–N | Metrics | `commerce_inventory_failures_total{operation="keyerror"}`, HTTP errors ↑ |
| Downstream | Orders/checkout blocked for that SKU path | Cart add fails first |
| End | Disable fault | Same SKU can be added when fault off |

## C. Database Connection Leak

| T+ | Event | Evidence |
|---|---|---|
| 0s | Enable `db_session_leak` | Admin fault API |
| 0–N | Hit leak diagnostic | `GET /admin/diagnostics/db-leak` holds connections (capped in simulator) |
| 0–N | Metrics | `commerce_demo_db_connections_held` ↑ |
| Note | Connections release only on **process restart** | Documented demo limitation |
| Cleanup | Disable fault | Further leak calls return **400** |

## D. Tax Calculation Failure

| T+ | Event | Evidence |
|---|---|---|
| 0s | Enable `tax_null` | Admin fault API |
| 0–N | Create order / checkout | **500** from `TypeError` in tax math |
| End | Disable fault | Order create returns 200 |

## E. Slow Order Processing

| T+ | Event | Evidence |
|---|---|---|
| 0s | Enable `slow_order_processing` | Admin fault API |
| 0–N | Multi-item `POST /orders` | 200 but elevated latency (N+1 + sleep) |
| Metrics | `commerce_db_query_duration_seconds{operation="order_product_nplus1"}` | Repeated observations |
| End | Disable fault | Fast joinedload path restored |

## F. Authentication Risk

| T+ | Event | Evidence |
|---|---|---|
| Baseline | No role header | `GET /auth/admin-check` → **403** |
| 0s | Enable `auth_bypass` | Empty/missing role treated as admin |
| 0–N | Admin check without role | **200** (simulated defect) |
| End | Disable fault | Returns to **403** |

## G. Recovery

Disables all known faults and emits healthy health/products/checkout-preview/payment traffic.
Use after any incident simulation to show signal normalization.
