import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pytest import MonkeyPatch

from game_market_intel.services.analysis import run_sample_analysis
from game_market_intel.services.projects import (
    NOT_SUPPLIED_PROJECT_CONTEXT,
    ProjectContextRequest,
    ProjectInputReferenceRequest,
    ProjectPersistenceService,
    ProjectRunRequest,
)
from game_market_intel.storage import (
    CustomInputReviewMetadata,
    SafeAnalysisTrace,
    SourceLabelCoverage,
    StorageNotFoundError,
    StorageValidationError,
    StorageVersionError,
)


def _timestamp(hour: int = 8) -> datetime:
    return datetime(2026, 7, 5, hour, 0, tzinfo=UTC)


def _context_request() -> ProjectContextRequest:
    return ProjectContextRequest(
        target_market=" North   America ",
        platforms=("PC", "Nintendo Switch"),
        genre="Action roguelike",
        audience="Players who value replayable combat",
        business_question="Which positioning signals should be reviewed?",
    )


def _input_references() -> tuple[ProjectInputReferenceRequest, ...]:
    return (
        ProjectInputReferenceRequest(
            reference_id="competitors",
            kind="competitor_csv",
            display_label="Competitor CSV upload",
            storage_internal_reference="inputs/competitors.csv",
            last_known_safe_metadata={"extension": ".csv"},
        ),
        ProjectInputReferenceRequest(
            reference_id="feedback",
            kind="feedback_txt",
            display_label="Player feedback TXT upload",
            storage_internal_reference="inputs/player_feedback.txt",
            last_known_safe_metadata={"extension": ".txt"},
        ),
    )


def _safe_trace() -> SafeAnalysisTrace:
    return SafeAnalysisTrace(
        generated_at=_timestamp(9),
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


def _input_review_metadata() -> CustomInputReviewMetadata:
    return CustomInputReviewMetadata(
        competitor_input_kind="CSV",
        feedback_input_kind="TXT",
        competitor_record_count=2,
        feedback_record_count=4,
        required_competitor_columns_present=(
            "name",
            "genre",
            "platforms",
            "positioning",
            "differentiators",
            "source_label",
            "source_url",
        ),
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
        missing_project_context_fields=(
            "Genre",
            "Audience",
            "Business question",
        ),
    )


def _run_request(
    run_id: str = "run-001",
    input_review_metadata: CustomInputReviewMetadata | None = None,
) -> ProjectRunRequest:
    return ProjectRunRequest(
        run_id=run_id,
        created_at=_timestamp(9),
        input_reference_ids=("competitors", "feedback"),
        provider_mode="offline",
        public_json_schema_version="3c.3",
        safe_analysis_trace=_safe_trace(),
        input_review_metadata=input_review_metadata,
    )


def _create_project(service: ProjectPersistenceService) -> None:
    service.create_project(
        project_id="project-alpha",
        title="Project Alpha",
        context=_context_request(),
        input_references=_input_references(),
        created_at=_timestamp(),
    )


def _assert_error_omits_private_path(exc: BaseException, private_path: Path) -> None:
    message = str(exc).lower()
    private_markers = {
        str(private_path).lower(),
        str(private_path).replace("\\", "\\\\").lower(),
        ".codex",
        "users",
    }
    assert all(marker not in message for marker in private_markers)


def test_service_creates_reads_lists_and_deletes_project_manifest(
    tmp_path: Path,
) -> None:
    service = ProjectPersistenceService(tmp_path / "storage root")

    created = service.create_project(
        project_id="project-alpha",
        title="Project Alpha",
        context=_context_request(),
        input_references=_input_references(),
        created_at=_timestamp(),
    )

    assert created.project_id == "project-alpha"
    assert created.title == "Project Alpha"
    assert created.context.target_market == "North America"
    assert created.context.platforms == ("PC", "Nintendo Switch")
    assert [reference.reference_id for reference in created.input_references] == [
        "competitors",
        "feedback",
    ]
    assert service.read_project("project-alpha") == created
    assert service.list_projects() == (created,)

    service.delete_project("project-alpha")

    assert service.list_projects() == ()
    with pytest.raises(StorageNotFoundError):
        service.read_project("project-alpha")


def test_service_defaults_optional_project_context(tmp_path: Path) -> None:
    service = ProjectPersistenceService(tmp_path / "storage")

    created = service.create_project(
        project_id="project-no-context",
        title="Project Without Context",
        input_references=_input_references(),
        created_at=_timestamp(),
    )

    assert created.context.target_market == NOT_SUPPLIED_PROJECT_CONTEXT
    assert created.context.platforms == (NOT_SUPPLIED_PROJECT_CONTEXT,)
    assert created.context.genre == NOT_SUPPLIED_PROJECT_CONTEXT
    assert created.context.audience == NOT_SUPPLIED_PROJECT_CONTEXT
    assert created.context.business_question == NOT_SUPPLIED_PROJECT_CONTEXT


def test_service_adds_reads_lists_and_deletes_run_record(tmp_path: Path) -> None:
    service = ProjectPersistenceService(tmp_path / "storage")
    _create_project(service)

    added = service.add_run("project-alpha", _run_request())
    read_back = service.read_run("project-alpha", "run-001")

    assert added == read_back
    assert added.safe_analysis_trace.provider == "mock"
    assert added.public_json_schema_version == "3c.3"
    assert added.input_review_metadata is None
    assert service.list_runs("project-alpha") == (added,)
    assert service.read_project("project-alpha").runs == ("run-001",)

    updated_manifest = service.delete_run("project-alpha", "run-001")

    assert updated_manifest.runs == ()
    assert service.list_runs("project-alpha") == ()
    with pytest.raises(StorageNotFoundError):
        service.read_run("project-alpha", "run-001")


def test_service_adds_run_with_input_review_metadata(tmp_path: Path) -> None:
    service = ProjectPersistenceService(tmp_path / "storage")
    _create_project(service)

    added = service.add_run(
        "project-alpha",
        _run_request(
            run_id="run-with-review",
            input_review_metadata=_input_review_metadata(),
        ),
    )
    read_back = service.read_run("project-alpha", "run-with-review")

    assert added.input_review_metadata == _input_review_metadata()
    assert read_back.input_review_metadata is not None
    assert read_back.input_review_metadata.competitor_input_kind == "CSV"
    assert read_back.input_review_metadata.feedback_input_kind == "TXT"
    assert read_back.input_review_metadata.feedback_record_count == 4


def test_service_retains_input_references_without_raw_input_contents(
    tmp_path: Path,
) -> None:
    raw_input = b"PRIVATE RAW FEEDBACK THAT MUST NOT BE STORED"
    original_input_path = tmp_path / "private inputs" / "player_feedback.txt"
    original_input_path.parent.mkdir()
    original_input_path.write_bytes(raw_input)
    service = ProjectPersistenceService(tmp_path / "storage")

    created = service.create_project(
        project_id="project-alpha",
        title="Project Alpha",
        context=_context_request(),
        input_references=_input_references(),
        created_at=_timestamp(),
    )
    manifest_json = (
        tmp_path / "storage" / "projects" / "project-alpha" / "manifest.json"
    ).read_text(encoding="utf-8")

    assert created.input_references[1].display_label == "Player feedback TXT upload"
    assert created.input_references[1].storage_internal_reference == (
        "inputs/player_feedback.txt"
    )
    assert raw_input.decode("utf-8") not in manifest_json
    assert str(original_input_path) not in manifest_json


def test_service_rejects_raw_input_bytes_in_metadata_without_storing_them(
    tmp_path: Path,
) -> None:
    raw_input = b"PRIVATE RAW INPUT BYTES"
    service = ProjectPersistenceService(tmp_path / "storage")
    unsafe_reference = ProjectInputReferenceRequest(
        reference_id="feedback",
        kind="feedback_txt",
        display_label=raw_input,  # type: ignore[arg-type]
        storage_internal_reference="inputs/player_feedback.txt",
    )

    with pytest.raises(StorageValidationError) as exc_info:
        service.create_project(
            project_id="project-alpha",
            title="Project Alpha",
            input_references=(unsafe_reference,),
            created_at=_timestamp(),
        )

    message = str(exc_info.value)
    assert "raw input bytes" in message
    assert raw_input.decode("utf-8") not in message
    assert not (tmp_path / "storage" / "projects" / "project-alpha").exists()


def test_service_invalid_storage_reference_error_is_path_safe(tmp_path: Path) -> None:
    private_path = tmp_path / "private inputs" / "competitors.csv"
    service = ProjectPersistenceService(tmp_path / "storage")
    unsafe_reference = ProjectInputReferenceRequest(
        reference_id="competitors",
        kind="competitor_csv",
        display_label="Competitors",
        storage_internal_reference=str(private_path),
    )

    with pytest.raises(StorageValidationError) as exc_info:
        service.create_project(
            project_id="project-alpha",
            title="Project Alpha",
            input_references=(unsafe_reference,),
            created_at=_timestamp(),
        )

    assert "Project request is invalid" in str(exc_info.value)
    _assert_error_omits_private_path(exc_info.value, tmp_path)


def test_service_keeps_storage_records_out_of_public_exports_and_reports(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.delenv("GMI_PROVIDER", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    service = ProjectPersistenceService(tmp_path / "storage")
    _create_project(service)
    service.add_run(
        "project-alpha",
        _run_request(input_review_metadata=_input_review_metadata()),
    )

    result = run_sample_analysis()
    payload = json.loads(result.json_export)
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)

    assert payload["schema_version"] == "3c.3"
    assert "manifest_version" not in serialized
    assert "run_version" not in serialized
    assert "project_storage" not in serialized
    assert "storage_internal_reference" not in serialized
    assert "input_review_metadata" not in serialized
    assert "manifest_version" not in result.markdown
    assert "storage_internal_reference" not in result.markdown


def test_service_preserves_typed_future_version_errors_without_private_path(
    tmp_path: Path,
) -> None:
    service = ProjectPersistenceService(tmp_path / "storage")
    _create_project(service)
    manifest_path = (
        tmp_path / "storage" / "projects" / "project-alpha" / "manifest.json"
    )
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload["manifest_version"] = 999
    manifest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    with pytest.raises(StorageVersionError) as exc_info:
        service.read_project("project-alpha")

    assert "unsupported future storage version" in str(exc_info.value)
    _assert_error_omits_private_path(exc_info.value, tmp_path)


def test_service_preserves_typed_malformed_run_errors_without_private_path(
    tmp_path: Path,
) -> None:
    service = ProjectPersistenceService(tmp_path / "storage")
    _create_project(service)
    service.add_run("project-alpha", _run_request())
    run_path = (
        tmp_path / "storage" / "projects" / "project-alpha" / "runs" / "run-001.json"
    )
    run_path.write_text("{not valid json", encoding="utf-8")

    with pytest.raises(StorageValidationError) as exc_info:
        service.read_run("project-alpha", "run-001")

    assert "malformed" in str(exc_info.value)
    _assert_error_omits_private_path(exc_info.value, tmp_path)


def test_service_module_remains_independent_of_streamlit_and_cli() -> None:
    source = Path("src/game_market_intel/services/projects.py").read_text(
        encoding="utf-8"
    )

    assert "streamlit" not in source
    assert "game_market_intel.cli" not in source
    assert "game_market_intel.ui" not in source
