"""Strict immutable automatic-report history storage-model tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from game_market_intel.storage.report_history_models import (
    AutomaticReportHistoryIndex,
    AutomaticReportHistoryIndexEntry,
    AutomaticReportHistoryLineage,
    AutomaticReportHistoryParentSnapshot,
    AutomaticReportHistoryRetentionMetadata,
    AutomaticReportHistoryTransactionManifest,
)

NOW = datetime(2026, 8, 15, tzinfo=UTC)
SHA = "1" * 64


def _entry(
    report_id: str, saved_at: datetime = NOW
) -> AutomaticReportHistoryIndexEntry:
    return AutomaticReportHistoryIndexEntry(
        report_id=report_id,
        operation="research_report_igdb_game_profile_run",
        report_family="igdb_game_profile",
        saved_at=saved_at,
        generated_at=NOW,
        manifest_sha256=SHA,
        manifest_byte_count=100,
        root_report_id=report_id,
        parent_report_id=None,
        generation_number=0,
    )


def _parent() -> AutomaticReportHistoryParentSnapshot:
    return AutomaticReportHistoryParentSnapshot(
        report_id="report-111111111111",
        root_report_id="report-111111111111",
        generation_number=0,
        operation="research_report_igdb_game_profile_run",
        report_family="igdb_game_profile",
        saved_at=NOW,
        generated_at=NOW,
        research_object_id="game-222222222222",
        research_object_title="Example",
        scope_sha256=SHA,
    )


def test_index_defaults_are_explicit_versioned_empty_latest_five() -> None:
    index = AutomaticReportHistoryIndex()

    assert index.index_version == 1
    assert index.retention_limit == 5
    assert index.active_records == ()
    assert AutomaticReportHistoryRetentionMetadata().model_dump(mode="python") == {
        "policy": "global_latest_five",
        "retention_limit": 5,
        "automatic_ttl": False,
        "application_layer_encryption": False,
        "secure_erase_guaranteed": False,
        "deletion_mode": "best_effort_filesystem_delete",
    }


@pytest.mark.parametrize("version", (0, 2, 99))
def test_index_rejects_unsupported_versions(version: int) -> None:
    with pytest.raises(ValidationError):
        AutomaticReportHistoryIndex.model_validate(
            {"index_version": version, "retention_limit": 5, "active_records": ()},
            strict=True,
        )


def test_index_rejects_duplicates_wrong_order_and_more_than_five() -> None:
    first = _entry("report-111111111111", NOW)
    second = _entry("report-222222222222", NOW - timedelta(seconds=1))

    with pytest.raises(ValidationError):
        AutomaticReportHistoryIndex(active_records=(first, first))
    with pytest.raises(ValidationError):
        AutomaticReportHistoryIndex(active_records=(second, first))
    with pytest.raises(ValidationError):
        AutomaticReportHistoryIndex(
            active_records=tuple(
                _entry(f"report-{value:012x}", NOW - timedelta(seconds=value))
                for value in range(6)
            )
        )


def test_index_uses_report_id_as_deterministic_timestamp_tie_break() -> None:
    index = AutomaticReportHistoryIndex(
        active_records=(
            _entry("report-111111111111"),
            _entry("report-222222222222"),
        )
    )

    assert tuple(item.report_id for item in index.active_records) == (
        "report-111111111111",
        "report-222222222222",
    )


@pytest.mark.parametrize(
    "timestamp",
    (
        datetime(2026, 8, 15),
        datetime(2026, 8, 15, tzinfo=timezone(timedelta(hours=8))),
    ),
)
def test_storage_timestamps_must_be_aware_utc(timestamp: datetime) -> None:
    with pytest.raises(ValidationError):
        _entry("report-111111111111", timestamp)


def test_initial_lineage_has_exact_root_and_no_parent_state() -> None:
    lineage = AutomaticReportHistoryLineage(
        parent_report_id=None,
        root_report_id="report-111111111111",
        generation_number=0,
        refinement_kind="initial",
        parent_snapshot=None,
        scope_sha256=SHA,
    )

    assert lineage.lineage_version == 1
    assert lineage.parent_report_id is None
    assert lineage.parent_snapshot is None


@pytest.mark.parametrize(
    "update",
    (
        {"parent_report_id": "report-111111111111"},
        {"generation_number": 1},
        {"parent_snapshot": _parent()},
    ),
)
def test_initial_lineage_rejects_parent_or_nonzero_generation(
    update: dict[str, object],
) -> None:
    payload: dict[str, object] = {
        "parent_report_id": None,
        "root_report_id": "report-222222222222",
        "generation_number": 0,
        "refinement_kind": "initial",
        "parent_snapshot": None,
        "scope_sha256": SHA,
    }
    payload.update(update)

    with pytest.raises(ValidationError):
        AutomaticReportHistoryLineage.model_validate(payload, strict=True)


@pytest.mark.parametrize(
    "update",
    (
        {"root_report_id": "report-222222222222"},
        {"generation_number": 2},
        {"scope_sha256": "2" * 64},
        {"parent_report_id": "report-333333333333"},
    ),
)
def test_rerun_lineage_requires_exact_parent_snapshot_parity(
    update: dict[str, object],
) -> None:
    payload: dict[str, object] = {
        "parent_report_id": "report-111111111111",
        "root_report_id": "report-111111111111",
        "generation_number": 1,
        "refinement_kind": "rerun_same_scope",
        "parent_snapshot": _parent(),
        "scope_sha256": SHA,
    }
    payload.update(update)

    with pytest.raises(ValidationError):
        AutomaticReportHistoryLineage.model_validate(payload, strict=True)


def test_transaction_manifest_is_immutable_relative_and_kind_specific() -> None:
    transaction = AutomaticReportHistoryTransactionManifest(
        transaction_id="txn-11111111111111111111111111111111",
        kind="save",
        pre_index_sha256=None,
        candidate_index_sha256=SHA,
        target_report_id="report-111111111111",
        new_bundle_manifest_sha256=SHA,
        evicted_or_deleted_report_id=None,
        evicted_or_deleted_manifest_sha256=None,
        candidate_index_relative_path=(
            ".transactions/txn-11111111111111111111111111111111/candidate-index.json"
        ),
        index_temp_relative_path=("index.txn-11111111111111111111111111111111.tmp"),
        staging_bundle_relative_path=(
            ".transactions/txn-11111111111111111111111111111111/bundle"
        ),
        new_bundle_relative_path="reports/report-111111111111",
        cleanup_relative_path=None,
        tombstone_relative_path=None,
    )

    assert transaction.transaction_version == 1
    payload = transaction.model_dump(mode="python")
    payload["kind"] = "delete"
    with pytest.raises(ValidationError):
        AutomaticReportHistoryTransactionManifest.model_validate(payload, strict=True)


@pytest.mark.parametrize(
    "relative",
    (
        "../reports/report-111111111111",
        "/reports/report-111111111111",
        "C:/reports/report-111111111111",
        "\\\\server\\share",
        "\\\\?\\C:\\escape",
    ),
)
def test_transaction_paths_reject_escape_forms(relative: str) -> None:
    payload = {
        "transaction_id": "txn-11111111111111111111111111111111",
        "kind": "save",
        "pre_index_sha256": None,
        "candidate_index_sha256": SHA,
        "target_report_id": "report-111111111111",
        "new_bundle_manifest_sha256": SHA,
        "evicted_or_deleted_report_id": None,
        "evicted_or_deleted_manifest_sha256": None,
        "candidate_index_relative_path": relative,
        "index_temp_relative_path": "index.txn-11111111111111111111111111111111.tmp",
        "staging_bundle_relative_path": ".transactions/x/bundle",
        "new_bundle_relative_path": "reports/report-111111111111",
        "cleanup_relative_path": None,
        "tombstone_relative_path": None,
    }

    with pytest.raises(ValidationError):
        AutomaticReportHistoryTransactionManifest.model_validate(payload, strict=True)
