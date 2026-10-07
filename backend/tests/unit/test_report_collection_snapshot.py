"""Library validation stays complete after the authenticated read is closed."""

from __future__ import annotations

from typing import Any, Final
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid4

import pytest

from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceOperationError,
    PersistenceUnavailableError,
)
from game_market_intel.storage.report_history_collection_snapshot import (
    StoredReportCapacitySnapshot,
    StoredReportListSnapshot,
    StoredReportPageSnapshot,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportIntegrityError,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)
from tools.verification.postgresql_foundation import _report_fixture

OPERATION: Final = "research_report_igdb_game_profile_run"


def original(
    owner: UUID, index: int = 1, *, corrupt: bool = False
) -> StoredAutomaticReportSnapshot:
    value = _report_fixture(owner, f"report-{index:012x}", OPERATION)
    if corrupt:
        value.artifacts[0]["content"] += b"changed"
    return StoredAutomaticReportSnapshot(value.row, value.artifacts, owner)


def capture(owner: UUID, method: str) -> Any:
    originals = StoredReportListSnapshot((original(owner),))
    capacity = StoredReportCapacitySnapshot(
        AccountProductPolicy(owner, False), 1, originals
    )
    return {
        "list": originals,
        "capacity": capacity,
        "page": StoredReportPageSnapshot(capacity, originals),
    }[method]


@pytest.mark.parametrize("method", ["list", "capacity", "page"])
@pytest.mark.parametrize("failure", [None, "rollback", "close"])
def test_collection_validates_after_clean_close_only(
    method: str, failure: str | None
) -> None:
    owner = uuid4()
    snapshot = capture(owner, method)
    unit = MagicMock()
    unit.owner_user_id = owner
    unit.__enter__.return_value = unit
    unit.__exit__.return_value = False
    query = {
        "list": "list_active_snapshot",
        "capacity": "read_capacity_snapshot",
        "page": "page_active_snapshot",
    }[method]
    getattr(unit.automatic_reports, query).return_value = snapshot
    if failure:
        target = unit.rollback if failure == "rollback" else unit.__exit__
        target.side_effect = PersistenceUnavailableError()
    service = OwnedAutomaticReportHistoryService(
        MagicMock(return_value=unit), clock=MagicMock()
    )
    validate_original = StoredAutomaticReportSnapshot.validate
    validated = 0

    def validate(value: StoredAutomaticReportSnapshot) -> Any:
        nonlocal validated
        unit.rollback.assert_called_once()
        unit.__exit__.assert_called_once()
        validated += 1
        return validate_original(value)

    with patch.object(StoredAutomaticReportSnapshot, "validate", validate):
        if failure:
            with pytest.raises(PersistenceUnavailableError):
                getattr(service, method)(owner)
            assert validated == 0
        else:
            assert getattr(service, method)(owner) is not None
            assert validated >= 1
    unit.commit.assert_not_called()


@pytest.mark.parametrize("index", range(1, 7))
def test_every_page_original_including_hidden_sixth_is_validated(index: int) -> None:
    owner = uuid4()
    page = StoredReportListSnapshot(
        tuple(original(owner, n, corrupt=n == index) for n in range(1, 7)), maximum=6
    )
    capacity = StoredReportCapacitySnapshot(AccountProductPolicy(owner, True), 6, None)
    with pytest.raises(AutomaticReportIntegrityError):
        StoredReportPageSnapshot(capacity, page).validate()


def test_six_report_page_preserves_cursor_order_and_capacity() -> None:
    owner = uuid4()
    page = StoredReportListSnapshot(
        tuple(original(owner, n) for n in range(1, 7)), maximum=6
    )
    capacity = StoredReportCapacitySnapshot(AccountProductPolicy(owner, True), 6, None)
    result = StoredReportPageSnapshot(capacity, page).validate()
    assert len(result.reports) == 5
    assert result.capacity.active_count == 6
    assert result.next_cursor is not None
    assert result.next_cursor.report_id == "report-000000000005"
    assert result.capacity.limit is None


@pytest.mark.parametrize("count", [0, 2])
def test_ordinary_capacity_must_match_fully_validated_originals(count: int) -> None:
    owner = uuid4()
    snapshot = StoredReportCapacitySnapshot(
        AccountProductPolicy(owner, False),
        count,
        StoredReportListSnapshot((original(owner),)),
    )
    with pytest.raises(AutomaticReportIntegrityError):
        snapshot.validate()


@pytest.mark.parametrize("method", ["capacity", "page"])
def test_foreign_original_cannot_be_released_as_current_owner(method: str) -> None:
    owner = uuid4()
    foreign = StoredReportListSnapshot((original(uuid4()),))
    capacity = StoredReportCapacitySnapshot(
        AccountProductPolicy(owner, False), 1, foreign
    )
    selected = (
        capacity
        if method == "capacity"
        else StoredReportPageSnapshot(capacity, foreign)
    )
    with pytest.raises(AutomaticReportIntegrityError):
        selected.validate()


def test_ordinary_capacity_and_legacy_list_cannot_skip_five_report_limit() -> None:
    owner = uuid4()
    with pytest.raises(AutomaticReportIntegrityError):
        StoredReportCapacitySnapshot(AccountProductPolicy(owner, False), 0, None)
    with pytest.raises(AutomaticReportIntegrityError):
        StoredReportListSnapshot(tuple(original(owner, n) for n in range(1, 7)))
    with pytest.raises(AutomaticReportIntegrityError):
        StoredReportListSnapshot((original(owner), original(owner))).validate()


def test_unexpected_detached_validation_error_remains_sanitized() -> None:
    owner = uuid4()
    service = OwnedAutomaticReportHistoryService(MagicMock(), clock=MagicMock())
    snapshot = MagicMock()
    snapshot.validate.side_effect = RuntimeError("private content")
    with patch.object(service, "_execute", return_value=snapshot):
        with pytest.raises(PersistenceOperationError) as caught:
            service.capacity(owner)
    assert "private" not in str(caught.value)
