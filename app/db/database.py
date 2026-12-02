from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings
from app.core.metrics import DB_CONNECTIONS_IN_USE

if settings.database_url.startswith("sqlite:///./"):
    Path("./data").mkdir(parents=True, exist_ok=True)
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


@event.listens_for(engine, "checkout")
def _on_checkout(dbapi_connection, connection_record, connection_proxy):
    DB_CONNECTIONS_IN_USE.inc()


@event.listens_for(engine, "checkin")
def _on_checkin(dbapi_connection, connection_record):
    DB_CONNECTIONS_IN_USE.dec()


class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
