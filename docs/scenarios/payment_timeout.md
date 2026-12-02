# Scenario: Payment Timeout (`payment_timeout`)

## Classification
- **Type:** Intentional defect (opt-in)
- **Engine focus:** PR Intelligence (risky payment PR), Production Intelligence, RCA, AI Fix
- **Status:** Active defect until fixed on `bugfix/payment-timeout` (Phase 5+)

## Expected behaviour
`POST /payments/charge` returns `{status: "authorized", ...}` promptly.

## Faulty behaviour
When enabled: increments payment failure metric, sleeps ~2.5s, returns **HTTP 504**  
`"simulated payment dependency timeout"`.

## Enable / reproduce
```powershell
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8000/admin/faults/payment_timeout
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/payments/charge -ContentType "application/json" -Body '{"order_id":"demo","amount":10}'
```

## Code location
- `app/modules/payments.py` → `charge`

## Tests
- Reproducer: `tests/test_faults.py::test_payment_timeout_reproduces_504`

## Observability evidence
- Elevated latency on `/payments/charge` (histogram → p95/p99)
- `commerce_payment_failures_total`
- HTTP 504 in `commerce_http_requests_total`
