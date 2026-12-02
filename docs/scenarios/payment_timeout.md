# Scenario: Payment Timeout (`payment_timeout`)

## Classification
- **Type:** Intentional defect (opt-in on `main`); remediated on `bugfix/payment-timeout`
- **Engine focus:** PR Intelligence (risky payment PR), Production Intelligence, RCA, AI Fix
- **Status:** Fixed on this branch — bounded retries with backoff authorize instead of returning 504

## Expected behaviour (this branch)
`POST /payments/charge` with `payment_timeout` enabled:
- Performs up to `max_retries` attempts with `backoff_seconds` between attempts
- Increments `commerce_payment_failures_total` on intermediate attempts
- Returns **HTTP 200** `{status: "authorized", ...}` after the retry budget
- Honors optional `idempotency_key` to avoid duplicate authorizations

## Faulty behaviour (still on `main`)
When enabled on `main`: increments payment failure metric, sleeps ~2.5s, returns **HTTP 504**  
`"simulated payment dependency timeout"`.

Reproduce the original failure on `main` with `tests/test_faults.py::test_payment_timeout_reproduces_504`.

## Enable / exercise remediated path
```powershell
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8000/admin/faults/payment_timeout
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/payments/charge -ContentType "application/json" -Body '{"order_id":"demo","amount":10,"idempotency_key":"demo-1"}'
# Expect 200 authorized on this branch
```

## Code location
- `app/modules/payments.py` → `charge`
- `app/modules/payment_config.py` → retry / backoff / idempotency settings

## Tests
- Remediation: `tests/regression/test_payment_timeout_fix.py`
- Branch-adjusted reproducer: `tests/test_faults.py::test_payment_timeout_reproduces_504` (expects 200 here)
- Incident/validate: expect authorized HTTP 200 while `payment_timeout` is enabled

## Observability evidence
- Elevated latency on `/payments/charge` from retry backoff
- `commerce_payment_failures_total` increments during intermediate attempts
- Final request counted as HTTP 200 (not 504) on this branch
