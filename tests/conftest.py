import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.faults import disable


@pytest.fixture
def client():
    # Run FastAPI startup and shutdown events for every test.
    with TestClient(app) as test_client:
        for scenario in (
            "tax_null",
            "inventory_keyerror",
            "db_session_leak",
            "payment_timeout",
        ):
            disable(scenario)

        yield test_client

        for scenario in (
            "tax_null",
            "inventory_keyerror",
            "db_session_leak",
            "payment_timeout",
        ):
            disable(scenario)
