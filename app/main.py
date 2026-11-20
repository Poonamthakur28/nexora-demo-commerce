import logging, time
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from app.core.config import settings
from app.core.logging import configure_logging
from app.core.telemetry import configure_otel
from app.core.metrics import REQUESTS, LATENCY, response as metrics_response
from app.db.database import Base, SessionLocal, engine
from app.db.models import Product
from app.modules import products, inventory, cart, orders, payments, admin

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
    started, status = time.perf_counter(), 500
    try:
        result = await call_next(request)
        status = result.status_code
        return result
    except Exception:
        log.exception("unhandled request exception",
                      extra={"request_id": request.headers.get("x-request-id", "")})
        return JSONResponse(status_code=500, content={"detail": "internal server error"})
    finally:
        path = request.url.path
        REQUESTS.labels(request.method, path, str(status)).inc()
        LATENCY.labels(request.method, path).observe(time.perf_counter() - started)

@app.get("/health")
def health():
    return {"status": "ok", "service": settings.otel_service_name, "version": settings.app_version}

@app.get("/ready")
def ready():
    with engine.connect() as conn:
        conn.exec_driver_sql("SELECT 1")
    return {"status": "ready"}

@app.get("/metrics", include_in_schema=False)
def metrics():
    return metrics_response()

for module in (products, inventory, cart, orders, payments, admin):
    app.include_router(module.router)

configure_otel(app)
