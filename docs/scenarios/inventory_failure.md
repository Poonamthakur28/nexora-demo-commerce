# Scenario: Inventory KeyError (`inventory_keyerror`)

## Classification
- **Type:** Intentional defect (opt-in)
- **Engine focus:** Code Intelligence, Production Intelligence, RCA, AI Fix
- **Status:** Active defect until fixed on a feature/bugfix branch

## Expected behaviour
Adding any seeded product to the cart uses `product.stock` and returns 200 when stock is sufficient.

## Faulty behaviour
When enabled **and** `product_id` is `sku-missing-stock`, a stock map is built with only `sku-coffee`, then accessed with the missing key → `KeyError` → **HTTP 500**.  
Downstream order/checkout cannot complete for that SKU while the fault is active.

## Enable / reproduce
```powershell
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8000/admin/faults/inventory_keyerror
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/cart/items -ContentType "application/json" -Body '{"product_id":"sku-missing-stock","quantity":1}'
```

## Code location
- `app/modules/cart.py` → `add_item`

## Tests
- Reproducer: `tests/test_faults.py::test_inventory_fault_reproduces_500`

## Observability evidence
- `commerce_inventory_failures_total{operation="keyerror"}`
- `commerce_http_errors_total` for `/cart/items`
