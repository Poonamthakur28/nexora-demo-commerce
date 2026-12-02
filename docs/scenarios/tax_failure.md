# Scenario: Tax Calculation Null Handling (`tax_null`)

## Classification
- **Type:** Intentional defect (opt-in)
- **Engine focus:** Code Intelligence, Production Intelligence, RCA, AI Fix
- **Status:** Active defect until fixed on a bugfix branch

## Expected behaviour
`calculate_tax(subtotal)` returns `round(subtotal * 0.08, 2)`.  
`POST /orders` and `POST /checkout` succeed for a non-empty cart.

## Faulty behaviour
When enabled, `calculate_tax` assigns `subtotal = None`, causing `TypeError` during multiplication.  
HTTP response: **500**.

## Enable / reproduce
```powershell
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8000/admin/faults/tax_null
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/cart/items -ContentType "application/json" -Body '{"product_id":"sku-coffee","quantity":1}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/orders -ContentType "application/json" -Body '{"cart_id":"default"}'
```

## Code location
- `app/modules/pricing.py` → `calculate_tax`

## Tests
- Reproducer: `tests/test_faults.py::test_tax_fault_reproduces_500`
- Happy path: `tests/test_faults.py::test_normal_order_flow`

## Observability evidence
- `commerce_http_errors_total` increments for `/orders`
- JSON log with exception and `request_id` / `correlation_id`
