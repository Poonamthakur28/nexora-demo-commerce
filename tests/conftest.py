import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.faults import SCENARIOS, disable

OPERATOR_HEADERS = {"x-demo-user": "demo-operator", "x-demo-role": "operator"}
ADMIN_HEADERS = {"x-demo-user": "demo-admin", "x-demo-role": "admin"}
VIEWER_HEADERS = {"x-demo-user": "demo-viewer", "x-demo-role": "viewer"}


@pytest.fixture
def client():
    # Run FastAPI startup and shutdown events for every test.
    with TestClient(app) as test_client:
        for scenario in SCENARIOS:
            disable(scenario)

        yield test_client

        for scenario in SCENARIOS:
            disable(scenario)


@pytest.fixture
def operator_headers():
    return dict(OPERATOR_HEADERS)


@pytest.fixture
def admin_headers():
    return dict(ADMIN_HEADERS)


@pytest.fixture
def viewer_headers():
    return dict(VIEWER_HEADERS)
