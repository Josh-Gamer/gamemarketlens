"""Atomic storage and deletion tests for decision continuity."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pytest import MonkeyPatch

from game_market_intel.storage import (
    CustomInputReviewMetadata,
    DecisionItem,
    DecisionRecord,
    DecisionScopeSummary,
    InputReference,
    LocalJsonStorage,
    ProjectContext,
    ProjectManifest,
    ResultSnapshot,
    RunRecord,
    SafeAnalysisTrace,
    SnapshotFeedbackEvidence,
    SnapshotFinding,
    SourceLabelCoverage,
    StorageNotFoundError,
    StorageValidationError,
    StorageVersionError,
    StorageWriteError,
    decision_id_for_snapshot,
    snapshot_id_for_run,
)

FB_ID = "fb-222222222222"


def _trace() -> SafeAnalysisTrace:
    return SafeAnalysisTrace(
        generated_at=datetime(2026, 7, 23, 10, tzinfo=UTC),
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


def _review() -> CustomInputReviewMetadata:
    return CustomInputReviewMetadata(
        competitor_input_kind="CSV",
        feedback_input_kind="TXT",
        competitor_record_count=1,
        feedback_record_count=1,
        competitor_source_type_status="not_supplied",
        competitor_source_label_coverage=SourceLabelCoverage(
            present_count=1, total_count=1
        ),
        feedback_source_metadata_status="not_applicable_for_txt",
        feedback_source_label_coverage=SourceLabelCoverage(
            present_count=1, total_count=1
        ),
    )


def _records() -> tuple[ProjectManifest, RunRecord, ResultSnapshot, DecisionRecord]:
    project_id = "project-alpha"
    run_id = "run-alpha"
    timestamp = datetime(2026, 7, 23, 10, tzinfo=UTC)
    manifest = ProjectManifest(
        project_id=project_id,
        title="Project Alpha",
        created_at=timestamp,
        updated_at=timestamp,
        context=ProjectContext(
            target_market="North America",
            platforms=("PC",),
            genre="Action",
            audience="Core players",
            business_question="What should be reviewed?",
        ),
        input_references=(
            InputReference(
                reference_id="feedback",
                kind="feedback_txt",
                display_label="feedback.txt",
                storage_internal_reference="private/feedback",
            ),
        ),
        runs=(run_id,),
    )
    run = RunRecord(
        run_id=run_id,
        project_id=project_id,
        created_at=timestamp,
        input_reference_ids=("feedback",),
        provider_mode="offline",
        public_json_schema_version="3c.3",
        safe_analysis_trace=_trace(),
        input_review_metadata=_review(),
    )
    snapshot_id = snapshot_id_for_run(run_id)
    snapshot = ResultSnapshot(
        snapshot_id=snapshot_id,
        project_id=project_id,
        run_id=run_id,
        captured_at=timestamp,
        analysis_generated_at=timestamp,
        source_public_json_schema_version="3c.3",
        safe_analysis_trace=_trace(),
        scope_summary=DecisionScopeSummary(
            project_name="Project Alpha",
            target_market="North America",
            platforms=("PC",),
            genre="Action",
            audience="Core players",
            business_question="What should be reviewed?",
            competitor_count=1,
            feedback_count=1,
            game_source_label="Supplied brief",
        ),
        opportunities=(
            SnapshotFinding(
                item_key="opportunity:0",
                family="opportunity",
                original_index=0,
                title="Opportunity",
                analysis="Generated analysis",
                evidence_ids=(FB_ID,),
            ),
        ),
        feedback_evidence=(
            SnapshotFeedbackEvidence(
                evidence_id=FB_ID,
                text="Sensitive feedback sentinel",
                source_label="feedback.txt",
            ),
        ),
    )
    decision = DecisionRecord(
        decision_id=decision_id_for_snapshot(snapshot_id),
        snapshot_id=snapshot_id,
        items=(
            DecisionItem(
                item_key="opportunity:0",
                disposition="advance",
                note="Sensitive note sentinel",
            ),
        ),
    )
    return manifest, run, snapshot, decision


def _paths(root: Path) -> tuple[Path, Path, Path, Path]:
    manifest, run, snapshot, decision = _records()
    project = root / "projects" / manifest.project_id
    return (
        project / "manifest.json",
        project / "runs" / f"{run.run_id}.json",
        project / "snapshots" / f"{snapshot.snapshot_id}.json",
        project / "decisions" / f"{decision.decision_id}.json",
    )


def test_four_object_publication_is_complete_and_readable(tmp_path: Path) -> None:
    root = tmp_path / "records"
    storage = LocalJsonStorage(root)
    manifest, run, snapshot, decision = _records()

    stored = storage.create_project_with_continuity(manifest, run, snapshot, decision)

    assert stored == (manifest, run, snapshot, decision)
    assert all(path.exists() for path in _paths(root))
    assert storage.has_decision_continuity(manifest.project_id, run.run_id)
    assert storage.read_decision_context(manifest.project_id, run.run_id) == (
        snapshot,
        decision,
    )
    assert not (root / ".transactions").exists()


def test_semantic_mismatch_is_rejected_before_publication(tmp_path: Path) -> None:
    root = tmp_path / "records"
    storage = LocalJsonStorage(root)
    manifest, run, snapshot, decision = _records()
    mismatched_manifest = manifest.model_copy(
        update={
            "context": manifest.context.model_copy(
                update={"target_market": "Different target market"}
            )
        }
    )

    with pytest.raises(StorageValidationError, match="does not match"):
        storage.create_project_with_continuity(
            mismatched_manifest,
            run,
            snapshot,
            decision,
        )

    assert not (root / "projects" / manifest.project_id).exists()
    assert not (root / ".transactions").exists()
    assert not (root / ".deletions").exists()


def test_staging_reconciliation_failure_leaves_zero_publication(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    root = tmp_path / "records"
    storage = LocalJsonStorage(root)
    manifest, run, snapshot, decision = _records()

    def fail_reconciliation(*_args: Any, **_kwargs: Any) -> None:
        raise StorageValidationError("controlled staging reconciliation failure")

    monkeypatch.setattr(
        LocalJsonStorage,
        "_reconcile_staged_project_bundle",
        fail_reconciliation,
    )
    with pytest.raises(StorageValidationError, match="controlled staging"):
        storage.create_project_with_continuity(manifest, run, snapshot, decision)

    assert not (root / "projects" / manifest.project_id).exists()
    assert not list((root / ".transactions").glob("**/*"))
    assert not (root / ".deletions").exists()


@pytest.mark.parametrize("fail_on_write", [1, 2, 3, 4])
def test_every_bundle_write_failure_leaves_no_active_partial_project(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
    fail_on_write: int,
) -> None:
    root = tmp_path / "records"
    storage = LocalJsonStorage(root)
    manifest, run, snapshot, decision = _records()
    original_write = LocalJsonStorage._atomic_write
    calls = 0

    def fail_selected_write(
        instance: LocalJsonStorage,
        target: Path,
        record: Any,
    ) -> None:
        nonlocal calls
        calls += 1
        if calls == fail_on_write:
            raise StorageWriteError("controlled write failure")
        original_write(instance, target, record)

    monkeypatch.setattr(LocalJsonStorage, "_atomic_write", fail_selected_write)
    with pytest.raises(StorageWriteError):
        storage.create_project_with_continuity(manifest, run, snapshot, decision)

    assert not (root / "projects" / manifest.project_id).exists()
    assert (
        not list((root / ".transactions").glob("**/*"))
        if (root / ".transactions").exists()
        else True
    )


def test_bundle_publication_failure_leaves_no_active_partial_project(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    root = tmp_path / "records"
    storage = LocalJsonStorage(root)
    manifest, run, snapshot, decision = _records()
    original_replace = Path.replace
    project_dir = root / "projects" / manifest.project_id

    def fail_final_publication(source: Path, target: Path) -> Path:
        if source.parent == root / ".transactions" and target == project_dir:
            raise OSError("controlled publication failure")
        return original_replace(source, target)

    monkeypatch.setattr(Path, "replace", fail_final_publication)
    with pytest.raises(StorageWriteError):
        storage.create_project_with_continuity(manifest, run, snapshot, decision)

    assert not project_dir.exists()
    assert (
        not list((root / ".transactions").glob("**/*"))
        if (root / ".transactions").exists()
        else True
    )


def test_missing_corrupt_unsupported_versions_and_relationship_sidecars_fail_closed(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    cases = (
        "missing_snapshot",
        "missing_decision",
        "corrupt",
        "future_snapshot",
        "future_decision",
        "relationship",
        "metadata_mismatch",
        "orphan",
    )
    for case in cases:
        case_root = root / case
        storage = LocalJsonStorage(case_root)
        manifest, run, snapshot, decision = _records()
        storage.create_project_with_continuity(manifest, run, snapshot, decision)
        manifest_path, _, snapshot_path, decision_path = _paths(case_root)
        if case == "missing_snapshot":
            snapshot_path.unlink()
        elif case == "missing_decision":
            decision_path.unlink()
        elif case == "corrupt":
            decision_path.write_text("{", encoding="utf-8")
        elif case == "future_snapshot":
            payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
            payload["snapshot_version"] = 2
            snapshot_path.write_text(json.dumps(payload), encoding="utf-8")
        elif case == "future_decision":
            payload = json.loads(decision_path.read_text(encoding="utf-8"))
            payload["decision_version"] = 2
            decision_path.write_text(json.dumps(payload), encoding="utf-8")
        elif case == "relationship":
            payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
            payload["project_id"] = "project-other"
            snapshot_path.write_text(json.dumps(payload), encoding="utf-8")
        elif case == "metadata_mismatch":
            payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
            payload["scope_summary"]["project_name"] = "Different project"
            snapshot_path.write_text(json.dumps(payload), encoding="utf-8")
        else:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
            payload["runs"] = []
            manifest_path.write_text(json.dumps(payload), encoding="utf-8")

        assert not storage.has_decision_continuity(manifest.project_id, run.run_id)
        expected = (
            StorageVersionError
            if case.startswith("future_")
            else StorageValidationError
        )
        with pytest.raises(expected):
            storage.read_decision_context(manifest.project_id, run.run_id)


def test_project_delete_uses_private_tombstone_and_cleans_complete_bundle(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    storage = LocalJsonStorage(root)
    manifest, run, snapshot, decision = _records()
    storage.create_project_with_continuity(manifest, run, snapshot, decision)

    storage.delete_project(manifest.project_id)

    assert not (root / "projects" / manifest.project_id).exists()
    assert not (root / ".deletions").exists()
    with pytest.raises(StorageNotFoundError):
        storage.read_project(manifest.project_id)


def test_project_delete_cleanup_failure_keeps_active_namespace_hidden(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    root = tmp_path / "records"
    storage = LocalJsonStorage(root)
    manifest, run, snapshot, decision = _records()
    storage.create_project_with_continuity(manifest, run, snapshot, decision)
    original_rmtree = shutil.rmtree

    def fail_tombstone(path: Path, *args: Any, **kwargs: Any) -> None:
        if str(path).endswith(".tombstone"):
            raise OSError("controlled cleanup failure")
        original_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(shutil, "rmtree", fail_tombstone)
    with pytest.raises(StorageWriteError, match="cleanup"):
        storage.delete_project(manifest.project_id)

    assert not (root / "projects" / manifest.project_id).exists()
    assert list((root / ".deletions").glob("*.tombstone"))


def test_internal_run_delete_cascades_sidecars_and_preserves_old_compatibility(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    storage = LocalJsonStorage(root)
    manifest, run, snapshot, decision = _records()
    storage.create_project_with_continuity(manifest, run, snapshot, decision)

    updated = storage.delete_run(manifest.project_id, run.run_id)

    assert updated.runs == ()
    assert all(not path.exists() for path in _paths(root)[1:])
    assert (root / "projects" / manifest.project_id / "manifest.json").exists()

    old_root = tmp_path / "old-records"
    old_storage = LocalJsonStorage(old_root)
    old_storage.create_project_with_run(manifest, run)
    assert old_storage.delete_run(manifest.project_id, run.run_id).runs == ()


def test_storage_ids_and_root_containment_reject_user_path_traversal(
    tmp_path: Path,
) -> None:
    storage = LocalJsonStorage(tmp_path / "records")
    for value in ("../escape", "..\\escape", "/absolute"):
        with pytest.raises(StorageValidationError):
            storage.delete_project(value)
