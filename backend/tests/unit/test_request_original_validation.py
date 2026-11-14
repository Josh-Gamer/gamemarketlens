"""Exact-byte validation reuse never reuses database or session authority."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from copy import deepcopy
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from game_market_intel.research_reports.report_history_validation import (
    validate_active_report,
)
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.storage import report_history_snapshot as snapshots
from game_market_intel.storage.persistence_errors import PersistenceUnavailableError
from game_market_intel.storage.report_history_records import (
    AutomaticReportIntegrityError,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
    validated_originals,
)

if TYPE_CHECKING:
    from test_report_read_snapshot import REPORT, snapshot_fixture, transaction
else:
    from tests.unit.test_report_read_snapshot import (
        REPORT,
        snapshot_fixture,
        transaction,
    )


def test_identical_original_reuses_validation_after_each_fresh_closed_read() -> None:
    fixture, first = snapshot_fixture()
    owner = first.validate().report.owner_user_id
    second = StoredAutomaticReportSnapshot(fixture.row, fixture.artifacts, owner)
    units = [transaction(first), transaction(second)]
    factory = MagicMock(side_effect=units)
    service = OwnedAutomaticReportHistoryService(factory, clock=MagicMock())
    original = validate_active_report

    def detached(*args: Any) -> Any:
        units[0].rollback.assert_called_once()
        units[0].__exit__.assert_called_once()
        return original(*args)

    with (
        patch.object(
            snapshots, "validate_active_report", side_effect=detached
        ) as validate,
        validated_originals(),
    ):
        before = service.read(owner, REPORT)
        assert service.read(owner, REPORT) == before
        assert validate.call_count == 1
        assert factory.call_count == 2
        for unit in units:
            unit.__enter__.assert_called_once()
            unit.rollback.assert_called_once()
            unit.__exit__.assert_called_once()
            unit.commit.assert_not_called()
            unit.automatic_reports.read_active_snapshot.assert_called_once_with(
                REPORT, shared_read=True
            )


@pytest.mark.parametrize("failure", ["authorization", "rollback", "close"])
def test_cached_validation_cannot_release_a_failed_fresh_read(failure: str) -> None:
    _, snapshot = snapshot_fixture()
    owner = snapshot.validate().report.owner_user_id
    first, denied = transaction(snapshot), transaction(snapshot)
    target = (
        denied.__enter__
        if failure == "authorization"
        else denied.rollback
        if failure == "rollback"
        else denied.__exit__
    )
    target.side_effect = PersistenceUnavailableError()
    service = OwnedAutomaticReportHistoryService(
        MagicMock(side_effect=[first, denied]), clock=MagicMock()
    )
    with validated_originals():
        assert service.read(owner, REPORT).report.owner_user_id == owner
        with pytest.raises(PersistenceUnavailableError):
            service.read(owner, REPORT)


@pytest.mark.parametrize("change", ["owner", "metadata", "artifact", "type"])
def test_changed_original_is_revalidated_and_failed_witness_is_discarded(
    change: str,
) -> None:
    fixture, snapshot = snapshot_fixture()
    owner = snapshot.validate().report.owner_user_id
    row, artifacts = deepcopy(fixture.row), deepcopy(fixture.artifacts)
    if change == "owner":
        owner = uuid4()
    elif change == "metadata":
        row["research_object_title"] = "altered"
    elif change == "type":
        row["generation_number"] = False
    else:
        artifacts[0]["content"] += b" "
    modified = StoredAutomaticReportSnapshot(row, artifacts, owner)
    with (
        patch.object(
            snapshots, "validate_active_report", wraps=validate_active_report
        ) as validate,
        validated_originals(),
    ):
        expected = snapshot.validate()
        with pytest.raises(AutomaticReportIntegrityError):
            modified.validate()
        assert snapshot.validate() == expected
        assert validate.call_count == 3


def test_scope_is_single_original_and_never_shared_between_owners() -> None:
    _, first = snapshot_fixture()
    _, other = snapshot_fixture()
    with (
        patch.object(
            snapshots, "validate_active_report", wraps=validate_active_report
        ) as validate,
        validated_originals(),
    ):
        expected = first.validate()
        assert other.validate().report.owner_user_id != expected.report.owner_user_id
        assert first.validate() == expected
        assert validate.call_count == 3


@pytest.mark.parametrize("interrupted", [False, True])
def test_scope_exit_invalidates_even_copied_contexts(interrupted: bool) -> None:
    _, snapshot = snapshot_fixture()
    with patch.object(
        snapshots, "validate_active_report", wraps=validate_active_report
    ) as validate:
        try:
            with validated_originals():
                expected = snapshot.validate()
                inherited = copy_context()
                assert snapshot.validate() == expected
                assert validate.call_count == 1
                if interrupted:
                    raise RuntimeError("synthetic interrupted request")
        except RuntimeError:
            assert interrupted
        assert inherited.run(snapshot.validate) == expected
        assert snapshot.validate() == expected
        with validated_originals():
            assert snapshot.validate() == expected
        assert validate.call_count == 4


def test_worker_context_copy_does_not_reuse_another_thread_validation() -> None:
    _, snapshot = snapshot_fixture()
    with (
        patch.object(
            snapshots, "validate_active_report", wraps=validate_active_report
        ) as validate,
        validated_originals(),
        ThreadPoolExecutor(max_workers=1) as workers,
    ):
        expected = snapshot.validate()
        inherited = copy_context()
        assert workers.submit(inherited.run, snapshot.validate).result(5) == expected
        assert snapshot.validate() == expected
        assert validate.call_count == 2
