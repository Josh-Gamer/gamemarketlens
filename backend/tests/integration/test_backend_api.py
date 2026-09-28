import importlib
import json
from collections.abc import Mapping
from typing import Any

import httpx2
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pytest import MonkeyPatch
from starlette.exceptions import HTTPException

from game_market_intel.api.product_surface import (
    AUTOMATIC_REPORT_CAPABILITIES,
    AUTOMATIC_REPORT_OPERATIONS,
)
from game_market_intel.config import load_settings

api_app = importlib.import_module("game_market_intel.api.app")

_UNSAFE_ERROR_MARKERS = (
    "Traceback",
    "C:\\Users",
    ".codex",
    ".env",
    "OPENAI_API_KEY",
    "sk-",
    "prompt",
    "raw provider payload",
    "provider payload",
    "raw upload",
    "token",
    "secret",
)


def _client(monkeypatch: MonkeyPatch) -> TestClient:
    monkeypatch.delenv("GMI_PROVIDER", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    return TestClient(api_app.create_app(settings=load_settings(env_file=None)))


def _envelope(response_payload: Mapping[str, Any]) -> Mapping[str, Any]:
    assert set(response_payload) == {"data", "warnings", "errors"}
    assert isinstance(response_payload["warnings"], list)
    assert isinstance(response_payload["errors"], list)
    return response_payload


def _assert_safe_error_payload(payload: Mapping[str, Any]) -> None:
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True).lower()
    for marker in _UNSAFE_ERROR_MARKERS:
        assert marker.lower() not in serialized


def test_fastapi_testclient_uses_current_starlette_http_client() -> None:
    assert issubclass(TestClient, httpx2.Client)


def test_backend_app_imports_and_reports_local_health(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _client(monkeypatch).get("/api/health")

    assert response.status_code == 200
    payload = _envelope(response.json())
    assert payload["errors"] == []
    assert payload["data"] == {
        "status": "ok",
        "runtime": "local-only",
        "capabilities": list(AUTOMATIC_REPORT_CAPABILITIES),
    }


def test_backend_exposes_only_approved_local_mvp_paths(
    monkeypatch: MonkeyPatch,
) -> None:
    app = _client(monkeypatch).app
    assert isinstance(app, FastAPI)
    route_paths = {route.path for route in app.routes if hasattr(route, "path")}

    assert route_paths == {path for _, path in AUTOMATIC_REPORT_OPERATIONS}


def test_unexpected_internal_error_returns_safe_error_envelope(
    monkeypatch: MonkeyPatch,
) -> None:
    unsafe_message = (
        r"Traceback C:\Users\Sco-zt\.codex\secret.env "
        "OPENAI_API_KEY=sk-test prompt raw provider payload token secret"
    )

    backend: FastAPI = api_app.create_app(settings=load_settings(env_file=None))

    @backend.get("/synthetic-error")
    def synthetic_error() -> None:
        raise RuntimeError(unsafe_message)

    client = TestClient(backend, raise_server_exceptions=False)
    response = client.get("/synthetic-error")

    assert response.status_code == 500
    payload = _envelope(response.json())
    assert payload == {
        "data": None,
        "warnings": [],
        "errors": [
            {
                "category": "unexpected_internal",
                "message": (
                    "The local backend wrapper encountered an unexpected error."
                ),
                "field": None,
            }
        ],
    }
    _assert_safe_error_payload(payload)


def test_http_handler_keeps_method_not_allowed(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _client(monkeypatch).put(
        "/api/health",
        content=b"SYNTHETIC_PRIVATE_BODY",
        headers={"Content-Type": "multipart/form-data; boundary=broken-boundary"},
    )

    assert response.status_code == 405
    assert response.json() == {"detail": "Method Not Allowed"}


def test_http_handler_keeps_unrelated_route_not_found(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _client(monkeypatch).post(
        "/api/not-a-custom-operation",
        content=b"SYNTHETIC_PRIVATE_BODY",
        headers={"Content-Type": "multipart/form-data; boundary=broken-boundary"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_http_handler_does_not_hide_endpoint_http_400(
    monkeypatch: MonkeyPatch,
) -> None:
    async def fail() -> None:
        raise HTTPException(
            status_code=400,
            detail="Endpoint HTTP 400",
        )

    backend = api_app.create_app(settings=load_settings(env_file=None))
    backend.add_api_route("/synthetic-http-error", fail, methods=["POST"])
    response = TestClient(backend).post("/synthetic-http-error")

    assert response.status_code == 400
    assert response.json() == {"detail": "Endpoint HTTP 400"}
