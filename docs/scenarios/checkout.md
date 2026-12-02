# Feature: Cart Checkout

## Classification
- **Type:** Stable feature (no intentional defect)
- **Engine focus:** PR Intelligence (low-risk feature PR), Code Intelligence

## Behaviour
- `POST /checkout/preview` — validate cart + price; **no** mutation
- `POST /checkout` — validate cart, calculate tax/total, create order (`status=checked_out`), deduct stock, clear cart

## Endpoints
| Method | Path | Purpose |
|---|---|---|
| POST | `/checkout/preview` | Dry-run pricing |
| POST | `/checkout` | Commit checkout |

## Tests
- Unit: `tests/unit/test_checkout.py`
- Integration: `tests/integration/test_checkout_api.py`

## Metrics
- `commerce_checkouts_total`
- `commerce_order_failures_total` on validation failures
