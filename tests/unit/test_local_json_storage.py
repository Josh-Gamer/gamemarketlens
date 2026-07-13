import json
import os
from datetime import UTC, datetime
from pathlib import Path, PureWindowsPath

import pytest
from pytest import MonkeyPatch

from game_market_intel.services.analysis import run_sample_analysis
from game_market_intel.storage import (
    CustomInputReviewMetadata,
    InputReference,
    LocalJsonStorage,
    ProjectContext,
    ProjectManifest,
    RunRecord,
    SafeAnalysisTrace,
    SourceLabelCoverage,
    StorageNotFoundError,
    StorageValidationError,
    StorageVersionError,
    StorageWriteError,
)
from game_market_intel.storage.local_json import (
    _relative_windows_path_for_containment,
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


def test_equivalent_windows_namespace_forms_are_contained() -> None:
    expected = PureWindowsPath("projects/project-alpha")
    cases = (
        (
            PureWindowsPath(r"\\?\c:\approved root\projects\project-alpha"),
            PureWindowsPath(r"C:\Approved Root"),
        ),
        (
            PureWindowsPath(r"C:\Approved Root\projects\project-alpha"),
            PureWindowsPath(r"\\?\c:\approved root"),
        ),
        (
            PureWindowsPath(r"\\?\UNC\server\share\approved\projects\project-alpha"),
            PureWindowsPath(r"\\Server\Share\Approved"),
        ),
        (
            PureWindowsPath(r"\\Server\Share\Approved\projects\project-alpha"),
            PureWindowsPath(r"\\?\UNC\server\share\approved"),
        ),
    )

    for candidate, root in cases:
        assert _relative_windows_path_for_containment(candidate, root) == expected


def test_windows_containment_rejects_outside_and_unsupported_namespaces() -> None:
    volume_namespace = r"\\?\Volume{01234567-89ab-cdef-0123-456789abcdef}\approved"
    cases = (
        (
            "common-prefix sibling",
            PureWindowsPath(r"C:\approved-root-evil\project"),
            PureWindowsPath(r"C:\approved-root"),
        ),
        (
            "different drive",
            PureWindowsPath(r"D:\approved-root\project"),
            PureWindowsPath(r"C:\approved-root"),
        ),
        (
            "different UNC share",
            PureWindowsPath(r"\\server\other\approved\project"),
            PureWindowsPath(r"\\server\share\approved"),
        ),
        (
            "outside parent",
            PureWindowsPath(r"C:\outside\project"),
            PureWindowsPath(r"C:\approved-root"),
        ),
        (
            "volume namespace candidate",
            PureWindowsPath(volume_namespace + r"\project"),
            PureWindowsPath(r"C:\approved-root"),
        ),
        (
            "volume namespace root",
            PureWindowsPath(volume_namespace + r"\project"),
            PureWindowsPath(volume_namespace),
        ),
        (
            "device namespace",
            PureWindowsPath(r"\\.\PhysicalDrive0"),
            PureWindowsPath(r"C:\approved-root"),
        ),
        (
            "NT object-manager namespace",
            PureWindowsPath(r"\Device\HarddiskVolume1\approved-root\project"),
            PureWindowsPath(r"C:\approved-root"),
        ),
    )

    for label, candidate, root in cases:
        try:
            _relative_windows_path_for_containment(candidate, root)
        except ValueError:
            continue
        pytest.fail(f"{label} was accepted as storage-root-contained")


@pytest.mark.skipif(os.name != "nt", reason="Windows namespace lifecycle regression")
def test_windows_containment_reresolves_root_and_preserves_resolved_io_path(
    tmp_path: Path,
) -> None:
    root = tmp_path / "approved-root"
    assert not root.exists()
    storage = LocalJsonStorage(root)
    candidate = root / "projects" / "project-alpha"
    candidate.mkdir(parents=True)
    expected_resolved_candidate = candidate.resolve(strict=False)

    actual = storage._ensure_under_root(candidate)

    assert str(actual) == str(expected_resolved_candidate)
    with pytest.raises(StorageValidationError, match="escaped the approved root"):
        storage._ensure_under_root(root.parent / "approved-root-evil")
    with pytest.raises(StorageValidationError, match="escaped the approved root"):
        storage._ensure_under_root(root / ".." / "outside")
    with pytest.raises(StorageValidationError, match="Project ID is invalid"):
        storage.read_project("../outside")


def test_containment_resolves_symlink_before_namespace_comparison(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    root = tmp_path / "approved-root"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    outside_manifest = outside / "manifest.json"
    outside_manifest.write_text("{}", encoding="utf-8")
    link = root / "outside-link"
    storage = LocalJsonStorage(root)
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (NotImplementedError, OSError):
        candidate = link / "manifest.json"
        resolved_outside = outside_manifest.resolve(strict=True)
        resolved_root = storage._root.resolve(strict=True)
        original_resolve = Path.resolve
        resolve_calls: list[Path] = []

        def controlled_resolve(path: Path, *, strict: bool = False) -> Path:
            resolve_calls.append(path)
            if path == candidate:
                return resolved_outside
            if path == storage._root:
                return resolved_root
            return original_resolve(path, strict=strict)

        monkeypatch.setattr(Path, "resolve", controlled_resolve)
        with pytest.raises(StorageValidationError, match="escaped the approved root"):
            storage._ensure_under_root(candidate)
        assert resolve_calls[:2] == [candidate, storage._root]
        return

    assert (link / "manifest.json").resolve(strict=True) == outside_manifest.resolve(
        strict=True
    )
    with pytest.raises(StorageValidationError, match="escaped the approved root"):
        storage._ensure_under_root(link / "manifest.json")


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
    assert read_back.input_review_metadata is None
    assert storage.read_project("project-alpha").runs == ("run-001",)

    updated_manifest = storage.delete_run("project-alpha", "run-001")

    assert updated_manifest.runs == ()
    with pytest.raises(StorageNotFoundError):
        storage.read_run("project-alpha", "run-001")


def test_add_read_run_record_with_custom_input_review_metadata(
    tmp_path: Path,
) -> None:
    storage = LocalJsonStorage(tmp_path / "storage")
    storage.create_project(_manifest())
    run = RunRecord(
        run_id="run-with-review",
        project_id="project-alpha",
        created_at=_timestamp(9),
        input_reference_ids=("competitors", "feedback"),
        provider_mode="offline",
        public_json_schema_version="3c.3",
        safe_analysis_trace=_safe_trace(),
        input_review_metadata=_input_review_metadata(),
    )

    added = storage.add_run("project-alpha", run)
    read_back = storage.read_run("project-alpha", "run-with-review")

    assert added.input_review_metadata == _input_review_metadata()
    assert read_back.input_review_metadata is not None
    assert read_back.input_review_metadata.competitor_record_count == 2
    assert read_back.input_review_metadata.feedback_record_count == 4
    assert read_back.input_review_metadata.required_competitor_columns_missing == ()


def test_old_run_record_without_input_review_metadata_remains_readable(
    tmp_path: Path,
) -> None:
    storage_root = tmp_path / "storage"
    storage = LocalJsonStorage(storage_root)
    storage.create_project(_manifest())
    storage.add_run("project-alpha", _run_record())
    run_path = storage_root / "projects" / "project-alpha" / "runs" / "run-001.json"
    payload = json.loads(run_path.read_text(encoding="utf-8"))
    payload.pop("input_review_metadata", None)
    run_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    read_back = storage.read_run("project-alpha", "run-001")

    assert read_back.input_review_metadata is None


def test_input_review_metadata_rejects_raw_bytes_paths_and_urls() -> None:
    safe_metadata = _input_review_metadata().model_dump()

    with pytest.raises(ValueError, match="raw bytes"):
        CustomInputReviewMetadata.model_validate(
            safe_metadata | {"supplied_project_context_fields": (b"raw",)}
        )

    with pytest.raises(ValueError, match="paths or URLs"):
        CustomInputReviewMetadata.model_validate(
            safe_metadata
            | {"required_competitor_columns_present": ("C:/Users/private.csv",)}
        )

    with pytest.raises(ValueError, match="paths or URLs"):
        CustomInputReviewMetadata.model_validate(
            safe_metadata
            | {"feedback_source_metadata_columns_present": ("https://source",)}
        )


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
