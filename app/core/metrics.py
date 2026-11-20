from fastapi import Response
from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
REQUESTS = Counter("commerce_http_requests_total", "HTTP requests", ["method", "path", "status"])
LATENCY = Histogram("commerce_http_request_duration_seconds", "HTTP request duration", ["method", "path"])
ORDERS = Counter("commerce_orders_total", "Orders created")
PAYMENT_FAILURES = Counter("commerce_payment_failures_total", "Payment failures")
DB_LEAK_HOLDS = Gauge("commerce_demo_db_connections_held", "Demo DB connections retained")

def response():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
