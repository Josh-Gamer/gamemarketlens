"""Strategy preparation leaves locks, then atomically rechecks every saved input."""

from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.services.owned_strategy import OwnedStrategyService
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)
from tools.verification.strategy_fixtures import originals, request_for

if TYPE_CHECKING:
    from test_strategy_inputs import NOW, grants
    from test_strategy_provider import OWNER, plan
else:
    from tests.unit.test_strategy_inputs import NOW, grants
    from tests.unit.test_strategy_provider import OWNER, plan


class ReservationBoundary(Exception):
    """Stop before a provider call, commit or fee reservation."""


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
        "snapshot_type",
        "current_type",
        "plan_changed",
        "plan_disabled",
        "expired",
        "cancelled",
    ],
)
@pytest.mark.parametrize("product_bound", [False, True])
def test_strategy_validates_off_lock_and_rechecks_all_selected_reports(
    change: str, product_bound: bool
) -> None:
    raw = originals(NOW)
    request = request_for(raw, NOW)
    keys = [row.report_id for row in request.selections]
    assert len(keys) > 1
    captured = {
        key: StoredAutomaticReportSnapshot(
            {"report_id": key, "version": 1}, ({"data": b"one"},), OWNER
        )
        for key in keys
    }
    by_snapshot = dict(zip(captured.values(), raw, strict=True))
    current: dict[str, Any] = dict(captured)
    current[keys[-1]] = StoredAutomaticReportSnapshot(
        {
            "report_id": keys[-1],
            "version": True if change == "type" else 2 if change == "metadata" else 1,
        },
        ({"data": b"two" if change == "artifact" else b"one"},),
        UUID(int=2) if change == "owner" else OWNER,
    )
    if change == "current_type":
        current[keys[-1]] = SimpleNamespace(validate=lambda: None)
    policy = plan().model_copy(
        update={"expires_at": NOW + timedelta(hours=1), "source_grants": grants()}
    )
    opened: list[MagicMock] = []
    units: list[MagicMock] = []
    time = [NOW]
    cancelled = [False]

    def factory(owner: UUID) -> Any:
        assert owner == OWNER and not opened
        unit = MagicMock()
        units.append(unit)
        later = len(units) == 2

        def enter() -> MagicMock:
            opened.append(unit)
            return unit

        def snapshot(key: str) -> Any:
            if key == keys[-1]:
                if later and change == "missing":
                    raise PersistenceNotFoundError()
                if later and change == "authorization":
                    raise SessionAuthorizationRequired()
                if not later and change == "snapshot_type":
                    return SimpleNamespace(validate=lambda: None)
            return current[key] if later else captured[key]

        unit.__enter__.side_effect = enter
        unit.__exit__.side_effect = lambda *_args: opened.pop() is None
        unit.automatic_reports.read_active_snapshot.side_effect = snapshot
        unit.strategy.plan.return_value = policy
        if later:
            if change == "plan_changed":
                unit.strategy.plan.return_value = policy.model_copy(
                    update={"authorization_reference": "changed-after-validation"}
                )
            elif change == "plan_disabled":
                unit.strategy.plan.return_value = None
            elif change == "expired":
                time[0] = NOW + timedelta(hours=2)
            elif change == "cancelled":
                cancelled[0] = True
        unit.strategy.command.side_effect = ReservationBoundary()
        return unit

    def validate(snapshot: StoredAutomaticReportSnapshot) -> Any:
        assert not opened and len(units) == 1
        units[0].rollback.assert_called_once()
        units[0].daily_products.lock_execution.assert_not_called()
        queue.acquire.assert_not_called()
        if change == "corrupt" and snapshot is captured[keys[-1]]:
            raise ValueError("Invalid saved original")
        return SimpleNamespace(report_json_bytes=by_snapshot[snapshot])

    def bundle(*args: Any, **kwargs: Any) -> Any:
        assert not opened and len(units) == 1
        queue.acquire.assert_called_once()
        return build_bundle(*args, **kwargs)

    queue, client = MagicMock(), MagicMock()
    service = OwnedStrategyService(
        factory,
        queue=queue,
        clock=lambda: time[0],
        execution_factory=MagicMock() if product_bound else None,
    )
    prefix = "game_market_intel.services.owned_strategy."
    expected = {
        "none": ReservationBoundary,
        "missing": PersistenceNotFoundError,
        "authorization": SessionAuthorizationRequired,
        "corrupt": ValueError,
        "expired": ValueError,
    }.get(change, ResearchCostUnavailable)
    with (
        patch(
            prefix + "current_authorization", return_value=SimpleNamespace(owner=OWNER)
        ),
        patch(
            prefix + "current_product_execution",
            return_value=object() if product_bound else None,
        ),
        patch(
            prefix + "bind_product_operation",
            return_value=object() if product_bound else None,
        ),
        patch.object(StoredAutomaticReportSnapshot, "validate", validate),
        patch(prefix + "build_bundle", side_effect=bundle),
        pytest.raises(expected),
    ):
        service.execute(
            OWNER,
            keys[0],
            request,
            client=client,
            cancelled=lambda: cancelled[0],
            expected_plan_sha256=policy.sha256,
        )
    assert not opened and not client.mock_calls
    if change in {"corrupt", "snapshot_type"}:
        queue.acquire.assert_not_called()
        queue.cancel.assert_not_called()
    else:
        queue.acquire.assert_called_once()
        queue.cancel.assert_called_once()
    for unit in units:
        unit.commit.assert_not_called()
        unit.automatic_reports.read_active.assert_not_called()
    if len(units) == 2:
        units[1].daily_products.lock_execution.assert_called_once_with(
            required=product_bound
        )
        if change == "none":
            assert units[1].strategy.command.call_args.args[2] == "reserve"
            assert units[1].automatic_reports.read_active_snapshot.call_count == len(
                keys
            )
        else:
            units[1].strategy.command.assert_not_called()
