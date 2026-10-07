"""Detached read ordering, exact change detection and short visual transactions."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Final
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.storage.persistence_errors import PersistenceUnavailableError
from game_market_intel.storage.postgresql.visual_admission import SavedVisualAdmission
from game_market_intel.storage.report_history_records import (
    AutomaticReportIntegrityError,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)
from tools.verification.postgresql_foundation import _report_fixture

OPERATION: Final = "research_report_igdb_game_profile_run"
REPORT = "report-0123456789ab"


def snapshot_fixture() -> tuple[Any, StoredAutomaticReportSnapshot]:
    owner = uuid4()
    fixture = _report_fixture(owner, REPORT, OPERATION)
    return fixture, StoredAutomaticReportSnapshot(fixture.row, fixture.artifacts, owner)


def transaction(snapshot: StoredAutomaticReportSnapshot) -> MagicMock:
    unit = MagicMock()
    unit.__enter__.return_value = unit
    unit.__exit__.return_value = False
    unit.owner_user_id = snapshot.validate().report.owner_user_id
    unit.automatic_reports.read_active_snapshot.return_value = snapshot
    return unit


def test_snapshot_detaches_mutable_values_and_never_exposes_them_in_repr() -> None:
    fixture, captured = snapshot_fixture()
    before = captured.validate()
    fixture.row["research_object_title"] = "private corrupt title"
    fixture.artifacts[0]["content"] = b"private corrupt content"
    assert captured.validate() == before
    assert repr(captured) == "StoredAutomaticReportSnapshot()"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("research_object_title", "changed"),
        ("generation_number", False),
        ("generation_number", 0.0),
        ("source_summary", []),
        ("lifecycle_state", "user_deleted"),
    ],
)
def test_changed_projection_is_not_an_unchanged_read(field: str, value: Any) -> None:
    fixture, captured = snapshot_fixture()
    owner = captured.validate().report.owner_user_id
    changed = deepcopy(fixture.row)
    changed[field] = value
    assert not captured.unchanged(
        StoredAutomaticReportSnapshot(changed, fixture.artifacts, owner)
    )


def test_changed_artifact_owner_or_bytes_cannot_reuse_validated_snapshot() -> None:
    fixture, captured = snapshot_fixture()
    owner = captured.validate().report.owner_user_id
    assert captured.unchanged(
        StoredAutomaticReportSnapshot(fixture.row, fixture.artifacts, owner)
    )
    assert not captured.unchanged(
        StoredAutomaticReportSnapshot(fixture.row, fixture.artifacts, uuid4())
    )
    artifacts = deepcopy(fixture.artifacts)
    artifacts[0]["content"] += b" "
    changed = StoredAutomaticReportSnapshot(fixture.row, artifacts, owner)
    assert not captured.unchanged(changed)
    with pytest.raises(AutomaticReportIntegrityError):
        changed.validate()


def test_service_validates_only_after_successful_read_rollback_and_close() -> None:
    _, captured = snapshot_fixture()
    unit = transaction(captured)
    service = OwnedAutomaticReportHistoryService(
        MagicMock(return_value=unit), clock=MagicMock()
    )
    original = StoredAutomaticReportSnapshot.validate

    def validate(item: StoredAutomaticReportSnapshot) -> Any:
        unit.rollback.assert_called_once()
        unit.__exit__.assert_called_once()
        return original(item)

    with patch.object(StoredAutomaticReportSnapshot, "validate", validate):
        assert service.read(unit.owner_user_id, REPORT).report.report_id == REPORT
    unit.commit.assert_not_called()


@pytest.mark.parametrize("failure", ["rollback", "close"])
def test_read_failure_never_validates_or_releases_captured_content(
    failure: str,
) -> None:
    _, captured = snapshot_fixture()
    unit = transaction(captured)
    target = unit.rollback if failure == "rollback" else unit.__exit__
    target.side_effect = PersistenceUnavailableError()
    service = OwnedAutomaticReportHistoryService(
        MagicMock(return_value=unit), clock=MagicMock()
    )
    with (
        patch.object(StoredAutomaticReportSnapshot, "validate") as validate,
        pytest.raises(PersistenceUnavailableError),
    ):
        service.read(unit.owner_user_id, REPORT)
    validate.assert_not_called()


@pytest.mark.parametrize("changed", [False, True])
def test_visual_rechecks_capture_before_cache_release(changed: bool) -> None:
    fixture, captured = snapshot_fixture()
    detail = captured.validate()
    first, second = transaction(captured), transaction(captured)
    if changed:
        row = deepcopy(fixture.row)
        row["research_object_title"] = "changed after validation"
        second.automatic_reports.read_active_snapshot.return_value = (
            StoredAutomaticReportSnapshot(
                row, fixture.artifacts, detail.report.owner_user_id
            )
        )
    second.saved_visual_cache.return_value = b"synthetic cache"
    config = MagicMock(
        durable=True,
        owner_user_id=detail.report.owner_user_id,
        report_id=REPORT,
        canonical_sha256=detail.json_sha256,
    )
    config.document.return_value = {}
    factory = MagicMock(side_effect=[first, second])
    admission = SavedVisualAdmission(factory)
    original = StoredAutomaticReportSnapshot.validate

    def validate(item: StoredAutomaticReportSnapshot) -> Any:
        first.rollback.assert_called_once()
        first.__exit__.assert_called_once()
        assert factory.call_count == 1
        return original(item)

    with patch.object(StoredAutomaticReportSnapshot, "validate", validate):
        result = admission.cache(config, "web", "load")
    assert result == (None if changed else b"synthetic cache")
    if changed:
        second.saved_visual_cache.assert_not_called()
        second.commit.assert_not_called()
    else:
        second.saved_visual_cache.assert_called_once()
        second.commit.assert_called_once()
