"""Translation admission validates off-lock and refuses a changed saved snapshot."""

from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
)
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)
from tools.verification.publication_fixtures import canonical


class ReservationBoundary(Exception):
    """Stop the unit probe before any provider, commit or charge."""


@pytest.mark.parametrize(
    "change",
    [
        "none",
        "metadata",
        "artifact",
        "owner",
        "type",
        "missing",
        "authorization",
        "corrupt",
    ],
)
def test_translation_snapshot_validation_precedes_atomic_reservation(
    change: str,
) -> None:
    owner = UUID(int=1)
    original = canonical("bilingual-no-image")
    captured = StoredAutomaticReportSnapshot({"version": 1}, ({"data": b"one"},), owner)
    current: Any = StoredAutomaticReportSnapshot(
        {"version": True if change == "type" else 2 if change == "metadata" else 1},
        ({"data": b"two" if change == "artifact" else b"one"},),
        UUID(int=2) if change == "owner" else owner,
    )
    opened: list[MagicMock] = []
    units: list[MagicMock] = []

    def factory(_owner: UUID) -> Any:
        assert _owner == owner and not opened
        unit = MagicMock()
        units.append(unit)

        def enter() -> MagicMock:
            opened.append(unit)
            return unit

        unit.__enter__.side_effect = enter
        unit.__exit__.side_effect = lambda *_args: opened.pop() is None
        unit.automatic_reports.read_active_snapshot.return_value = (
            captured if len(units) == 1 else current
        )
        if len(units) == 2 and change in {"missing", "authorization"}:
            unit.automatic_reports.read_active_snapshot.side_effect = (
                PersistenceNotFoundError()
                if change == "missing"
                else SessionAuthorizationRequired()
            )
        unit.report_translation.command.side_effect = ReservationBoundary()
        return unit

    def validate(_snapshot: StoredAutomaticReportSnapshot) -> Any:
        assert not opened and len(units) == 1
        units[0].rollback.assert_called_once()
        units[0].daily_products.lock_execution.assert_not_called()
        queue.acquire.assert_not_called()
        if change == "corrupt":
            raise ValueError("Invalid saved original")
        return SimpleNamespace(report_json_bytes=original)

    binding_factory = TranslationBinding.for_original

    def bind(*args: Any, **kwargs: Any) -> TranslationBinding:
        assert not opened
        queue.acquire.assert_not_called()
        return binding_factory(*args, **kwargs)

    queue = MagicMock()
    client = MagicMock()
    service = OwnedReportTranslationService(factory, queue=queue)
    prefix = "game_market_intel.services.owned_report_translation."
    expected = {
        "none": ReservationBoundary,
        "missing": PersistenceNotFoundError,
        "authorization": SessionAuthorizationRequired,
        "corrupt": ValueError,
    }.get(change, ResearchCostUnavailable)
    with (
        patch(
            prefix + "current_authorization", return_value=SimpleNamespace(owner=owner)
        ),
        patch(prefix + "current_product_execution", return_value=None),
        patch(prefix + "bind_product_operation", return_value=None),
        patch.object(StoredAutomaticReportSnapshot, "validate", validate),
        patch.object(TranslationBinding, "for_original", staticmethod(bind)),
        pytest.raises(expected),
    ):
        service.execute(
            owner,
            "report-0123456789ab",
            client=client,
            language="zh-CN",
            mode="retranslate",
        )
    assert not opened
    if change == "corrupt":
        queue.acquire.assert_not_called()
        queue.cancel.assert_not_called()
    else:
        queue.acquire.assert_called_once()
        queue.cancel.assert_called_once()
    assert not client.mock_calls
    for unit in units:
        unit.commit.assert_not_called()
        unit.automatic_reports.read_active.assert_not_called()
    if change != "corrupt":
        units[1].daily_products.lock_execution.assert_called_once_with(required=False)
        if change == "none":
            assert units[1].report_translation.command.call_args.args[2] == "reserve"
        else:
            units[1].report_translation.command.assert_not_called()
