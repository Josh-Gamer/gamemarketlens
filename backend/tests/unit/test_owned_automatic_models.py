"""Automatic source-to-model handoff without legacy per-account plans."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, cast

import pytest

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.services.owned_competition_models import (
    CompletedCompetition,
    OwnedCompetitionModels,
)

if TYPE_CHECKING:
    from test_owned_automatic_collection import AutomaticOwner
    from test_owned_competition_models import ModelOwner
else:
    from tests.unit.test_owned_automatic_collection import AutomaticOwner
    from tests.unit.test_owned_competition_models import ModelOwner


async def prepared(sources: str) -> tuple[AutomaticOwner, ModelOwner]:
    source = AutomaticOwner(sources=sources)
    collected = await source.execute()
    db = ModelOwner()
    db.collected = collected
    db.current = collected.receipt
    db.proof, db.product, db.request = source.proof, source.product, source.request
    db.originals = source.originals
    db.operation = replace(source.operation, execution=db.recorder)
    db.payload = json.dumps(
        collected.bundle.model_dump(mode="json"),
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    db.strategy.read_collection_bytes.side_effect = lambda *_: db.payload
    db.strategy.plan.side_effect = AssertionError("No legacy plan lookup.")
    db.strategy.read_automatic_plan_bytes.return_value = (
        source.execution.model_dump_json().encode("utf-8")
    )
    db.strategy.read_automatic_phase.return_value = source.current
    db.strategy.command.side_effect = db.model_command
    return source, db


async def execute(source: AutomaticOwner, db: ModelOwner) -> CompletedCompetition:
    assert db.collected is not None
    with authorization_scope(db.proof), product_execution_scope(db.product):
        return await OwnedCompetitionModels(
            db.factory, BffWorkerExecutor(), db.queue, clock=lambda: db.clock
        ).execute(
            db.current.report_id,
            db.operation,
            db.request,
            db.collected,
            client=cast(OpenAIClient, db.transport),
            execution=source.execution,
            target=source.target,
        )


@pytest.mark.parametrize("sources", ["profiles", "history", "both"])
def test_automatic_collection_runs_both_model_roles(sources: str) -> None:
    async def run() -> None:
        source, db = await prepared(sources)
        result = await execute(source, db)
        assert result.collection_receipt == source.current.receipt
        assert len(db.transport.requests) == 2
        assert result.model_receipt.state == "completed"
        assert db.collected is not None
        assert result.saved.artifact.bundle == db.collected.bundle
        db.strategy.plan.assert_not_called()
        db.daily_products.finish.assert_not_called()
        assert db.daily_products.settle_bound.call_count == 2

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault", ["missing", "changed", "phase", "budget", "product", "deadline"]
)
def test_automatic_plan_is_revalidated_after_the_queue(fault: str) -> None:
    async def run() -> None:
        source, db = await prepared("history")
        if fault == "missing":
            db.strategy.read_automatic_plan_bytes.return_value = None
        elif fault == "changed":
            db.strategy.read_automatic_plan_bytes.return_value = b"{}"
        elif fault == "phase":
            db.strategy.read_automatic_phase.return_value = replace(
                source.current, binding=source.target
            )
        elif fault == "budget":
            source.execution = source.execution.model_copy(
                update={"request_sha256": "d" * 64}
            )
        elif fault == "product":
            db.product = replace(db.product, request_sha256="d" * 64)
            db.operation = replace(db.operation, product=db.product)
        else:
            db.clock = db.current.created_at + timedelta(
                seconds=db.current.collection_seconds + 480
            )
        with pytest.raises((ResearchCostUnavailable, ValueError)):
            await execute(source, db)
        assert not db.transport.requests and db.model is None

    asyncio.run(run())


@pytest.mark.parametrize("action", ["reserve", "dispatch", "settle", "complete"])
def test_automatic_unknown_commit_is_never_retried(action: str) -> None:
    async def run() -> None:
        source, db = await prepared("both")
        db.fail_action = action
        with pytest.raises(ResearchCostUncertain):
            await execute(source, db)
        assert "fail" not in [row[0] for row in db.model_actions]
        assert (
            len(db.transport.requests)
            == {
                "reserve": 0,
                "dispatch": 0,
                "settle": 1,
                "complete": 2,
            }[action]
        )

    asyncio.run(run())
