# Scenario: Tax Calculation Null Handling (`tax_null`)

## Classification
- **Type:** Intentional defect (opt-in on `main`); remediated on `bugfix/tax-calculation`
- **Engine focus:** Code Intelligence, Production Intelligence, RCA, AI Fix
- **Status:** Fixed on this branch — null subtotals coerce to `tax=0.0` instead of raising

## Expected behaviour (this branch)
`calculate_tax` still accepts the `tax_null` injection of `None`, but sanitizes it:
- `calculate_tax(None) -> 0.0`
- `POST /orders` and `POST /checkout` return **HTTP 200** with `tax == 0.0`

## Faulty behaviour (still on `main`)
When enabled on `main`, `calculate_tax` assigns `subtotal = None`, causing `TypeError` during multiplication.  
HTTP response: **500**.

Reproduce the original failure on `main` with `tests/test_faults.py::test_tax_fault_reproduces_500`.

## Enable / exercise remediated path
```powershell
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8000/admin/faults/tax_null
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/cart/items -ContentType "application/json" -Body '{"product_id":"sku-coffee","quantity":1}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/orders -ContentType "application/json" -Body '{"cart_id":"default"}'
# Expect 200 with tax 0.0 on this branch
```

## Code location
- `app/modules/pricing.py` → `calculate_tax` / `calculate_total`

## Tests
- Remediation: `tests/regression/test_tax_null_fix.py`
- Branch-adjusted reproducer: `tests/test_faults.py::test_tax_fault_reproduces_500` (expects 200 here)
- Incident/validate: expect sanitized HTTP 200 while `tax_null` is enabled
- Happy path: `tests/test_faults.py::test_normal_order_flow`

## Observability evidence
- No `commerce_http_errors_total` spike for `/orders` under `tax_null` on this branch
- Order payload shows `tax: 0.0` when the fault injects null
