from fastapi import Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

# Latency buckets sized for p50 / p95 / p99 observation on a local demo service.
_LATENCY_BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
_QUERY_BUCKETS = (0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5)

REQUESTS = Counter(
    "commerce_http_requests_total",
    "HTTP request count",
    ["method", "path", "status"],
)
HTTP_ERRORS = Counter(
    "commerce_http_errors_total",
    "HTTP responses with status >= 500",
    ["method", "path", "status"],
)
LATENCY = Histogram(
    "commerce_http_request_duration_seconds",
    "HTTP request latency (use histogram_quantile for p50/p95/p99)",
    ["method", "path"],
    buckets=_LATENCY_BUCKETS,
)
ORDERS = Counter("commerce_orders_total", "Orders created successfully")
ORDER_FAILURES = Counter(
    "commerce_order_failures_total",
    "Order processing failures",
    ["reason"],
)
ORDER_QUERY_COUNT = Counter(
    "commerce_order_db_queries_total",
    "Database queries executed while creating an order",
    ["mode"],
)
PAYMENT_FAILURES = Counter("commerce_payment_failures_total", "Payment failures")
INVENTORY_FAILURES = Counter(
    "commerce_inventory_failures_total",
    "Inventory operation failures",
    ["operation"],
)
DB_QUERY_DURATION = Histogram(
    "commerce_db_query_duration_seconds",
    "Database query duration",
    ["operation"],
    buckets=_QUERY_BUCKETS,
)
DB_CONNECTIONS_IN_USE = Gauge(
    "commerce_db_connections_in_use",
    "Approximate DB connections currently checked out",
)
DB_LEAK_HOLDS = Gauge(
    "commerce_demo_db_connections_held",
    "Demo DB connections retained by intentional leak scenario",
)
CHECKOUTS = Counter("commerce_checkouts_total", "Checkout attempts completed")
AUTH_DENIALS = Counter(
    "commerce_auth_denials_total",
    "Authorization denials",
    ["endpoint"],
)


def response():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
