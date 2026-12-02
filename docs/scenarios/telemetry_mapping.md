# Telemetry Mapping

How application signals map to Nexora Production Intelligence / RCA inputs.

GitHub PR/commit metadata is **not** telemetry. Keep engineering events and runtime signals distinct.

## Correlation identifiers

| Field | Source | Propagated via |
|---|---|---|
| `request_id` | Generated or inbound `x-request-id` | Response header, logs, span attr |
| `correlation_id` | Generated or inbound `x-correlation-id` | Response header, logs, span attr |
| `trace_id` | Active OpenTelemetry span | Logs, `x-trace-id` when OTel on |
| `service` | `OTEL_SERVICE_NAME` / settings | Logs, OTel resource |
| `environment` | `APP_ENV` | Logs, OTel `deployment.environment` |
| `deployment_version` | `APP_VERSION` | Logs, OTel resource |

## Prometheus metrics

| Metric | Type | Use |
|---|---|---|
| `commerce_http_requests_total` | Counter | Request count by method/path/status |
| `commerce_http_errors_total` | Counter | Status ≥ 500 |
| `commerce_http_request_duration_seconds` | Histogram | Latency; derive p50/p95/p99 via `histogram_quantile` |
| `commerce_orders_total` | Counter | Successful orders/checkouts |
| `commerce_order_failures_total` | Counter | Order/checkout validation failures |
| `commerce_payment_failures_total` | Counter | Payment timeout path |
| `commerce_inventory_failures_total` | Counter | Inventory miss / keyerror |
| `commerce_db_query_duration_seconds` | Histogram | Query timing by operation |
| `commerce_db_connections_in_use` | Gauge | Checkout/checkin pool activity |
| `commerce_demo_db_connections_held` | Gauge | Intentional leak holds |
| `commerce_checkouts_total` | Counter | Checkout commits |
| `commerce_auth_denials_total` | Counter | RBAC denials |

## Logs (stdout JSON)

Always attempted fields: `timestamp`, `level`, `logger`, `message`, `service`, `environment`, `deployment_version`.  
Contextual when present: `request_id`, `correlation_id`, `trace_id`, `endpoint`, `operation`, `scenario`, `order_id`, `product_id`, `exception`.

## Traces (optional OTel)

Activation: set `OTEL_EXPORTER_OTLP_ENDPOINT` and install `requirements-otel.txt`.

Instrumentation:
- FastAPI (HTTP server spans); health/ready/metrics excluded
- SQLAlchemy engine (DB spans) when `opentelemetry-instrumentation-sqlalchemy` is installed

Resource attributes: `service.name`, `service.version`, `deployment.environment`, `deployment.version`.  
Span attributes (middleware): `request_id`, `correlation_id`, `http_route`, service/deployment fields.

When OTel packages or endpoint are absent, the app runs normally with metrics + logs only.

## Scenario → primary signals

| Scenario | HTTP | Metrics | Notes |
|---|---|---|---|
| payment_timeout | main: 504 / bugfix: 200 after retries | payment_failures, latency | Simulated dependency timeout; remediated path authorizes |
| inventory_failure | 500 | inventory_failures, http_errors | KeyError on missing stock map key |
| database_leak | 200 on leak call | db_connections_held | Requires fault enabled; restart to free |
| tax_failure | 500 | http_errors | Null subtotal TypeError |
| slow_order_processing | 200 slow | latency, db_query_duration | N+1 pattern |
| authentication_risk | 200 bypass / 403 secure | auth_denials (secure path) | Demo headers only |
| recovery | 200 | normalize after disable | Explicit cleanup scenario |

## Freshness expectations

| Signal | Freshness |
|---|---|
| Metrics scrape | Immediate on `/metrics` |
| Logs | Synchronous stdout |
| Traces | Exporter batching delay (seconds) when OTLP enabled |
| Simulated incidents | Only while CLI runs; faults cleaned up by default |
