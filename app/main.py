import logging
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.core.config import settings
from app.core.correlation import (
    CORRELATION_ID_HEADER,
    REQUEST_ID_HEADER,
    bind_request_ids,
    get_request_id,
)
from app.core.logging import configure_logging
from app.core.metrics import HTTP_ERRORS, LATENCY, REQUESTS
from app.core.metrics import response as metrics_response
from app.core.telemetry import annotate_current_span, configure_otel, get_current_trace_id
from app.db.database import Base, SessionLocal, engine
from app.db.models import Product
from app.modules import admin, auth, cart, checkout, inventory, orders, payments, products

configure_logging()
log = logging.getLogger("nexora.demo")
app = FastAPI(title="Nexora Demo Commerce", version=settings.app_version,
              description="Independent e-commerce target for Nexora RCA testing.")

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.scalar(select(Product.id).limit(1)) is None:
            db.add_all([
                Product(id="sku-coffee", name="Demo Coffee", price=12.50, stock=50),
                Product(id="sku-mug", name="Demo Mug", price=8.00, stock=30),
                Product(id="sku-missing-stock", name="Stock Edge Case", price=5.00, stock=10),
            ])
            db.commit()
    log.info("commerce application started")

@app.middleware("http")
async def observe(request: Request, call_next):
    request_id, correlation_id = bind_request_ids(
        request.headers.get(REQUEST_ID_HEADER),
        request.headers.get(CORRELATION_ID_HEADER),
    )
    annotate_current_span(
        request_id=request_id,
        correlation_id=correlation_id,
        http_route=request.url.path,
        service_name=settings.otel_service_name,
        deployment_environment=settings.app_env,
        deployment_version=settings.app_version,
    )
    started, status = time.perf_counter(), 500
    try:
        result = await call_next(request)
        status = result.status_code
        result.headers[REQUEST_ID_HEADER] = request_id
        result.headers[CORRELATION_ID_HEADER] = correlation_id
        trace_id = get_current_trace_id()
        if trace_id:
            result.headers["x-trace-id"] = trace_id
        return result
    except Exception:
        log.exception(
            "unhandled request exception",
            extra={
                "request_id": request_id,
                "correlation_id": correlation_id,
                "endpoint": request.url.path,
                "trace_id": get_current_trace_id(),
            },
        )
        error = JSONResponse(status_code=500, content={"detail": "internal server error"})
        error.headers[REQUEST_ID_HEADER] = request_id
        error.headers[CORRELATION_ID_HEADER] = correlation_id
        trace_id = get_current_trace_id()
        if trace_id:
            error.headers["x-trace-id"] = trace_id
        return error
    finally:
        path = request.url.path
        REQUESTS.labels(request.method, path, str(status)).inc()
        LATENCY.labels(request.method, path).observe(time.perf_counter() - started)
        if status >= 500:
            HTTP_ERRORS.labels(request.method, path, str(status)).inc()

@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": settings.otel_service_name,
        "version": settings.app_version,
        "request_id": get_request_id(),
    }

@app.get("/ready")
def ready():
    with engine.connect() as conn:
        conn.exec_driver_sql("SELECT 1")
    return {"status": "ready"}

@app.get("/metrics", include_in_schema=False)
def metrics():
    return metrics_response()

for module in (products, inventory, cart, orders, payments, admin, checkout, auth):
    app.include_router(module.router)

configure_otel(app)
