import importlib
import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pytest import MonkeyPatch
from starlette.datastructures import UploadFile as StarletteUploadFile

from game_market_intel.config import AppSettings, load_settings
from game_market_intel.examples import (
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)
from game_market_intel.ingestion import (
    MAX_UPLOAD_BYTES,
    CustomContextPreviewField,
    CustomInputPreview,
)

api_app = importlib.import_module("game_market_intel.api.app")

_ROOT = Path(__file__).resolve().parents[2]
_SAMPLE_DIR = _ROOT / "data" / "sample"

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
    return TestClient(
        api_app.create_app(
            surface="legacy_workbench", settings=load_settings(env_file=None)
        )
    )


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


def _sample_competitors() -> bytes:
    return (_SAMPLE_DIR / "competitors.csv").read_bytes()


def _sample_feedback_txt() -> bytes:
    return (_SAMPLE_DIR / "player_feedback.txt").read_bytes()


def _feedback_csv_with_source_metadata() -> bytes:
    rows = (
        "source_label,source_url,source_type,feedback",
        (
            "CSV row 1,https://example.com/reviews/1,store review,"
            "Combat feels responsive and weapon variety keeps runs interesting."
        ),
        (
            "CSV row 2,,forum excerpt,"
            "Dialogue makes failed runs feel like story progress."
        ),
        (
            "CSV row 3,https://example.com/reviews/3,,"
            "Some upgrade choices were hard to understand during first runs."
        ),
        ("CSV row 4,,,Repeated rooms became familiar but dialogue helped momentum."),
    )
    return ("\n".join(rows) + "\n").encode("utf-8")


def _custom_form_data(**overrides: str | None) -> dict[str, str]:
    data = {
        "title": "Custom Hades",
        "target_market": "North America",
        "platforms": "PC; Nintendo Switch",
        "genre": "Action roguelike",
        "audience": "Players interested in replayable combat",
        "business_question": "What positioning signals should be considered?",
    }
    for key, value in overrides.items():
        if value is None:
            data.pop(key, None)
        else:
            data[key] = value
    return data


def _post_custom(
    client: TestClient,
    path: str,
    *,
    form_overrides: Mapping[str, str | None] | None = None,
    competitor_bytes: bytes | None = None,
    competitor_filename: str = "competitors.csv",
    feedback_bytes: bytes | None = None,
    feedback_filename: str = "player_feedback.txt",
    include_competitors: bool = True,
    include_feedback: bool = True,
) -> Any:
    data = _custom_form_data(**dict(form_overrides or {}))
    files: dict[str, tuple[str, bytes, str]] = {}
    if include_competitors:
        files["competitors"] = (
            competitor_filename,
            competitor_bytes if competitor_bytes is not None else _sample_competitors(),
            "text/csv",
        )
    if include_feedback:
        files["feedback"] = (
            feedback_filename,
            feedback_bytes if feedback_bytes is not None else _sample_feedback_txt(),
            "text/csv" if feedback_filename.endswith(".csv") else "text/plain",
        )
    return client.post(path, data=data, files=files)


def _assert_error_response(
    response: Any,
    *,
    status_code: int,
    category: str,
    field: str | None = None,
) -> Mapping[str, Any]:
    assert response.status_code == status_code
    payload = _envelope(response.json())
    assert payload["data"] is None
    assert payload["warnings"] == []
    assert len(payload["errors"]) == 1
    error = payload["errors"][0]
    assert error["category"] == category
    assert error["field"] == field
    _assert_safe_serialized_payload(payload)
    _assert_safe_error_payload(payload)
    return payload


def _assert_custom_run_contract(data: Mapping[str, Any]) -> None:
    assert set(data) == {
        "operation",
        "rendered_markdown",
        "json_export",
        "run_metadata",
        "analysis_trace",
        "executive_snapshot",
        "evidence_audit",
        "source_register",
    }
    assert data["operation"] == "custom_run"
    export = data["json_export"]
    assert isinstance(export, dict)
    assert set(export) == _EXPECTED_EXPORT_FIELDS
    assert export["schema_version"] == "3c.3"
    assert export["markdown"] == data["rendered_markdown"]
    assert export["analysis_trace"] == data["analysis_trace"]
    assert export["executive_snapshot"] == data["executive_snapshot"]
    assert export["evidence_audit"] == data["evidence_audit"]
    assert export["source_register"] == data["source_register"]
    assert data["run_metadata"] == {
        "schema_version": "3c.3",
        "generated_at": export["generated_at"],
        "provider": "mock",
        "model": "deterministic-mock-v1",
        "prompt_version": "mock-competitor-summary-v1",
        "provider_mode": "offline",
    }
    available_ids = {
        item["evidence_id"] for item in export["normalized_inputs"]["competitors"]
    } | {item["evidence_id"] for item in export["normalized_inputs"]["player_feedback"]}
    for row in data["evidence_audit"]:
        assert set(row["resolved_evidence_ids"]) <= available_ids
        assert all(
            re.fullmatch(r"(cmp|fb)-[0-9a-f]{12}", evidence_id)
            for evidence_id in row["resolved_evidence_ids"]
        )
    assert data["analysis_trace"]["provider"] == "mock"
    assert data["executive_snapshot"]["classification"] == "analysis/inference"
    assert data["source_register"]
    _assert_no_forbidden_backend_fields(data)
    _assert_safe_serialized_payload(data)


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
        "capabilities": [
            "examples_catalogue",
            "example_run",
            "custom_preview",
            "custom_run",
            "steam_news_candidate_fetch",
            "game_identity_resolve",
            "wikidata_identity_resolve",
            "game_identity_match_resolve",
            "project_create",
            "project_list",
            "project_show",
            "project_decision_context_read",
            "project_delete",
            "research_report_example_catalogue",
            "research_report_example_run",
            "research_report_igdb_game_profile_run",
            "research_report_wikidata_game_profile_run",
            "research_report_igdb_wikidata_game_profile_run",
            "research_report_igdb_steam_store_profile_run",
            "research_report_igdb_steam_store_browser_page_handoff",
            "research_report_igdb_steam_store_player_feedback_run",
            "research_report_igdb_steam_store_player_feedback_browser_page_handoff",
            "research_report_history_capture",
            "research_report_history_list",
            "research_report_history_read",
            "research_report_history_delete",
            "research_report_regeneration_intent_create",
            "research_report_regeneration_direct_run",
            "research_report_regeneration_steam_store_browser_rehandoff",
            "research_report_regeneration_player_feedback_browser_rehandoff",
        ],
    }


def test_backend_exposes_only_approved_local_mvp_paths(
    monkeypatch: MonkeyPatch,
) -> None:
    app = _client(monkeypatch).app
    assert isinstance(app, FastAPI)
    route_paths = {route.path for route in app.routes if hasattr(route, "path")}

    assert route_paths == {
        "/api/health",
        "/api/examples",
        "/api/examples/{example_id}/run",
        "/api/custom/preview",
        "/api/custom/run",
        "/api/source-candidates/steam-news/fetch",
        "/api/game-identities/resolve",
        "/api/game-identities/wikidata/resolve",
        "/api/game-identities/matches/resolve",
        "/api/projects",
        "/api/projects/{project_id}",
        "/api/projects/{project_id}/runs/{run_id}/decision-context",
        "/api/research-report-examples",
        "/api/research-report-examples/{example_id}/run",
        "/api/research-reports/igdb-game-profile",
        "/api/research-reports/wikidata-game-profile",
        "/api/research-reports/igdb-wikidata-game-profile",
        "/api/research-reports/igdb-steam-store-profile",
        "/api/research-reports/igdb-steam-store-profile/user-page",
        "/api/research-reports/igdb-steam-store-player-feedback",
        "/api/research-reports/igdb-steam-store-player-feedback/user-page",
        "/api/research-reports/history",
        "/api/research-reports/history/{report_id}",
        "/api/research-reports/history/{report_id}/regeneration-intents",
        "/api/research-reports/regeneration-intents/run",
        "/api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page",
        "/api/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page",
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
            surface="legacy_workbench",
            settings=AppSettings(
                provider="openai",
                openai_api_key=None,
                openai_model=None,
            ),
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
        api_app.create_app(
            surface="legacy_workbench", settings=load_settings(env_file=None)
        ),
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


def test_custom_preview_reuses_existing_helper_without_analysis(
    monkeypatch: MonkeyPatch,
) -> None:
    calls: list[tuple[str, str, str, str]] = []

    def fake_preview_custom_inputs(
        project_title: str,
        competitor_csv: bytes,
        feedback_txt: bytes,
        *,
        target_market: str | None = None,
        platforms: str | None = None,
        genre: str | None = None,
        audience: str | None = None,
        business_question: str | None = None,
        competitor_filename: str = "uploaded competitors.csv",
        feedback_filename: str = "uploaded player feedback.txt",
    ) -> CustomInputPreview:
        calls.append(
            (
                project_title,
                competitor_filename,
                feedback_filename,
                platforms or "",
            )
        )
        assert competitor_csv == _sample_competitors()
        assert feedback_txt == _sample_feedback_txt()
        assert target_market == "North America"
        assert genre == "Action roguelike"
        assert audience == "Players interested in replayable combat"
        assert business_question == "What positioning signals should be considered?"
        return CustomInputPreview(
            project_title=project_title.strip(),
            competitor_display_label=competitor_filename,
            feedback_display_label=feedback_filename,
            competitor_input_kind="CSV",
            feedback_input_kind="TXT",
            competitor_record_count=2,
            feedback_record_count=4,
            required_competitor_columns_recognized=(
                "name",
                "genre",
                "platforms",
                "positioning",
                "differentiators",
                "source_label",
                "source_url",
            ),
            required_competitor_columns_missing=(),
            competitor_source_type_column_present=False,
            competitor_source_type_values_present=False,
            competitor_source_label_count=2,
            feedback_source_metadata_columns_recognized=(),
            feedback_source_metadata_values_present=False,
            feedback_source_label_count=4,
            context_fields=(
                CustomContextPreviewField(
                    label="Target market",
                    value=target_market or "Not supplied by custom upload",
                    supplied=target_market is not None,
                ),
            ),
        )

    def fail_run_custom_analysis(**_kwargs: Any) -> Any:
        raise AssertionError("preview must not call run_custom_analysis")

    monkeypatch.setattr(api_app, "preview_custom_inputs", fake_preview_custom_inputs)
    monkeypatch.setattr(api_app, "run_custom_analysis", fail_run_custom_analysis)
    client = TestClient(
        api_app.create_app(
            surface="legacy_workbench",
            settings=AppSettings(
                provider="openai",
                openai_api_key=None,
                openai_model=None,
            ),
        )
    )

    response = _post_custom(
        client,
        "/api/custom/preview",
        form_overrides={"title": " Custom Hades "},
        competitor_filename=r"C:\private\competitors.csv",
        feedback_filename="/tmp/private/player_feedback.txt",
    )

    assert response.status_code == 200
    payload = _envelope(response.json())
    assert payload["errors"] == []
    data = payload["data"]
    assert isinstance(data, dict)
    assert data["operation"] == "custom_preview"
    assert data["metadata"] == {
        "upload_lifecycle": "request_scoped",
        "analysis_executed": False,
        "provider_called": False,
        "persistence": "none",
    }
    assert calls == [
        (
            " Custom Hades ",
            "competitors.csv",
            "player_feedback.txt",
            "PC; Nintendo Switch",
        )
    ]
    assert data["input_review"]["competitor"]["display_label"] == "competitors.csv"
    assert data["input_review"]["feedback"]["display_label"] == "player_feedback.txt"


def test_custom_preview_returns_feedback_txt_display_safe_facts(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _post_custom(_client(monkeypatch), "/api/custom/preview")

    assert response.status_code == 200
    payload = _envelope(response.json())
    assert payload["warnings"] == []
    assert payload["errors"] == []
    data = payload["data"]
    assert isinstance(data, dict)
    review = data["input_review"]

    assert review["project_title"] == "Custom Hades"
    assert review["competitor"]["input_kind"] == "CSV"
    assert review["competitor"]["record_count"] == 2
    assert review["competitor"]["required_columns"]["missing"] == []
    assert review["competitor"]["source_label_coverage"] == {
        "present_count": 2,
        "total_count": 2,
    }
    assert review["competitor"]["source_metadata"]["status"] == "Not supplied"
    assert review["feedback"]["input_kind"] == "TXT"
    assert review["feedback"]["record_count"] == 4
    assert review["feedback"]["source_metadata"]["status"] == (
        "Not applicable for TXT input"
    )
    assert review["context"]["supplied_fields"] == [
        "Target market",
        "Platforms",
        "Genre",
        "Audience",
        "Business question",
    ]
    serialized = json.dumps(data, ensure_ascii=False, sort_keys=True)
    for forbidden in (
        "https://dead-cells.com/",
        "Responsive combat",
        "Dead Cells",
        "evidence_id",
        "rendered_markdown",
        "json_export",
        "project_id",
        "run_history",
        "generated_snapshot",
    ):
        assert forbidden not in serialized


def test_custom_preview_returns_feedback_csv_metadata_without_source_urls(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _post_custom(
        _client(monkeypatch),
        "/api/custom/preview",
        feedback_bytes=_feedback_csv_with_source_metadata(),
        feedback_filename="player_feedback.csv",
    )

    assert response.status_code == 200
    payload = _envelope(response.json())
    data = payload["data"]
    assert isinstance(data, dict)
    feedback_review = data["input_review"]["feedback"]
    assert feedback_review["input_kind"] == "CSV"
    assert feedback_review["record_count"] == 4
    assert feedback_review["source_metadata"] == {
        "columns_recognized": ["source_url", "source_type"],
        "values_present": True,
        "status": "Present",
    }
    assert feedback_review["source_label_coverage"] == {
        "present_count": 4,
        "total_count": 4,
    }
    serialized = json.dumps(data, ensure_ascii=False, sort_keys=True)
    assert "https://example.com/reviews/1" not in serialized
    assert "Combat feels responsive" not in serialized


@pytest.mark.parametrize(
    ("kwargs", "status_code", "category", "field", "message_marker"),
    (
        (
            {"form_overrides": {"title": "   "}},
            400,
            "project_context",
            "title",
            "title is required",
        ),
        (
            {"include_feedback": False},
            400,
            "input_recognition",
            "feedback",
            "upload is required",
        ),
        (
            {"competitor_bytes": b"x" * (api_app.MAX_UPLOAD_BYTES + 1)},
            413,
            "upload_limit",
            "competitors",
            "1 MiB",
        ),
        (
            {"feedback_bytes": b"x" * (api_app.MAX_UPLOAD_BYTES + 1)},
            413,
            "upload_limit",
            "feedback",
            "1 MiB",
        ),
        (
            {"form_overrides": {"target_market": "A" * 501}},
            400,
            "project_context",
            "target_market",
            "character limit",
        ),
        (
            {"competitor_bytes": b"name,genre\n"},
            400,
            "input_validation",
            "competitors",
            "could not be validated",
        ),
        (
            {
                "feedback_bytes": b"No tab separator",
                "feedback_filename": "player_feedback.txt",
            },
            400,
            "input_validation",
            "feedback",
            "could not be validated",
        ),
        (
            {
                "feedback_bytes": b"source_label,source_url\nBad row,https://example.com\n",
                "feedback_filename": "player_feedback.csv",
            },
            400,
            "input_validation",
            "feedback",
            "could not be validated",
        ),
        (
            {"feedback_bytes": b"\xff", "feedback_filename": "player_feedback.txt"},
            400,
            "input_recognition",
            "feedback",
            "UTF-8",
        ),
    ),
)
def test_custom_preview_maps_input_errors_to_safe_envelope(
    monkeypatch: MonkeyPatch,
    kwargs: Mapping[str, Any],
    status_code: int,
    category: str,
    field: str | None,
    message_marker: str,
) -> None:
    response = _post_custom(_client(monkeypatch), "/api/custom/preview", **kwargs)

    payload = _assert_error_response(
        response,
        status_code=status_code,
        category=category,
        field=field,
    )
    assert message_marker in payload["errors"][0]["message"]


def test_custom_run_returns_contract_for_feedback_txt(monkeypatch: MonkeyPatch) -> None:
    response = _post_custom(_client(monkeypatch), "/api/custom/run")

    assert response.status_code == 200
    payload = _envelope(response.json())
    assert payload["warnings"] == []
    assert payload["errors"] == []
    data = payload["data"]
    assert isinstance(data, dict)
    _assert_custom_run_contract(data)
    assert "example" not in data
    assert data["json_export"]["normalized_inputs"]["game"]["name"] == "Custom Hades"


def test_custom_run_returns_contract_for_feedback_csv(monkeypatch: MonkeyPatch) -> None:
    response = _post_custom(
        _client(monkeypatch),
        "/api/custom/run",
        feedback_bytes=_feedback_csv_with_source_metadata(),
        feedback_filename="player_feedback.csv",
    )

    assert response.status_code == 200
    payload = _envelope(response.json())
    data = payload["data"]
    assert isinstance(data, dict)
    _assert_custom_run_contract(data)
    assert (
        data["json_export"]["normalized_inputs"]["player_feedback"][0]["source_type"]
        == "store review"
    )
    assert (
        data["json_export"]["normalized_inputs"]["player_feedback"][0]["source_url"]
        == "https://example.com/reviews/1"
    )


def test_custom_run_reuses_shared_custom_analysis_service(
    monkeypatch: MonkeyPatch,
) -> None:
    real_result = api_app.run_custom_analysis(
        project_title="Custom Hades",
        competitor_csv=_sample_competitors(),
        competitor_filename="competitors.csv",
        feedback_txt=_sample_feedback_txt(),
        feedback_filename="player_feedback.txt",
        settings=load_settings(env_file=None),
    )
    calls: list[dict[str, Any]] = []

    def fake_run_custom_analysis(**kwargs: Any) -> Any:
        calls.append(kwargs)
        assert kwargs["settings"].provider == "mock"
        return real_result

    monkeypatch.setattr(api_app, "run_custom_analysis", fake_run_custom_analysis)

    response = _post_custom(_client(monkeypatch), "/api/custom/run")

    assert response.status_code == 200
    payload = _envelope(response.json())
    data = payload["data"]
    assert isinstance(data, dict)
    _assert_custom_run_contract(data)
    assert len(calls) == 1
    assert calls[0]["project_title"] == "Custom Hades"
    assert calls[0]["competitor_filename"] == "competitors.csv"
    assert calls[0]["feedback_filename"] == "player_feedback.txt"
    assert calls[0]["competitor_csv"] == _sample_competitors()
    assert calls[0]["feedback_txt"] == _sample_feedback_txt()


def test_custom_run_provider_configuration_failure_is_safe(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    client = TestClient(
        api_app.create_app(
            surface="legacy_workbench",
            settings=AppSettings(
                provider="openai",
                openai_api_key=None,
                openai_model=None,
            ),
        )
    )

    response = _post_custom(client, "/api/custom/run")

    payload = _assert_error_response(
        response,
        status_code=500,
        category="provider_configuration",
    )
    assert "server-side provider settings" in payload["errors"][0]["message"]


def test_custom_run_provider_execution_failure_is_safe(
    monkeypatch: MonkeyPatch,
) -> None:
    unsafe_message = (
        r"The OpenAI request failed. Traceback C:\Users\private\.env "
        "OPENAI_API_KEY=sk-test raw provider payload token secret"
    )

    def fail_run_custom_analysis(**_kwargs: Any) -> Any:
        raise api_app.AnalysisPipelineError(
            unsafe_message,
            kind="provider_execution",
        )

    monkeypatch.setattr(api_app, "run_custom_analysis", fail_run_custom_analysis)

    response = _post_custom(_client(monkeypatch), "/api/custom/run")

    payload = _assert_error_response(
        response,
        status_code=502,
        category="provider_execution",
    )
    assert "competitor summary" in payload["errors"][0]["message"]


def test_custom_run_citation_validation_failure_stops_success_output(
    monkeypatch: MonkeyPatch,
) -> None:
    unsafe_message = (
        r"Executive snapshot returned unknown evidence IDs: "
        r"fb-000000000000 C:\private"
    )

    def fail_run_custom_analysis(**_kwargs: Any) -> Any:
        raise api_app.AnalysisPipelineError(
            unsafe_message,
            kind="citation_validation",
        )

    monkeypatch.setattr(api_app, "run_custom_analysis", fail_run_custom_analysis)

    response = _post_custom(_client(monkeypatch), "/api/custom/run")

    payload = _assert_error_response(
        response,
        status_code=500,
        category="citation_validation",
    )
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    assert "rendered_markdown" not in serialized
    assert "json_export" not in serialized
    assert "fb-000000000000" not in serialized


_FRAMEWORK_RAW_SENTINEL = (
    r"RAW_CSV_SENTINEL,RAW_FEEDBACK_SENTINEL C:\Users\private\secret.env "
    "/home/private/input.csv OPENAI_API_KEY=sk-framework-secret "
    "prompt raw provider payload token secret"
)


def _raw_multipart_body(
    parts: list[tuple[str, bytes, str | None]],
) -> tuple[bytes, str]:
    boundary = "gmi-c10a1-boundary"
    chunks: list[bytes] = []
    for name, contents, filename in parts:
        disposition = f'Content-Disposition: form-data; name="{name}"'
        if filename is not None:
            disposition += f'; filename="{filename}"'
        chunks.extend(
            (
                f"--{boundary}\r\n".encode(),
                f"{disposition}\r\n".encode(),
                b"Content-Type: application/octet-stream\r\n\r\n",
                contents,
                b"\r\n",
            )
        )
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), boundary


def _exact_competitor_csv() -> bytes:
    target = MAX_UPLOAD_BYTES
    header = (
        b"name,genre,platforms,positioning,differentiators,source_label,source_url\n"
    )
    repeated = b"N,G,PC,P,D," + (b"A" * 900) + b",https://example.com\n"
    parts = [header]
    while sum(map(len, parts)) + len(repeated) + 40 <= target:
        parts.append(repeated)
    remaining = target - sum(map(len, parts))
    prefix = b"N,G,PC,P,D,"
    suffix = b",https://example.com\n"
    parts.append(prefix + (b"B" * (remaining - len(prefix) - len(suffix))) + suffix)
    payload = b"".join(parts)
    assert len(payload) == target
    return payload


def _exact_feedback_txt() -> bytes:
    prefix = b"Audit row\tCombat feels responsive. "
    payload = prefix + (b"A" * (MAX_UPLOAD_BYTES - len(prefix)))
    assert len(payload) == MAX_UPLOAD_BYTES
    return payload


@pytest.fixture(scope="module")
def completed_custom_result() -> Any:
    return api_app.run_custom_analysis(
        project_title="Custom Hades",
        competitor_csv=_sample_competitors(),
        competitor_filename="competitors.csv",
        feedback_txt=_sample_feedback_txt(),
        feedback_filename="player_feedback.txt",
        target_market="North America",
        platforms="PC; Nintendo Switch",
        genre="Action roguelike",
        audience="Players interested in replayable combat",
        business_question="What positioning signals should be considered?",
        settings=load_settings(env_file=None),
    )


def _invalid_export_result(result: Any, case: str) -> Any:
    if case == "malformed_json":
        return result.model_copy(update={"json_export": "{"})
    if case == "non_object":
        return result.model_copy(update={"json_export": "[]"})

    payload = json.loads(result.json_export)
    if case == "missing_required":
        payload.pop("normalized_inputs")
    elif case == "extra_field":
        payload["unexpected"] = "not allowed"
    elif case == "wrong_nested_type":
        payload["normalized_inputs"]["competitors"][0]["source_url"] = 42
    elif case == "wrong_schema":
        payload["schema_version"] = "9.9"
    elif case == "null_provider_metadata":
        payload["provider_metadata"] = None
    elif case == "malformed_provider_metadata":
        payload["provider_metadata"]["provider"] = "unsupported"
    elif case == "missing_markdown":
        payload.pop("markdown")
    elif case == "markdown_mismatch":
        payload["markdown"] = "different markdown"
    elif case == "malformed_analysis_trace":
        payload["analysis_trace"] = None
    elif case == "malformed_executive_snapshot":
        payload["executive_snapshot"] = None
    elif case == "malformed_evidence_audit":
        payload["evidence_audit"] = None
    elif case == "malformed_source_register":
        payload["source_register"] = None
    else:
        raise AssertionError(f"Unknown export case: {case}")
    return result.model_copy(update={"json_export": json.dumps(payload)})


def _install_upload_close_spy(monkeypatch: MonkeyPatch) -> list[str]:
    closed: list[str] = []
    original_close = StarletteUploadFile.close

    async def tracked_close(upload: StarletteUploadFile) -> None:
        closed.append(upload.filename or "")
        await original_close(upload)

    monkeypatch.setattr(StarletteUploadFile, "close", tracked_close)
    return closed


@pytest.mark.parametrize("path", ("/api/custom/preview", "/api/custom/run"))
@pytest.mark.parametrize("field", ("competitors", "feedback"))
def test_custom_file_parts_submitted_as_text_use_safe_envelope(
    monkeypatch: MonkeyPatch,
    path: str,
    field: str,
) -> None:
    data = _custom_form_data()
    data[field] = _FRAMEWORK_RAW_SENTINEL
    files = {
        "feedback": ("feedback.txt", _sample_feedback_txt(), "text/plain")
        if field == "competitors"
        else None,
        "competitors": ("competitors.csv", _sample_competitors(), "text/csv")
        if field == "feedback"
        else None,
    }
    response = _client(monkeypatch).post(
        path,
        data=data,
        files={key: value for key, value in files.items() if value is not None},
    )

    payload = _assert_error_response(
        response,
        status_code=400,
        category="input_recognition",
        field=field,
    )
    serialized = json.dumps(payload, ensure_ascii=False)
    assert "detail" not in payload
    assert _FRAMEWORK_RAW_SENTINEL not in serialized
    _assert_safe_error_payload(payload)


@pytest.mark.parametrize("field", ("competitors", "feedback"))
def test_custom_file_part_without_filename_does_not_echo_contents(
    monkeypatch: MonkeyPatch,
    field: str,
) -> None:
    parts: list[tuple[str, bytes, str | None]] = [("title", b"Custom Hades", None)]
    if field == "competitors":
        parts.extend(
            (
                ("competitors", _FRAMEWORK_RAW_SENTINEL.encode(), None),
                ("feedback", _sample_feedback_txt(), "feedback.txt"),
            )
        )
    else:
        parts.extend(
            (
                ("competitors", _sample_competitors(), "competitors.csv"),
                ("feedback", _FRAMEWORK_RAW_SENTINEL.encode(), None),
            )
        )
    body, boundary = _raw_multipart_body(parts)

    response = _client(monkeypatch).post(
        "/api/custom/preview",
        content=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )

    payload = _assert_error_response(
        response,
        status_code=400,
        category="input_recognition",
        field=field,
    )
    serialized = json.dumps(payload, ensure_ascii=False)
    assert _FRAMEWORK_RAW_SENTINEL not in serialized
    assert "detail" not in payload


def test_multiple_malformed_file_fields_choose_allowlisted_safe_field(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _client(monkeypatch).post(
        "/api/custom/preview",
        data={
            "title": "Custom Hades",
            "competitors": _FRAMEWORK_RAW_SENTINEL,
            "feedback": _FRAMEWORK_RAW_SENTINEL,
        },
        files={"unknown": ("ignored.bin", b"ignored", "application/octet-stream")},
    )

    payload = _assert_error_response(
        response,
        status_code=400,
        category="input_recognition",
        field="competitors",
    )
    assert _FRAMEWORK_RAW_SENTINEL not in json.dumps(payload, ensure_ascii=False)


def test_other_custom_request_validation_uses_generic_safe_fallback(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _client(monkeypatch).post(
        "/api/custom/preview",
        files={
            "title": ("title.txt", _FRAMEWORK_RAW_SENTINEL.encode(), "text/plain"),
            "competitors": ("competitors.csv", _sample_competitors(), "text/csv"),
            "feedback": ("feedback.txt", _sample_feedback_txt(), "text/plain"),
        },
    )

    payload = _assert_error_response(
        response,
        status_code=400,
        category="input_validation",
    )
    assert _FRAMEWORK_RAW_SENTINEL not in json.dumps(payload, ensure_ascii=False)


def test_malformed_multipart_body_uses_safe_custom_envelope(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _client(monkeypatch).post(
        "/api/custom/preview",
        content=_FRAMEWORK_RAW_SENTINEL.encode(),
        headers={"Content-Type": "multipart/form-data; boundary=broken-boundary"},
    )

    payload = _assert_error_response(
        response,
        status_code=400,
        category="input_validation",
    )
    assert _FRAMEWORK_RAW_SENTINEL not in json.dumps(payload, ensure_ascii=False)


def test_custom_http_handler_does_not_convert_non_post_method(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _client(monkeypatch).put(
        "/api/custom/preview",
        content=_FRAMEWORK_RAW_SENTINEL.encode(),
        headers={"Content-Type": "multipart/form-data; boundary=broken-boundary"},
    )

    assert response.status_code == 405
    assert response.json() == {"detail": "Method Not Allowed"}


def test_custom_http_handler_does_not_convert_unrelated_route(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _client(monkeypatch).post(
        "/api/not-a-custom-operation",
        content=_FRAMEWORK_RAW_SENTINEL.encode(),
        headers={"Content-Type": "multipart/form-data; boundary=broken-boundary"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_custom_http_handler_does_not_hide_endpoint_http_400(
    monkeypatch: MonkeyPatch,
) -> None:
    async def fail(*_args: Any, **_kwargs: Any) -> Any:
        raise api_app.StarletteHTTPException(
            status_code=400,
            detail="Endpoint HTTP 400",
        )

    monkeypatch.setattr(api_app, "_read_custom_request", fail)
    response = _post_custom(_client(monkeypatch), "/api/custom/preview")

    assert response.status_code == 400
    assert response.json() == {"detail": "Endpoint HTTP 400"}


@pytest.mark.parametrize("title", (None, "", "   "))
def test_custom_preview_rejects_all_missing_title_forms(
    monkeypatch: MonkeyPatch,
    title: str | None,
) -> None:
    response = _post_custom(
        _client(monkeypatch),
        "/api/custom/preview",
        form_overrides={"title": title},
    )
    _assert_error_response(
        response,
        status_code=400,
        category="project_context",
        field="title",
    )


@pytest.mark.parametrize(
    "field",
    ("target_market", "platforms", "genre", "audience", "business_question"),
)
def test_each_optional_context_field_accepts_exactly_500_characters(
    monkeypatch: MonkeyPatch,
    field: str,
) -> None:
    response = _post_custom(
        _client(monkeypatch),
        "/api/custom/preview",
        form_overrides={field: "A" * 500},
    )
    assert response.status_code == 200
    assert _envelope(response.json())["errors"] == []


@pytest.mark.parametrize(
    "field",
    ("target_market", "platforms", "genre", "audience", "business_question"),
)
def test_each_optional_context_field_maps_501_characters_exactly(
    monkeypatch: MonkeyPatch,
    field: str,
) -> None:
    response = _post_custom(
        _client(monkeypatch),
        "/api/custom/preview",
        form_overrides={field: "A" * 501},
    )
    _assert_error_response(
        response,
        status_code=400,
        category="project_context",
        field=field,
    )


@pytest.mark.parametrize(
    ("include_competitors", "include_feedback", "field"),
    ((False, True, "competitors"), (True, False, "feedback")),
)
def test_custom_preview_maps_each_missing_required_upload(
    monkeypatch: MonkeyPatch,
    include_competitors: bool,
    include_feedback: bool,
    field: str,
) -> None:
    response = _post_custom(
        _client(monkeypatch),
        "/api/custom/preview",
        include_competitors=include_competitors,
        include_feedback=include_feedback,
    )
    _assert_error_response(
        response,
        status_code=400,
        category="input_recognition",
        field=field,
    )


@pytest.mark.parametrize(
    ("field", "filename", "payload"),
    (
        ("competitors", "competitors.csv", _exact_competitor_csv()),
        ("feedback", "feedback.txt", _exact_feedback_txt()),
    ),
    ids=("competitors", "feedback"),
)
def test_custom_preview_accepts_each_exact_1_mib_upload(
    monkeypatch: MonkeyPatch,
    field: str,
    filename: str,
    payload: bytes,
) -> None:
    kwargs: dict[str, Any] = {}
    if field == "competitors":
        kwargs.update(competitor_bytes=payload, competitor_filename=filename)
    else:
        kwargs.update(feedback_bytes=payload, feedback_filename=filename)
    response = _post_custom(_client(monkeypatch), "/api/custom/preview", **kwargs)
    assert response.status_code == 200
    assert _envelope(response.json())["errors"] == []


@pytest.mark.parametrize(
    ("field", "kwargs"),
    (
        ("competitors", {"competitor_bytes": b"\xff"}),
        (
            "feedback",
            {"feedback_bytes": b"\xff", "feedback_filename": "feedback.txt"},
        ),
    ),
)
def test_custom_preview_maps_utf8_failure_to_exact_upload_field(
    monkeypatch: MonkeyPatch,
    field: str,
    kwargs: Mapping[str, Any],
) -> None:
    response = _post_custom(_client(monkeypatch), "/api/custom/preview", **dict(kwargs))
    _assert_error_response(
        response,
        status_code=400,
        category="input_recognition",
        field=field,
    )


@pytest.mark.parametrize(
    ("field", "filename", "payload"),
    (
        (
            "competitors",
            "feedback character limit 1 MiB upload limit UTF-8.csv",
            b"name,genre\n",
        ),
        (
            "feedback",
            "competitor OpenAI unknown evidence.txt",
            b"No tab separator",
        ),
    ),
)
def test_adversarial_filename_words_cannot_spoof_error_mapping(
    monkeypatch: MonkeyPatch,
    field: str,
    filename: str,
    payload: bytes,
) -> None:
    kwargs: dict[str, Any] = {}
    if field == "competitors":
        kwargs.update(competitor_bytes=payload, competitor_filename=filename)
    else:
        kwargs.update(feedback_bytes=payload, feedback_filename=filename)
    response = _post_custom(_client(monkeypatch), "/api/custom/preview", **kwargs)

    result = _assert_error_response(
        response,
        status_code=400,
        category="input_validation",
        field=field,
    )
    assert filename not in json.dumps(result, ensure_ascii=False)


@pytest.mark.parametrize("filename", ("", "   "))
def test_empty_or_whitespace_filenames_use_safe_fallback(
    monkeypatch: MonkeyPatch,
    filename: str,
) -> None:
    parts = [
        ("title", b"Custom Hades", None),
        ("competitors", _sample_competitors(), filename),
        ("feedback", _sample_feedback_txt(), filename),
    ]
    body, boundary = _raw_multipart_body(parts)
    response = _client(monkeypatch).post(
        "/api/custom/preview",
        content=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )

    assert response.status_code == 200
    review = _envelope(response.json())["data"]["input_review"]
    assert review["competitor"]["display_label"] == "competitors.csv"
    assert review["feedback"]["display_label"] == "player_feedback.txt"


def test_preview_stays_isolated_from_analysis_export_provider_and_persistence(
    monkeypatch: MonkeyPatch,
) -> None:
    analysis_service = importlib.import_module("game_market_intel.services.analysis")
    project_service = importlib.import_module("game_market_intel.services.projects")

    def fail(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("preview crossed an out-of-scope runtime boundary")

    monkeypatch.setattr(analysis_service, "normalize_inputs", fail)
    monkeypatch.setattr(analysis_service, "create_competitor_summary_provider", fail)
    monkeypatch.setattr(analysis_service, "render_markdown_report", fail)
    monkeypatch.setattr(analysis_service, "render_json_export", fail)
    monkeypatch.setattr(project_service.ProjectPersistenceService, "__init__", fail)

    response = _post_custom(_client(monkeypatch), "/api/custom/preview")
    assert response.status_code == 200
    data = _envelope(response.json())["data"]
    assert data["metadata"] == {
        "upload_lifecycle": "request_scoped",
        "analysis_executed": False,
        "provider_called": False,
        "persistence": "none",
    }
    serialized = json.dumps(data, ensure_ascii=False)
    assert "evidence_id" not in serialized
    assert "rendered_markdown" not in serialized
    assert "json_export" not in serialized


@pytest.mark.parametrize(
    "case",
    (
        "malformed_json",
        "non_object",
        "missing_required",
        "extra_field",
        "wrong_nested_type",
        "wrong_schema",
        "null_provider_metadata",
        "malformed_provider_metadata",
        "missing_markdown",
        "markdown_mismatch",
        "malformed_analysis_trace",
        "malformed_executive_snapshot",
        "malformed_evidence_audit",
        "malformed_source_register",
    ),
)
def test_every_invalid_export_returns_no_partial_result(
    monkeypatch: MonkeyPatch,
    completed_custom_result: Any,
    case: str,
) -> None:
    invalid_result = _invalid_export_result(completed_custom_result, case)
    monkeypatch.setattr(
        api_app,
        "run_custom_analysis",
        lambda **_kwargs: invalid_result,
    )

    response = _post_custom(_client(monkeypatch), "/api/custom/run")
    payload = _assert_error_response(
        response,
        status_code=500,
        category="invalid_export",
    )
    serialized = json.dumps(payload, ensure_ascii=False)
    for forbidden in (
        "rendered_markdown",
        "json_export",
        "run_metadata",
        "analysis_trace",
        "executive_snapshot",
        "evidence_audit",
        "source_register",
        "different markdown",
    ):
        assert forbidden not in serialized


@pytest.mark.parametrize(
    ("exception", "status_code", "category"),
    (
        (ValueError(_FRAMEWORK_RAW_SENTINEL), 400, "input_validation"),
        (
            api_app.AnalysisPipelineError(_FRAMEWORK_RAW_SENTINEL),
            500,
            "unexpected_internal",
        ),
        (
            api_app.AnalysisPipelineError(
                _FRAMEWORK_RAW_SENTINEL,
                kind="provider_configuration",
            ),
            500,
            "provider_configuration",
        ),
        (
            api_app.AnalysisPipelineError(
                _FRAMEWORK_RAW_SENTINEL,
                kind="provider_execution",
            ),
            502,
            "provider_execution",
        ),
        (
            api_app.AnalysisPipelineError(
                _FRAMEWORK_RAW_SENTINEL,
                kind="citation_validation",
            ),
            500,
            "citation_validation",
        ),
        (
            api_app.AnalysisPipelineError(
                _FRAMEWORK_RAW_SENTINEL,
                kind="invalid_export",
            ),
            500,
            "invalid_export",
        ),
    ),
)
def test_custom_error_taxonomy_uses_structured_kind_and_fixed_safe_message(
    monkeypatch: MonkeyPatch,
    exception: Exception,
    status_code: int,
    category: str,
) -> None:
    def fail(**_kwargs: Any) -> Any:
        raise exception

    monkeypatch.setattr(api_app, "run_custom_analysis", fail)
    response = _post_custom(_client(monkeypatch), "/api/custom/run")
    payload = _assert_error_response(
        response,
        status_code=status_code,
        category=category,
    )
    assert _FRAMEWORK_RAW_SENTINEL not in json.dumps(payload, ensure_ascii=False)


def test_project_context_is_scope_not_evidence(
    monkeypatch: MonkeyPatch,
) -> None:
    response = _post_custom(_client(monkeypatch), "/api/custom/run")
    assert response.status_code == 200
    export = _envelope(response.json())["data"]["json_export"]
    assert export["normalized_inputs"]["game"]["target_market"] == "North America"
    evidence_ids = {
        item["evidence_id"]
        for collection in ("competitors", "player_feedback")
        for item in export["normalized_inputs"][collection]
    }
    assert evidence_ids
    assert all(value.startswith(("cmp-", "fb-")) for value in evidence_ids)
    assert "Custom Hades" not in evidence_ids
    assert "North America" not in evidence_ids


def test_uploads_are_closed_before_preview_helper_on_success(
    monkeypatch: MonkeyPatch,
) -> None:
    closed = _install_upload_close_spy(monkeypatch)
    real_preview = api_app.preview_custom_inputs

    def checked_preview(**kwargs: Any) -> Any:
        assert {"competitors.csv", "player_feedback.txt"} <= set(closed)
        return real_preview(**kwargs)

    monkeypatch.setattr(api_app, "preview_custom_inputs", checked_preview)
    response = _post_custom(_client(monkeypatch), "/api/custom/preview")
    assert response.status_code == 200


@pytest.mark.parametrize(
    ("kwargs", "status_code", "category", "field"),
    (
        ({"competitor_bytes": b""}, 400, "input_recognition", "competitors"),
        (
            {"competitor_bytes": b"name,genre\n"},
            400,
            "input_validation",
            "competitors",
        ),
        (
            {"competitor_bytes": b"x" * (api_app.MAX_UPLOAD_BYTES + 1)},
            413,
            "upload_limit",
            "competitors",
        ),
        (
            {"form_overrides": {"title": "   "}},
            400,
            "project_context",
            "title",
        ),
    ),
)
def test_uploads_are_closed_before_preview_input_failure(
    monkeypatch: MonkeyPatch,
    kwargs: Mapping[str, Any],
    status_code: int,
    category: str,
    field: str,
) -> None:
    closed = _install_upload_close_spy(monkeypatch)
    real_preview = api_app.preview_custom_inputs

    def checked_preview(**call_kwargs: Any) -> Any:
        assert {"competitors.csv", "player_feedback.txt"} <= set(closed)
        return real_preview(**call_kwargs)

    monkeypatch.setattr(api_app, "preview_custom_inputs", checked_preview)
    response = _post_custom(_client(monkeypatch), "/api/custom/preview", **dict(kwargs))
    _assert_error_response(
        response, status_code=status_code, category=category, field=field
    )
    assert {"competitors.csv", "player_feedback.txt"} <= set(closed)


@pytest.mark.parametrize(
    ("kind", "status_code", "category"),
    (
        ("input_validation", 400, "input_validation"),
        ("provider_configuration", 500, "provider_configuration"),
        ("provider_execution", 502, "provider_execution"),
        ("citation_validation", 500, "citation_validation"),
        ("unknown_internal", 500, "unexpected_internal"),
    ),
)
def test_uploads_are_closed_before_pipeline_error(
    monkeypatch: MonkeyPatch,
    kind: str,
    status_code: int,
    category: str,
) -> None:
    closed = _install_upload_close_spy(monkeypatch)

    def fail(**_kwargs: Any) -> Any:
        assert {"competitors.csv", "player_feedback.txt"} <= set(closed)
        raise api_app.AnalysisPipelineError("safe internal detail", kind=kind)

    monkeypatch.setattr(api_app, "run_custom_analysis", fail)
    response = _post_custom(_client(monkeypatch), "/api/custom/run")
    _assert_error_response(response, status_code=status_code, category=category)


def test_uploads_are_closed_before_export_validation(
    monkeypatch: MonkeyPatch,
    completed_custom_result: Any,
) -> None:
    closed = _install_upload_close_spy(monkeypatch)
    invalid_result = completed_custom_result.model_copy(update={"json_export": "{"})

    def return_invalid(**_kwargs: Any) -> Any:
        assert {"competitors.csv", "player_feedback.txt"} <= set(closed)
        return invalid_result

    monkeypatch.setattr(api_app, "run_custom_analysis", return_invalid)
    response = _post_custom(_client(monkeypatch), "/api/custom/run")
    _assert_error_response(response, status_code=500, category="invalid_export")


def test_existing_upload_is_closed_when_other_required_file_is_missing(
    monkeypatch: MonkeyPatch,
) -> None:
    closed = _install_upload_close_spy(monkeypatch)
    response = _post_custom(
        _client(monkeypatch),
        "/api/custom/preview",
        include_feedback=False,
    )
    _assert_error_response(
        response,
        status_code=400,
        category="input_recognition",
        field="feedback",
    )
    assert "competitors.csv" in closed


def test_undeclared_multipart_fields_are_ignored_and_never_reach_service(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
    completed_custom_result: Any,
) -> None:
    storage_root = tmp_path / "must-not-exist"
    sentinel = "UNDECLARED_FIELD_SENTINEL"
    calls: list[dict[str, Any]] = []

    def checked_run(**kwargs: Any) -> Any:
        calls.append(kwargs)
        assert kwargs["settings"].provider == "mock"
        return completed_custom_result

    monkeypatch.setattr(api_app, "run_custom_analysis", checked_run)
    data = _custom_form_data()
    data.update(
        {
            "storage_root": str(storage_root),
            "project_id": sentinel,
            "saved_run_id": sentinel,
            "provider": "openai",
            "model": sentinel,
            "provider_key": "sk-undeclared-secret",
            "arbitrary_unknown": sentinel,
        }
    )
    files = {
        "competitors": ("competitors.csv", _sample_competitors(), "text/csv"),
        "feedback": ("feedback.txt", _sample_feedback_txt(), "text/plain"),
        "unknown_file": ("unknown.bin", sentinel.encode(), "application/octet-stream"),
    }

    response = _client(monkeypatch).post(
        "/api/custom/run",
        data=data,
        files=files,
    )

    assert response.status_code == 200
    assert len(calls) == 1
    assert set(calls[0]) == {
        "project_title",
        "competitor_csv",
        "competitor_filename",
        "feedback_txt",
        "feedback_filename",
        "target_market",
        "platforms",
        "genre",
        "audience",
        "business_question",
        "settings",
    }
    serialized = json.dumps(response.json(), ensure_ascii=False)
    assert sentinel not in serialized
    assert "sk-undeclared-secret" not in serialized
    assert not storage_root.exists()


def test_example_and_custom_runs_share_full_export_validation(
    monkeypatch: MonkeyPatch,
    completed_custom_result: Any,
) -> None:
    invalid_result = completed_custom_result.model_copy(update={"json_export": "[]"})
    monkeypatch.setattr(
        api_app,
        "run_example_pack_analysis",
        lambda _pack, *, settings: invalid_result,
    )

    response = _client(monkeypatch).post("/api/examples/hades/run")
    _assert_error_response(
        response,
        status_code=500,
        category="invalid_export",
    )
