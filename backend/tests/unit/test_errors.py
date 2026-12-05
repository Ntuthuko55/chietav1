import asyncio
import json

from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.core.exceptions import validation_error_handler
from app.main import app


def test_not_found_response_uses_problem_json_and_trace_identifier() -> None:
    with TestClient(app) as client:
        response = client.get("/missing")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.headers["x-request-id"] == response.json()["traceId"]
    assert response.json()["code"] == "NOT_FOUND"


def test_method_not_allowed_response_includes_allow_header() -> None:
    with TestClient(app) as client:
        response = client.post("/api/v1/health")

    assert response.status_code == 405
    assert "GET" in response.headers["allow"]
    assert response.headers["content-type"].startswith("application/problem+json")


def test_validation_error_does_not_return_input_values() -> None:
    request = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/items",
            "headers": [],
            "query_string": b"",
            "server": ("testserver", 80),
            "client": ("testclient", 1),
            "scheme": "http",
            "state": {"trace_id": "test-correlation-id"},
        }
    )
    error = RequestValidationError(
        [
            {
                "type": "missing",
                "loc": ("query", "secret"),
                "msg": "Field required",
                "input": "user-entered-value",
            }
        ]
    )

    response = asyncio.run(validation_error_handler(request, error))
    body = json.loads(response.body)

    assert response.status_code == 422
    assert response.media_type == "application/problem+json"
    assert body["code"] == "VALIDATION_ERROR"
    assert body["traceId"] == "test-correlation-id"
    assert "user-entered-value" not in response.body.decode()
