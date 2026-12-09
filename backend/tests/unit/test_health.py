import inspect

from fastapi.testclient import TestClient

import app.db.session as db_session
from app.api.v1.endpoints.status import get_status
from app.main import app


def test_health_response_describes_only_the_running_api() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "CHIETA Data Lab API",
        "version": "0.2.0",
        "environment": "development",
    }
    assert response.headers["x-request-id"]


def test_status_marks_unimplemented_services_as_unconfigured(monkeypatch) -> None:
    class UnconfiguredDatabase:
        database_url = None

    db_session.get_engine.cache_clear()
    monkeypatch.setattr(db_session, "get_settings", lambda: UnconfiguredDatabase())
    with TestClient(app) as client:
        response = client.get("/api/v1/status")

    assert response.status_code == 200
    assert {item["name"]: item["status"] for item in response.json()["capabilities"]} == {
        "database": "not_configured",
        "authentication": "development_only",
        "local_password_authentication": "enabled",
        "object_storage": "local",
    }


def test_openapi_is_served_at_the_documented_location() -> None:
    with TestClient(app) as client:
        response = client.get("/openapi.json")

    assert response.status_code == 200
    assert "/api/v1/health" in response.json()["paths"]


def test_status_handler_does_not_run_sync_database_check_on_event_loop() -> None:
    assert not inspect.iscoroutinefunction(get_status)
