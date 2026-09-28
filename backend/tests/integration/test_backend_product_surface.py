"""Formal route isolation and separate read/delete access to held local data."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import cast
from unittest.mock import Mock

import pytest
from fastapi import FastAPI, Request
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pytest import MonkeyPatch
from starlette.formparsers import MultiPartParser
from starlette.routing import Mount

from game_market_intel.api.local_data_app import (
    LOCAL_DATA_CAPABILITIES,
    LOCAL_DATA_OPERATIONS,
    create_local_data_app,
)
from game_market_intel.api.product_surface import (
    AUTOMATIC_REPORT_CAPABILITIES,
    AUTOMATIC_REPORT_OPERATIONS,
    ProductSurface,
)
from game_market_intel.config import AppSettings

api_app = importlib.import_module("game_market_intel.api.app")

LEGACY_ONLY_OPERATIONS = (
    (
        "GET",
        "/api/examples",
    ),
    (
        "POST",
        "/api/examples/{example_id}/run",
    ),
    (
        "POST",
        "/api/custom/preview",
    ),
    (
        "POST",
        "/api/custom/run",
    ),
    (
        "POST",
        "/api/source-candidates/steam-news/fetch",
    ),
    (
        "POST",
        "/api/game-identities/resolve",
    ),
    (
        "POST",
        "/api/game-identities/wikidata/resolve",
    ),
    (
        "POST",
        "/api/projects",
    ),
    (
        "GET",
        "/api/projects",
    ),
    (
        "GET",
        "/api/projects/{project_id}",
    ),
    (
        "GET",
        "/api/projects/{project_id}/runs/{run_id}/decision-context",
    ),
    (
        "DELETE",
        "/api/projects/{project_id}",
    ),
    (
        "GET",
        "/api/research-report-examples",
    ),
    (
        "POST",
        "/api/research-report-examples/{example_id}/run",
    ),
)


def _settings(root: Path | None = None) -> AppSettings:
    return AppSettings(
        provider="mock",
        research_report_provider="mock",
        project_storage_root=root,
        report_history_root=None,
        _env_file=None,
    )  # type: ignore[call-arg]


def _valid_project_payload() -> dict[str, object]:
    """A representative retired request must never be parsed or persisted."""
    return {
        "capture_id": "12345678-1234-4234-8234-123456789abc",
        "title": "Synthetic retained project",
        "context": {"platforms": ["PC"]},
        "competitor_display_label": "competitors.csv",
        "feedback_display_label": "feedback.txt",
        "feedback_kind": "feedback_txt",
        "input_review_metadata": {
            "competitor_input_kind": "CSV",
            "feedback_input_kind": "TXT",
            "competitor_record_count": 1,
            "feedback_record_count": 1,
            "competitor_source_type_status": "not_supplied",
            "competitor_source_label_coverage": {
                "present_count": 0,
                "total_count": 1,
            },
            "feedback_source_metadata_status": "not_applicable_for_txt",
            "feedback_source_label_coverage": {
                "present_count": 0,
                "total_count": 1,
            },
        },
        "run_metadata": {
            "provider_mode": "offline",
            "public_json_schema_version": "3c.3",
            "safe_analysis_trace": {
                "generated_at": "2026-09-10T00:00:00Z",
                "provider": "mock",
                "model": "deterministic-mock-v1",
                "prompt_version": "mock-competitor-summary-v1",
                "feedback_analyzer_version": "synthetic",
                "opportunity_risk_analyzer_version": "synthetic",
                "recommendation_candidate_analyzer_version": "synthetic",
                "executive_snapshot_analyzer_version": "synthetic",
            },
        },
    }


def _operations(backend: FastAPI) -> set[tuple[str, str]]:
    assert not any(isinstance(route, Mount) for route in backend.routes)
    operations: set[tuple[str, str]] = set()
    for route in backend.routes:
        if isinstance(route, APIRoute):
            assert route.methods is not None
            operations.update((method, route.path) for method in route.methods)
    return operations


@pytest.mark.parametrize("entry", ["default", "module", "local_data"])
def test_exact_app_surface_and_programmatic_openapi(
    entry: str, monkeypatch: MonkeyPatch
) -> None:
    monkeypatch.setattr(api_app, "load_settings", lambda **_: _settings())
    backend = (
        api_app.app
        if entry == "module"
        else create_local_data_app()
        if entry == "local_data"
        else api_app.create_app(settings=_settings())
    )
    operations = (
        LOCAL_DATA_OPERATIONS if entry == "local_data" else AUTOMATIC_REPORT_OPERATIONS
    )
    capabilities = (
        LOCAL_DATA_CAPABILITIES
        if entry == "local_data"
        else AUTOMATIC_REPORT_CAPABILITIES
    )
    assert _operations(backend) == set(operations)
    assert len(backend.routes) == len(operations)
    assert backend.docs_url is backend.redoc_url is backend.openapi_url is None
    schema = backend.openapi()
    assert {
        (method.upper(), path)
        for path, methods in schema["paths"].items()
        for method in methods
    } == set(operations)
    with TestClient(backend) as client:
        assert client.get("/api/health").json() == {
            "data": {
                "status": "ok",
                "runtime": "local-only",
                "capabilities": list(capabilities),
            },
            "warnings": [],
            "errors": [],
        }
        for path in ("/docs", "/redoc", "/openapi.json", "/legacy/api/projects"):
            assert client.get(path).status_code == 404


@pytest.mark.parametrize(
    "value", [None, "", "unknown", "legacy_workbench", 1, False, [], {}]
)
def test_invalid_surface_precedes_all_dependency_resolution(
    value: object, monkeypatch: MonkeyPatch
) -> None:
    blocked = Mock(
        side_effect=AssertionError("Dependency constructed before validation")
    )
    for name in ("load_settings", "FastAPI", "IdentityResolverService"):
        monkeypatch.setattr(api_app, name, blocked)
    with pytest.raises(ValueError, match="^Unsupported application surface[.]$"):
        api_app.create_app(surface=cast(ProductSurface, value))
    blocked.assert_not_called()


@pytest.mark.parametrize("method,template", LEGACY_ONLY_OPERATIONS)
@pytest.mark.parametrize("body_kind", ["valid_json", "invalid_json", "multipart"])
@pytest.mark.parametrize("suffix", ["", "/"])
@pytest.mark.parametrize("switch_attempt", [False, True])
def test_retired_requests_cannot_parse_or_enter_legacy_services(
    method: str,
    template: str,
    body_kind: str,
    suffix: str,
    switch_attempt: bool,
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    root = tmp_path / "synthetic-projects"
    root.mkdir()
    marker = root / "retained.txt"
    marker.write_bytes(b"Synthetic historical data must remain unchanged.\n")
    before = marker.read_bytes()
    blocked = Mock(
        side_effect=AssertionError("Retired request reached application work")
    )
    for name in (
        "ProjectPersistenceService",
        "_configured_project_service",
        "preview_custom_inputs",
        "run_custom_analysis",
        "get_example_pack_by_cli_id",
        "run_example_pack_analysis",
        "run_research_report_example",
        "fetch_steam_news_candidates",
        "HttpxSteamNewsClient",
        "_read_limited_upload",
    ):
        assert not hasattr(api_app, name)
    monkeypatch.setenv("GMI_PROJECT_STORAGE_ROOT", str(root))
    backend = api_app.create_app(settings=_settings(root))
    for name in ("body", "json", "form"):
        monkeypatch.setattr(Request, name, blocked)
    monkeypatch.setattr(MultiPartParser, "parse", blocked)
    url = (
        template.format(
            project_id="project-synthetic",
            run_id="run-synthetic",
            example_id="synthetic-foundation"
            if "research-report" in template
            else "hades",
        )
        + suffix
    )
    headers = {}
    if switch_attempt:
        url += "?surface=legacy_workbench&debug=true&legacy=true"
        headers = {
            "X-Surface": "legacy_workbench",
            "X-Debug": "true",
            "X-Legacy": "true",
            "Cookie": "surface=legacy_workbench; debug=true; legacy=true",
        }
    with TestClient(backend) as client:
        if body_kind == "multipart":
            response = client.request(
                method,
                url,
                headers=headers,
                data={"title": "Synthetic custom request"},
                files={
                    "competitors": (
                        "competitors.csv",
                        b"name,genre,platforms\nA,RPG,PC\n",
                    ),
                    "feedback": (
                        "feedback.txt",
                        b"Synthetic responsive combat feedback.",
                    ),
                },
            )
        elif body_kind == "invalid_json":
            response = client.request(
                method,
                url,
                headers={**headers, "Content-Type": "application/json"},
                content=b'{"private-input":',
            )
        else:
            payload = (
                _valid_project_payload()
                if template == "/api/projects" and method == "POST"
                else {"mode": "igdb_id", "igdb_id": 1942}
                if template == "/api/game-identities/resolve"
                else {"game_name": "Synthetic Quest"}
                if template == "/api/game-identities/wikidata/resolve"
                else {"app_ids": [570]}
                if "steam-news" in template
                else {}
            )
            response = client.request(method, url, headers=headers, json=payload)
        assert response.status_code == 404
        assert response.json() == {"detail": "Not Found"}
        assert not response.history
    blocked.assert_not_called()
    assert list(root.iterdir()) == [marker]
    assert marker.read_bytes() == before
    assert _operations(backend) == set(AUTOMATIC_REPORT_OPERATIONS)


def test_surface_is_fixed_per_app_even_after_another_factory_is_created() -> None:
    automatic = api_app.create_app(settings=_settings())
    local_data = create_local_data_app()
    assert _operations(automatic) == set(AUTOMATIC_REPORT_OPERATIONS)
    assert _operations(local_data) == set(LOCAL_DATA_OPERATIONS)
    with TestClient(automatic) as client:
        assert client.get("/api/projects").status_code == 404
    with TestClient(local_data) as client:
        assert client.get("/api/projects").status_code == 503
        assert client.get("/api/examples").status_code == 404
