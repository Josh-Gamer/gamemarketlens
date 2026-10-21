"""Strategy queue waiting must not spend its distinct execution allowance."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import MagicMock, Mock, patch
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_contract import StrategyBundle
from game_market_intel.services.owned_strategy import (
    OwnedStrategyService,
    StrategyExecutionFailed,
    StrategyView,
)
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


@pytest.mark.parametrize("queue_seconds", [80, 330])
@pytest.mark.parametrize("execution_seconds", [119, 120])
def test_execution_deadline_starts_after_queue_and_still_expires(
    queue_seconds: int, execution_seconds: int
) -> None:
    raw = originals(NOW)
    request = request_for(raw, NOW)
    report_id = request.selections[0].report_id
    policy = plan().model_copy(
        update={"expires_at": NOW + timedelta(hours=1), "source_grants": grants()}
    )
    unit, queue = MagicMock(), Mock()
    unit.__enter__.return_value = unit
    unit.strategy.plan.return_value = policy
    by_id = dict(zip((row.report_id for row in request.selections), raw, strict=True))
    snapshots = {
        key: StoredAutomaticReportSnapshot({"report_id": key}, (), OWNER)
        for key in by_id
    }
    raw_by_snapshot = {snapshots[key]: value for key, value in by_id.items()}
    unit.automatic_reports.read_active_snapshot.side_effect = snapshots.__getitem__

    def command(report: str, run: UUID, action: str, **values: Any) -> Mock:
        return Mock(state="reserved" if action == "reserve" else "completed")

    unit.strategy.command.side_effect = command
    elapsed = [0.0]
    queue.acquire.side_effect = lambda *args, **kwargs: elapsed.__setitem__(
        0, float(queue_seconds)
    )
    service = OwnedStrategyService(
        lambda owner: unit,
        clock=lambda: NOW + timedelta(seconds=elapsed[0]),
        queue=queue,
    )
    view = StrategyView(raw[0], None, None, None)
    proof = BusinessSessionAuthorization(
        OWNER, UUID(int=152), b"a" * 32, NOW + timedelta(hours=1)
    )

    def generate(
        bundle: StrategyBundle, *, check: Callable[[], None], **kwargs: Any
    ) -> Mock:
        check()
        elapsed[0] += execution_seconds
        check()
        saved = Mock()
        saved.artifact.bundle = bundle
        saved.model_dump_json.return_value = "{}"
        return saved

    with (
        authorization_scope(proof),
        patch.object(
            StoredAutomaticReportSnapshot,
            "validate",
            lambda snapshot: Mock(report_json_bytes=raw_by_snapshot[snapshot]),
        ),
        patch(
            "game_market_intel.services.owned_strategy.time.monotonic",
            side_effect=lambda: elapsed[0],
        ),
        patch(
            "game_market_intel.services.owned_strategy.generate_strategy",
            side_effect=generate,
        ) as generated,
        patch("game_market_intel.services.owned_strategy.StrategyCostClient"),
        patch.object(service, "read", return_value=view) as read,
    ):
        if execution_seconds == 120:
            with pytest.raises(StrategyExecutionFailed):
                service.execute(
                    OWNER, report_id, request, client=cast(OpenAIClient, Mock())
                )
            read.assert_not_called()
        else:
            assert (
                service.execute(
                    OWNER, report_id, request, client=cast(OpenAIClient, Mock())
                )
                is view
            )
            read.assert_called_once()
        generated.assert_called_once()
    expected_actions = ["reserve", "fail" if execution_seconds == 120 else "complete"]
    actions = [call.args[2] for call in unit.strategy.command.call_args_list]
    assert actions == expected_actions
