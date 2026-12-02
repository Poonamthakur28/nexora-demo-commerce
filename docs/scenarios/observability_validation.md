# Observability Validation Guide

## Prerequisites

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
# Optional traces:
python -m pip install -r requirements-otel.txt
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4318/v1/traces"
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Keep the app **local** (`127.0.0.1`). Do not expose it publicly.

## Automated validation

```powershell
python scripts/validate_scenarios.py --scenario all --base-url http://127.0.0.1:8000
python scripts/validate_scenarios.py --scenario payment_timeout
```

Each scenario check asserts:
- Expected HTTP status (faulty and recovered)
- Correlation ID presence / propagation
- Prometheus metric movement where applicable
- Cleanup / recovery after fault disable

## Manual signal checklist

| Signal | How to verify |
|---|---|
| Request ID | Response header `x-request-id`; echoed in `/health` JSON |
| Correlation ID | Response header `x-correlation-id` |
| Trace ID | Header `x-trace-id` **only when OTel active** |
| Metrics | `GET /metrics` — counters/histograms/gauges listed in telemetry mapping |
| Logs | stdout JSON includes `service`, `environment`, `deployment_version`, IDs |
| Traces | Collector (Tempo/Jaeger OTLP) receives FastAPI (+ SQLAlchemy) spans |

## Traffic generation (healthy baseline)

```powershell
python scripts/generate_test_traffic.py --profile mixed --duration 20 --rate 2 --max-requests 40
python scripts/generate_test_traffic.py --profile browse --duration 10
```

Profiles: `mixed`, `browse`, `cart`, `checkout`, `orders`, `payments`, `inventory`.

Hard caps (enforced in code): duration ≤ 300s, rate ≤ 20/s, requests ≤ 500.

## Incident simulation

```powershell
python scripts/simulate_incident.py --scenario inventory_failure --duration 15 --rate 2
python scripts/simulate_incident.py --scenario recovery --duration 10
```

Scenarios: `payment_timeout`, `inventory_failure`, `database_leak`, `slow_order_processing`, `tax_failure`, `authentication_risk`, `recovery`.

## Pytest coverage

```powershell
python -m pytest tests -q
```

Includes OTel enabled (in-memory exporter) and disabled modes, simulation, traffic, validation, and Phase 2 regression tests.
