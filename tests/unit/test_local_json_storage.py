import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pytest import MonkeyPatch

from game_market_intel.services.analysis import run_sample_analysis
from game_market_intel.storage import (
    InputReference,
    LocalJsonStorage,
    ProjectContext,
    ProjectManifest,
    RunRecord,
    SafeAnalysisTrace,
    StorageNotFoundError,
    StorageValidationError,
    StorageVersionError,
    StorageWriteError,
)


def _timestamp(hour: int = 8) -> datetime:
    return datetime(2026, 7, 5, hour, 0, tzinfo=UTC)


def _context() -> ProjectContext:
    return ProjectContext(
        target_market="North America",
        platforms=("PC", "Nintendo Switch"),
        genre="Action roguelike",
        audience="Players who value replayable combat",
        business_question="Which positioning signals should be reviewed?",
    )


def _input_references() -> tuple[InputReference, ...]:
    return (
        InputReference(
            reference_id="competitors",
            kind="competitor_csv",
            display_label="Competitor CSV upload",
            storage_internal_reference="inputs/competitors.csv",
            last_known_safe_metadata={"extension": ".csv"},
        ),
        InputReference(
            reference_id="feedback",
            kind="feedback_txt",
            display_label="Player feedback TXT upload",
            storage_internal_reference="inputs/player_feedback.txt",
            last_known_safe_metadata={"extension": ".txt"},
        ),
    )


def _manifest(project_id: str = "project-alpha") -> ProjectManifest:
    return ProjectManifest(
        project_id=project_id,
        title="Project Alpha",
        created_at=_timestamp(),
        updated_at=_timestamp(),
        context=_context(),
        input_references=_input_references(),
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


def _run_record(
    *,
    project_id: str = "project-alpha",
    run_id: str = "run-001",
) -> RunRecord:
    return RunRecord(
        run_id=run_id,
        project_id=project_id,
        created_at=_timestamp(9),
        input_reference_ids=("competitors", "feedback"),
        provider_mode="offline",
        public_json_schema_version="3c.3",
        safe_analysis_trace=_safe_trace(),
    )


def _assert_error_omits_private_path(exc: BaseException, private_path: Path) -> None:
    message = str(exc).lower()
    private_markers = {
        str(private_path).lower(),
        str(private_path).replace("\\", "\\\\").lower(),
        ".codex",
    }
    assert all(marker not in message for marker in private_markers)


def test_create_and_read_project_manifest_round_trip(tmp_path: Path) -> None:
    storage = LocalJsonStorage(tmp_path / "storage root with spaces")
    manifest = _manifest()

    created = storage.create_project(manifest)
    read_back = storage.read_project("project-alpha")

    assert created == manifest
    assert read_back == manifest
    assert read_back.context == _context()
    assert storage.list_projects() == (manifest,)


def test_input_references_are_retained_without_copying_raw_input_content(
    tmp_path: Path,
) -> None:
    raw_input = "PRIVATE RAW FEEDBACK THAT MUST NOT BE COPIED"
    storage_root = tmp_path / "storage"
    original_input_path = tmp_path / "source inputs" / "player_feedback.txt"
    original_input_path.parent.mkdir()
    original_input_path.write_text(raw_input, encoding="utf-8")
    storage = LocalJsonStorage(storage_root)

    storage.create_project(_manifest())
    manifest_json = (
        storage_root / "projects" / "project-alpha" / "manifest.json"
    ).read_text(encoding="utf-8")

    assert "Player feedback TXT upload" in manifest_json
    assert "inputs/player_feedback.txt" in manifest_json
    assert raw_input not in manifest_json
    assert str(original_input_path) not in manifest_json


def test_add_read_and_delete_run_record(tmp_path: Path) -> None:
    storage = LocalJsonStorage(tmp_path / "storage")
    storage.create_project(_manifest())

    added = storage.add_run("project-alpha", _run_record())
    read_back = storage.read_run("project-alpha", "run-001")

    assert added == _run_record()
    assert read_back.safe_analysis_trace.provider == "mock"
    assert read_back.public_json_schema_version == "3c.3"
    assert storage.read_project("project-alpha").runs == ("run-001",)

    updated_manifest = storage.delete_run("project-alpha", "run-001")

    assert updated_manifest.runs == ()
    with pytest.raises(StorageNotFoundError):
        storage.read_run("project-alpha", "run-001")


def test_delete_project_removes_storage_owned_records_under_root(
    tmp_path: Path,
) -> None:
    storage_root = tmp_path / "storage"
    project_dir = storage_root / "projects" / "project-alpha"
    storage = LocalJsonStorage(storage_root)
    storage.create_project(_manifest())
    storage.add_run("project-alpha", _run_record())

    assert project_dir.exists()

    storage.delete_project("project-alpha")

    assert not project_dir.exists()
    with pytest.raises(StorageNotFoundError):
        storage.read_project("project-alpha")


def test_malformed_manifest_json_is_rejected_without_private_path(
    tmp_path: Path,
) -> None:
    storage_root = tmp_path / "storage"
    project_dir = storage_root / "projects" / "project-alpha"
    project_dir.mkdir(parents=True)
    (project_dir / "manifest.json").write_text("{not valid json", encoding="utf-8")
    storage = LocalJsonStorage(storage_root)

    with pytest.raises(StorageValidationError) as exc_info:
        storage.read_project("project-alpha")

    assert "malformed" in str(exc_info.value)
    _assert_error_omits_private_path(exc_info.value, tmp_path)


def test_unsupported_future_manifest_version_is_rejected(tmp_path: Path) -> None:
    storage_root = tmp_path / "storage"
    project_dir = storage_root / "projects" / "project-alpha"
    project_dir.mkdir(parents=True)
    payload = _manifest().model_dump(mode="json") | {"manifest_version": 999}
    (project_dir / "manifest.json").write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )
    storage = LocalJsonStorage(storage_root)

    with pytest.raises(StorageVersionError) as exc_info:
        storage.read_project("project-alpha")

    assert "unsupported future storage version" in str(exc_info.value)
    _assert_error_omits_private_path(exc_info.value, tmp_path)


def test_unsupported_future_run_version_is_rejected(tmp_path: Path) -> None:
    storage_root = tmp_path / "storage"
    storage = LocalJsonStorage(storage_root)
    storage.create_project(_manifest())
    run_dir = storage_root / "projects" / "project-alpha" / "runs"
    run_dir.mkdir()
    payload = _run_record().model_dump(mode="json") | {"run_version": 999}
    (run_dir / "run-001.json").write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )

    with pytest.raises(StorageVersionError) as exc_info:
        storage.read_run("project-alpha", "run-001")

    assert "unsupported future storage version" in str(exc_info.value)
    _assert_error_omits_private_path(exc_info.value, tmp_path)


def test_missing_project_and_run_errors_are_deterministic(tmp_path: Path) -> None:
    storage = LocalJsonStorage(tmp_path / "storage")

    with pytest.raises(StorageNotFoundError) as missing_project:
        storage.read_project("project-missing")
    assert str(missing_project.value) == (
        "Project 'project-missing' was not found; create the project before reading "
        "or deleting it."
    )

    storage.create_project(_manifest())
    with pytest.raises(StorageNotFoundError) as missing_run:
        storage.read_run("project-alpha", "run-missing")
    assert str(missing_run.value) == (
        "Run 'run-missing' for project 'project-alpha' was not found; rerun the "
        "analysis or remove the stale run reference."
    )


def test_write_failure_is_wrapped_without_private_path(tmp_path: Path) -> None:
    blocked_root = tmp_path / "not-a-directory"
    blocked_root.write_text("blocks child directory creation", encoding="utf-8")
    storage = LocalJsonStorage(blocked_root)

    with pytest.raises(StorageWriteError) as exc_info:
        storage.create_project(_manifest())

    assert "storage permissions" in str(exc_info.value)
    _assert_error_omits_private_path(exc_info.value, tmp_path)


def test_invalid_storage_references_are_rejected() -> None:
    with pytest.raises(ValueError, match="storage reference"):
        InputReference(
            reference_id="feedback",
            kind="feedback_txt",
            display_label="Feedback",
            storage_internal_reference="C:\\Users\\private\\feedback.txt",
        )


def test_run_rejects_unknown_input_reference(tmp_path: Path) -> None:
    storage = LocalJsonStorage(tmp_path / "storage")
    storage.create_project(_manifest())
    run = RunRecord(
        run_id="run-unknown-input",
        project_id="project-alpha",
        created_at=_timestamp(9),
        input_reference_ids=("competitors", "missing-feedback"),
        provider_mode="offline",
        safe_analysis_trace=_safe_trace(),
    )

    with pytest.raises(StorageValidationError, match="unknown input records"):
        storage.add_run("project-alpha", run)


def test_storage_records_do_not_change_public_json_export_schema(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.delenv("GMI_PROVIDER", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    result = run_sample_analysis()
    payload = json.loads(result.json_export)
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)

    assert payload["schema_version"] == "3c.3"
    assert "manifest_version" not in payload
    assert "run_version" not in payload
    assert "project_storage" not in serialized
    assert "storage_internal_reference" not in serialized
