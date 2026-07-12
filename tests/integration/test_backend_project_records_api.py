"""Offline contract tests for backend Project Records list/show/delete."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings, load_settings
from game_market_intel.services.projects import (
    ProjectContextRequest,
    ProjectInputReferenceRequest,
    ProjectPersistenceService,
    ProjectRunRequest,
)
from game_market_intel.storage import (
    CustomInputReviewMetadata,
    SafeAnalysisTrace,
    SourceLabelCoverage,
    StorageWriteError,
)


def _timestamp(hour: int) -> datetime:
    return datetime(2026, 7, 12, hour, 0, tzinfo=UTC)


def _client(storage_root: Path | None = None) -> TestClient:
    return TestClient(
        create_app(
            settings=AppSettings(
                provider="mock",
                project_storage_root=storage_root,
            )
        )
    )


def _trace() -> SafeAnalysisTrace:
    return SafeAnalysisTrace(
        generated_at=_timestamp(10),
        provider="mock",
        model="deterministic-mock-v1",
        prompt_version="mock-competitor-summary-v1",
        feedback_analyzer_version="deterministic-keyword-rules-v1",
        opportunity_risk_analyzer_version="deterministic-opportunity-risk-rules-v1",
        recommendation_candidate_analyzer_version=(
            "deterministic-recommendation-candidate-rules-v1"
        ),
        executive_snapshot_analyzer_version="deterministic-executive-snapshot-v1",
    )


def _review_metadata() -> CustomInputReviewMetadata:
    return CustomInputReviewMetadata(
        competitor_input_kind="CSV",
        feedback_input_kind="TXT",
        competitor_record_count=2,
        feedback_record_count=4,
        required_competitor_columns_present=("name", "genre", "platforms"),
        required_competitor_columns_missing=(),
        competitor_source_type_status="not_supplied",
        competitor_source_label_coverage=SourceLabelCoverage(
            present_count=2,
            total_count=2,
        ),
        feedback_source_metadata_columns_present=(),
        feedback_source_metadata_status="not_applicable_for_txt",
        feedback_source_label_coverage=SourceLabelCoverage(
            present_count=4,
            total_count=4,
        ),
        supplied_project_context_fields=("Target market", "Platforms"),
        missing_project_context_fields=("Genre",),
    )


def _seed_project(
    storage_root: Path,
    *,
    project_id: str = "project-alpha",
    include_review: bool = True,
) -> ProjectPersistenceService:
    service = ProjectPersistenceService(storage_root)
    service.create_project(
        project_id=project_id,
        title="Project Alpha",
        created_at=_timestamp(9),
        context=ProjectContextRequest(
            target_market="North America",
            platforms=("PC", "Nintendo Switch"),
            genre="Action roguelike",
            audience="Players who value replayable combat",
            business_question="Which positioning signals should be reviewed?",
        ),
        input_references=(
            ProjectInputReferenceRequest(
                reference_id="competitors",
                kind="competitor_csv",
                display_label="Competitor CSV upload",
                storage_internal_reference="private/competitors.csv",
                last_known_safe_metadata={"extension": ".csv"},
            ),
            ProjectInputReferenceRequest(
                reference_id="feedback",
                kind="feedback_txt",
                display_label="Player feedback TXT upload",
                storage_internal_reference="private/player_feedback.txt",
                last_known_safe_metadata={"extension": ".txt"},
            ),
        ),
    )
    service.add_run(
        project_id,
        ProjectRunRequest(
            run_id="run-001",
            created_at=_timestamp(10),
            input_reference_ids=("competitors", "feedback"),
            provider_mode="offline",
            public_json_schema_version="3c.3",
            safe_analysis_trace=_trace(),
            input_review_metadata=_review_metadata() if include_review else None,
        ),
    )
    return service


def _payload(response: Any) -> dict[str, Any]:
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    return payload


def test_app_creation_and_blank_setting_leave_project_root_unconfigured(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setenv("GMI_PROJECT_STORAGE_ROOT", "   ")
    settings = load_settings(env_file=None)
    assert settings.project_storage_root is None

    response = TestClient(create_app(settings=settings)).get("/api/projects")
    assert response.status_code == 503
    payload = _payload(response)
    assert payload["data"] is None
    assert payload["errors"] == [
        {
            "category": "persistence_root",
            "message": (
                "Project Records requires restarting the local backend with an "
                "explicit project storage root."
            ),
            "field": None,
        }
    ]
    assert "C:\\" not in response.text
    assert "/Users/" not in response.text


def test_configured_empty_root_returns_empty_project_list(tmp_path: Path) -> None:
    response = _client(tmp_path / "records").get("/api/projects")
    assert response.status_code == 200
    assert _payload(response)["data"] == {
        "operation": "project_list",
        "projects": [],
    }


def test_list_and_show_return_only_explicit_display_safe_views(
    tmp_path: Path,
) -> None:
    root = tmp_path / "private-storage-root"
    _seed_project(root)

    list_response = _client(root).get("/api/projects")
    assert list_response.status_code == 200
    list_data = _payload(list_response)["data"]
    assert list_data["operation"] == "project_list"
    assert list_data["projects"] == [
        {
            "project_id": "project-alpha",
            "title": "Project Alpha",
            "created_at": "2026-07-12T09:00:00Z",
            "updated_at": "2026-07-12T10:00:00Z",
            "run_count": 1,
        }
    ]

    show_response = _client(root).get("/api/projects/project-alpha")
    assert show_response.status_code == 200
    data = _payload(show_response)["data"]
    assert data["operation"] == "project_show"
    project = data["project"]
    assert project["context"] == {
        "target_market": "North America",
        "platforms": ["PC", "Nintendo Switch"],
        "genre": "Action roguelike",
        "audience": "Players who value replayable combat",
        "business_question": "Which positioning signals should be reviewed?",
    }
    assert project["inputs"] == [
        {
            "reference_id": "competitors",
            "kind": "competitor_csv",
            "display_label": "Competitor CSV upload",
            "last_known_safe_metadata": {"extension": ".csv"},
        },
        {
            "reference_id": "feedback",
            "kind": "feedback_txt",
            "display_label": "Player feedback TXT upload",
            "last_known_safe_metadata": {"extension": ".txt"},
        },
    ]
    assert project["runs"][0] == {
        "run_id": "run-001",
        "created_at": "2026-07-12T10:00:00Z",
        "provider_mode": "offline",
        "public_json_schema_version": "3c.3",
        "provider": "mock",
        "model": "deterministic-mock-v1",
        "prompt_version": "mock-competitor-summary-v1",
        "input_review_metadata": {
            "competitor_input_kind": "CSV",
            "feedback_input_kind": "TXT",
            "competitor_record_count": 2,
            "feedback_record_count": 4,
            "required_competitor_columns_present": ["name", "genre", "platforms"],
            "required_competitor_columns_missing": [],
            "competitor_source_type_status": "not_supplied",
            "competitor_source_label_coverage": {"present_count": 2, "total_count": 2},
            "feedback_source_metadata_columns_present": [],
            "feedback_source_metadata_status": "not_applicable_for_txt",
            "feedback_source_label_coverage": {"present_count": 4, "total_count": 4},
            "supplied_project_context_fields": ["Target market", "Platforms"],
            "missing_project_context_fields": ["Genre"],
        },
    }
    serialized = json.dumps(data, sort_keys=True)
    for forbidden in (
        str(root),
        "storage_internal_reference",
        "private/competitors.csv",
        "raw_input",
        "rendered_markdown",
        "json_export",
        "generated_snapshot",
        "connector",
        "run_history",
        "OPENAI_API_KEY",
    ):
        assert forbidden not in serialized


def test_older_run_without_input_review_metadata_returns_null(tmp_path: Path) -> None:
    root = tmp_path / "records"
    _seed_project(root, include_review=False)
    data = _payload(_client(root).get("/api/projects/project-alpha"))["data"]
    assert data["project"]["runs"][0]["input_review_metadata"] is None


def test_invalid_missing_malformed_and_future_records_are_controlled(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    _seed_project(root)
    client = _client(root)

    invalid = client.get("/api/projects/not!valid")
    assert invalid.status_code == 422
    assert _payload(invalid)["errors"][0] == {
        "category": "project_record",
        "message": "The requested project record is invalid or unsupported.",
        "field": "project_id",
    }

    missing = client.get("/api/projects/project-missing")
    assert missing.status_code == 404
    assert _payload(missing)["errors"][0]["category"] == "project_record"

    manifest_path = root / "projects" / "project-alpha" / "manifest.json"
    manifest_path.write_text("not json", encoding="utf-8")
    malformed = client.get("/api/projects/project-alpha")
    assert malformed.status_code == 422
    assert str(root) not in malformed.text

    _seed_project(root, project_id="project-future")
    future_path = root / "projects" / "project-future" / "manifest.json"
    payload = json.loads(future_path.read_text(encoding="utf-8"))
    payload["manifest_version"] = 999
    future_path.write_text(json.dumps(payload), encoding="utf-8")
    future = client.get("/api/projects/project-future")
    assert future.status_code == 422
    assert _payload(future)["errors"][0]["category"] == "project_record"


def test_unsafe_saved_display_metadata_is_rejected_without_leakage(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    service = ProjectPersistenceService(root)
    service.create_project(
        project_id="project-unsafe",
        title="Unsafe metadata fixture",
        input_references=(
            ProjectInputReferenceRequest(
                reference_id="competitors",
                kind="competitor_csv",
                display_label="Competitor input",
                storage_internal_reference="inputs/competitors.csv",
                last_known_safe_metadata={"filename": "C:\\private\\competitors.csv"},
            ),
        ),
    )

    response = _client(root).get("/api/projects/project-unsafe")
    assert response.status_code == 422
    assert "C:\\private" not in response.text
    assert _payload(response)["errors"][0]["category"] == "project_record"


def test_delete_removes_only_storage_owned_records_and_not_original_inputs(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    competitor = tmp_path / "original-competitors.csv"
    feedback = tmp_path / "original-feedback.txt"
    competitor.write_text("name,genre\nA,Action\n", encoding="utf-8")
    feedback.write_text("keep me", encoding="utf-8")
    _seed_project(root)

    response = _client(root).delete("/api/projects/project-alpha")
    assert response.status_code == 200
    assert _payload(response)["data"] == {
        "operation": "project_delete",
        "project_id": "project-alpha",
        "deleted": True,
        "deleted_scope": "storage_owned_project_metadata_and_run_records_only",
    }
    assert competitor.read_text(encoding="utf-8").startswith("name,genre")
    assert feedback.read_text(encoding="utf-8") == "keep me"
    assert ProjectPersistenceService(root).list_projects() == ()


def test_delete_not_found_and_write_failure_are_safe(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    root = tmp_path / "records"
    missing = _client(root).delete("/api/projects/project-missing")
    assert missing.status_code == 404
    assert _payload(missing)["errors"][0]["field"] == "project_id"

    def fail_delete(_service: ProjectPersistenceService, _project_id: str) -> None:
        raise StorageWriteError(f"private root: {root}")

    monkeypatch.setattr(ProjectPersistenceService, "delete_project", fail_delete)
    failed = _client(root).delete("/api/projects/project-alpha")
    assert failed.status_code == 500
    assert str(root) not in failed.text
    assert _payload(failed)["errors"][0] == {
        "category": "project_record",
        "message": "The project record could not be deleted safely.",
        "field": "project_id",
    }


def test_route_set_is_exactly_existing_five_plus_three_projects(
    tmp_path: Path,
) -> None:
    route_paths = {
        route.path
        for route in _client(tmp_path / "records").app.routes
        if hasattr(route, "path")
    }
    assert route_paths == {
        "/api/health",
        "/api/examples",
        "/api/examples/{example_id}/run",
        "/api/custom/preview",
        "/api/custom/run",
        "/api/projects",
        "/api/projects/{project_id}",
    }
    project_route_methods = {
        (route.path, tuple(sorted(route.methods or ())))
        for route in _client(tmp_path / "records").app.routes
        if route.path.startswith("/api/projects")
    }
    assert project_route_methods == {
        ("/api/projects", ("GET",)),
        ("/api/projects/{project_id}", ("GET",)),
        ("/api/projects/{project_id}", ("DELETE",)),
    }
