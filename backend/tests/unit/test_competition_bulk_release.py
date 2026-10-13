"""Atomic unused-source release with worker/SQL doubles, never fee release."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.competition_plan import (
    CompetitionPlan,
    PlannedHistory,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain

if TYPE_CHECKING:
    from test_competition_accounting import Transactions
else:
    from tests.unit.test_competition_accounting import Transactions


def maximum_inventory(db: Transactions) -> None:
    """Thirty reservations under an explicit synthetic plan; no source requests."""
    original = db.current.plan
    template = original.histories[0]
    histories = []
    for index in range(6):
        request = template.request.model_copy(update={"baseline_lookback_days": index})
        histories.append(
            PlannedHistory(
                request=request,
                use=template.use.model_copy(update={"request_sha256": request.sha256}),
            )
        )
    plan = original.model_copy(
        update={
            "profiles": tuple(
                original.profiles[0].model_copy(update={"igdb_id": 100 + index})
                for index in range(6)
            ),
            "histories": tuple(histories),
            "deadline_seconds": 1806,
        }
    )
    plan = CompetitionPlan.model_validate_json(plan.model_dump_json())
    value = db.current.model_dump(mode="json")
    value.update(
        plan=plan.model_dump(mode="json"),
        collection_receipts=[
            CollectionReceipt(call=call).model_dump(mode="json") for call in plan.calls
        ],
    )
    db.current = CompetitionCollectionRun.model_validate_json(json.dumps(value))
    db.pending = db.current


@pytest.mark.parametrize("maximum", [False, True])
def test_one_transaction_releases_only_unused_rows_and_is_idempotent(
    maximum: bool,
) -> None:
    async def run() -> None:
        db = Transactions()
        if maximum:
            maximum_inventory(db)
        accounting = db.adapter()
        await accounting.transition(db.current.plan.calls[-1], "dispatched")
        unknown = db.current.collection_receipts[-1]
        await accounting.release_reserved()
        assert db.commits == 2 and db.rollbacks == 0
        assert [action[0] for action in db.actions] == [
            "source_dispatch",
            "inspect",
            "release_unused",
        ]
        assert db.current.collection_receipts[-1] == unknown
        assert all(
            row.state == "released" and row.spent_usd_nano is None
            for row in db.current.collection_receipts[:-1]
        )
        assert len(db.current.collection_receipts) == (30 if maximum else 5)
        before = db.current
        await accounting.release_reserved()
        assert db.current == before and db.commits == 3
        assert len(db.actions) == 5
        db.strategy.command.assert_not_called()
        assert all(action[1] for action in db.actions[1:])

    asyncio.run(run())


@pytest.mark.parametrize("fault", ["partial", "unknown_rewrite", "deadline"])
def test_wrong_batch_result_rolls_back_before_commit(fault: str) -> None:
    async def run() -> None:
        db = Transactions()
        await db.adapter().transition(db.current.plan.calls[-1], "dispatched")
        before = db.current

        def incorrect(
            report: str, run_id: UUID, action: str, **kwargs: Any
        ) -> CompetitionCollectionRun:
            result = db.command(report, run_id, action, **kwargs)
            if action != "release_unused":
                return result
            if fault == "partial":
                return before
            if fault == "deadline":
                return result.model_copy(
                    update={"deadline_at": result.deadline_at - timedelta(seconds=1)}
                )
            rows = list(result.collection_receipts)
            rows[-1] = CollectionReceipt(call=rows[-1].call).advance("released")
            return result.model_copy(update={"collection_receipts": tuple(rows)})

        db.strategy.collection_command.side_effect = incorrect
        with pytest.raises(ResearchCostUncertain):
            await db.adapter().release_reserved()
        assert db.current == before and db.commits == 1 and not db.open

    asyncio.run(run())


def test_lost_batch_commit_acknowledgement_is_not_replayed() -> None:
    async def run() -> None:
        db = Transactions()
        db.fail_commit = True
        with pytest.raises(ResearchCostUncertain):
            await db.adapter().release_reserved()
        assert db.commits == 1 and not db.open
        assert [action[0] for action in db.actions] == ["inspect", "release_unused"]
        assert all(row.state == "released" for row in db.current.collection_receipts)
        db.strategy.command.assert_not_called()

    asyncio.run(run())
