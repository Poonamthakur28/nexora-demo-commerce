# Scenario: Slow Order Processing / N+1 (`slow_order_processing`)

## Classification
- **Type:** Intentional performance defect (opt-in)
- **Engine focus:** Code Intelligence, Production Intelligence, Deployment Risk
- **Status:** Active when enabled via admin faults API

## Expected behaviour
`POST /orders` loads cart items with a joinedload (single efficient query path) and completes quickly.

## Faulty behaviour
When enabled, cart rows are loaded without join, then each product is fetched individually with a **50ms sleep per item** (N+1 + artificial latency).  
Result: increased request latency; order still succeeds (degradation, not hard failure).

## Enable / reproduce
```powershell
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8000/admin/faults/slow_order_processing
# Ensure cart has 2+ items, then:
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/orders -ContentType "application/json" -Body '{"cart_id":"default"}'
```

## Code location
- `app/modules/orders.py` → `_load_cart_items`

## Tests
- Performance comparison: `tests/performance/test_slow_order_processing.py`
- Regression (flag off): `tests/regression/test_order_path_regression.py`

## Observability evidence
- Higher `commerce_http_request_duration_seconds` for `POST /orders`
- Multiple `commerce_db_query_duration_seconds{operation="order_product_nplus1"}` observations
