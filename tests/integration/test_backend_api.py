import importlib
import json
import re
from collections.abc import Iterable, Mapping
from typing import Any

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from game_market_intel.config import AppSettings, load_settings
from game_market_intel.examples import (
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)

api_app = importlib.import_module("game_market_intel.api.app")

_EXPECTED_EXPORT_FIELDS = {
    "schema_version",
    "normalized_inputs",
    "competitor_summary",
    "player_feedback_themes",
    "opportunities_and_risks",
    "recommendation_candidates",
    "executive_snapshot",
    "evidence_audit",
    "source_register",
    "analysis_trace",
    "provider_metadata",
    "generated_at",
    "markdown",
}
_FORBIDDEN_BACKEND_FIELD_NAMES = {
    "connector",
    "crawler",
    "generated_snapshot",
    "project_load",
    "raw_input",
    "run_history",
    "source_connector",
    "source_freshness",
    "source_score",
    "url_fetch",
    "url_validation",
}
_SECRET_VALUE_PATTERNS = (
    re.compile(r"(?<![A-Za-z])sk-[A-Za-z0-9_-]{8,}"),
    re.compile(r"\.env", re.IGNORECASE),
    re.compile(r"traceback", re.IGNORECASE),
)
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


def _walk_keys(value: Any) -> Iterable[str]:
    if isinstance(value, Mapping):
        for key, nested in value.items():
            yield str(key)
            yield from _walk_keys(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from _walk_keys(nested)


def _assert_no_forbidden_backend_fields(payload: Mapping[str, Any]) -> None:
    keys = {key.lower() for key in _walk_keys(payload)}
    assert sorted(_FORBIDDEN_BACKEND_FIELD_NAMES & keys) == []


def _assert_safe_serialized_payload(payload: Mapping[str, Any]) -> None:
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    for pattern in _SECRET_VALUE_PATTERNS:
        assert pattern.search(serialized) is None


def _assert_safe_error_payload(payload: Mapping[str, Any]) -> None:
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True).lower()
    for marker in _UNSAFE_ERROR_MARKERS:
        assert marker.lower() not in serialized


def _run_example(client: TestClient, example_id: str) -> Mapping[str, Any]:
    response = client.post(f"/api/examples/{example_id}/run")
    assert response.status_code == 200
    payload = _envelope(response.json())
    assert payload["errors"] == []
    assert payload["warnings"] == []
    data = payload["data"]
    assert isinstance(data, dict)
    return data


def _assert_example_run_contract(data: Mapping[str, Any], example_id: str) -> None:
    assert set(data) == {
        "example",
        "rendered_markdown",
        "json_export",
        "run_metadata",
        "analysis_trace",
        "executive_snapshot",
        "evidence_audit",
        "source_register",
    }
    assert data["example"]["id"] == example_id

    export = data["json_export"]
    assert isinstance(export, dict)
    assert set(export) == _EXPECTED_EXPORT_FIELDS
    assert export["schema_version"] == "3c.3"
    assert export["markdown"] == data["rendered_markdown"]
    assert export["analysis_trace"] == data["analysis_trace"]
    assert export["executive_snapshot"] == data["executive_snapshot"]
    assert export["evidence_audit"] == data["evidence_audit"]
    assert export["source_register"] == data["source_register"]
    assert export["provider_metadata"] == {
        "provider": "mock",
        "model": "deterministic-mock-v1",
        "prompt_version": "mock-competitor-summary-v1",
        "mode": "offline",
    }

    run_metadata = data["run_metadata"]
    assert run_metadata == {
        "schema_version": "3c.3",
        "generated_at": export["generated_at"],
        "provider": "mock",
        "model": "deterministic-mock-v1",
        "prompt_version": "mock-competitor-summary-v1",
        "provider_mode": "offline",
    }
    assert data["analysis_trace"]["provider"] == "mock"
    assert data["analysis_trace"]["model"] == "deterministic-mock-v1"
    assert data["executive_snapshot"]["classification"] == "analysis/inference"
    assert data["evidence_audit"]
    assert data["source_register"]
    _assert_no_forbidden_backend_fields(data)
    _assert_safe_serialized_payload(data)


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
        "capabilities": ["examples_catalogue", "example_run"],
    }


def test_backend_exposes_only_phase_4c_c8_local_mvp_paths(
    monkeypatch: MonkeyPatch,
) -> None:
    route_paths = {
        route.path
        for route in _client(monkeypatch).app.routes
        if hasattr(route, "path")
    }

    assert route_paths == {
        "/api/health",
        "/api/examples",
        "/api/examples/{example_id}/run",
    }


def test_examples_catalogue_returns_safe_metadata_only(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _client(monkeypatch).get("/api/examples")

    assert response.status_code == 200
    payload = _envelope(response.json())
    assert payload["errors"] == []
    data = payload["data"]
    assert isinstance(data, dict)
    assert data == {
        "examples": [
            {
                "id": "hades",
                "label": "Hades bundled sample",
                "description": (
                    "Bundled offline sample for the default portfolio demo; "
                    "illustrative and not statistically representative."
                ),
                "service_path": "sample",
            },
            {
                "id": "trails-first-chapter",
                "label": "Trails in the Sky 1st Chapter offline example pack",
                "description": (
                    "Checked-in illustrative offline CSV/TXT example pack; not live "
                    "research or representative market data."
                ),
                "service_path": "custom",
            },
        ]
    }
    serialized = json.dumps(data, ensure_ascii=False, sort_keys=True)
    assert "rendered_markdown" not in serialized
    assert "json_export" not in serialized
    assert ".codex" not in serialized.lower()
    assert "data/examples" not in serialized.replace("\\", "/")


def test_hades_example_run_returns_backend_envelope_contract(
    monkeypatch: MonkeyPatch,
) -> None:
    data = _run_example(_client(monkeypatch), "hades")

    _assert_example_run_contract(data, "hades")


def test_trails_example_run_returns_backend_envelope_contract(
    monkeypatch: MonkeyPatch,
) -> None:
    data = _run_example(_client(monkeypatch), "trails-first-chapter")

    _assert_example_run_contract(data, "trails-first-chapter")


def test_unknown_example_id_returns_safe_error_envelope(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _client(monkeypatch).post("/api/examples/missing-example/run")

    assert response.status_code == 404
    payload = _envelope(response.json())
    assert payload["data"] is None
    assert payload["warnings"] == []
    assert payload["errors"] == [
        {
            "category": "unknown_example_id",
            "message": (
                "Unknown example ID. Available example IDs: "
                "hades, trails-first-chapter."
            ),
            "field": "example_id",
        }
    ]
    _assert_safe_serialized_payload(payload)
    _assert_safe_error_payload(payload)


def test_provider_configuration_failure_returns_safe_error_envelope(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    client = TestClient(
        api_app.create_app(
            settings=AppSettings(
                provider="openai",
                openai_api_key=None,
                openai_model=None,
            )
        )
    )

    response = client.post("/api/examples/hades/run")

    assert response.status_code == 500
    payload = _envelope(response.json())
    assert payload == {
        "data": None,
        "warnings": [],
        "errors": [
            {
                "category": "analysis_failed",
                "message": "The selected example could not be analyzed.",
                "field": "example_id",
            }
        ],
    }
    _assert_safe_error_payload(payload)


def test_unexpected_internal_error_returns_safe_error_envelope(
    monkeypatch: MonkeyPatch,
) -> None:
    unsafe_message = (
        r"Traceback C:\Users\Sco-zt\.codex\secret.env "
        "OPENAI_API_KEY=sk-test prompt raw provider payload token secret"
    )

    def fail_get_example_pack_by_cli_id(_example_id: str) -> Any:
        raise RuntimeError(unsafe_message)

    monkeypatch.setattr(
        api_app,
        "get_example_pack_by_cli_id",
        fail_get_example_pack_by_cli_id,
    )
    client = TestClient(
        api_app.create_app(settings=load_settings(env_file=None)),
        raise_server_exceptions=False,
    )

    response = client.post("/api/examples/hades/run")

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


def test_example_run_uses_registry_and_shared_service_path(
    monkeypatch: MonkeyPatch,
) -> None:
    example_pack = get_example_pack_by_cli_id("hades")
    result = run_example_pack_analysis(
        example_pack,
        settings=load_settings(env_file=None),
    )
    calls: list[tuple[str, str]] = []

    def fake_get_example_pack_by_cli_id(example_id: str) -> Any:
        calls.append(("registry", example_id))
        return example_pack

    def fake_run_example_pack_analysis(
        selected_example_pack: Any,
        *,
        settings: Any = None,
    ) -> Any:
        calls.append(("shared_service", selected_example_pack.cli_id))
        assert settings is not None
        assert settings.provider == "mock"
        return result

    monkeypatch.setattr(
        api_app,
        "get_example_pack_by_cli_id",
        fake_get_example_pack_by_cli_id,
    )
    monkeypatch.setattr(
        api_app,
        "run_example_pack_analysis",
        fake_run_example_pack_analysis,
    )

    data = _run_example(_client(monkeypatch), "hades")

    assert calls == [("registry", "hades"), ("shared_service", "hades")]
    _assert_example_run_contract(data, "hades")
