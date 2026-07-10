import importlib
import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from game_market_intel.config import AppSettings, load_settings
from game_market_intel.examples import (
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)
from game_market_intel.ingestion import CustomContextPreviewField, CustomInputPreview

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
        ],
    }


def test_backend_exposes_only_approved_local_mvp_paths(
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
        "/api/custom/preview",
        "/api/custom/run",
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
            settings=AppSettings(
                provider="openai",
                openai_api_key=None,
                openai_model=None,
            )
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
            "missing columns",
        ),
        (
            {
                "feedback_bytes": b"No tab separator",
                "feedback_filename": "player_feedback.txt",
            },
            400,
            "input_validation",
            "feedback",
            "must use",
        ),
        (
            {
                "feedback_bytes": b"source_label,source_url\nBad row,https://example.com\n",
                "feedback_filename": "player_feedback.csv",
            },
            400,
            "input_validation",
            "feedback",
            "missing columns",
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
            settings=AppSettings(
                provider="openai",
                openai_api_key=None,
                openai_model=None,
            )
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
        raise api_app.AnalysisPipelineError(unsafe_message)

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
        raise api_app.AnalysisPipelineError(unsafe_message)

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
