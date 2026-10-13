"""The source receipt adapter cannot manufacture authority or a model dispatch."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from time import monotonic
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_execution import ModelExecutionRecorder
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.source_scheduling import (
    SOURCE_TURN,
    SourceDispatch,
    SourceWaitRejected,
    SourceWork,
)

if TYPE_CHECKING:
    from test_competition_accounting import Transactions, repository
    from test_competition_collection_run import receipt
else:
    from tests.unit.test_competition_accounting import Transactions, repository
    from tests.unit.test_competition_collection_run import receipt


@pytest.mark.parametrize(
    "mutation",
    ["run", "binding", "action", "call", "observation", "oversized", "plan"],
)
def test_invalid_repository_command_stops_before_any_sql(mutation: str) -> None:
    original = receipt()
    repo, session = repository(original.model_dump(mode="json"))
    arguments: dict[str, Any] = {
        "report_id": original.report_id,
        "run_id": original.run_id,
        "action": "source_dispatch",
        "binding": original.binding_sha256,
        "plan": original.plan,
        "call": original.plan.calls[0],
    }
    if mutation == "run":
        arguments["run_id"] = UUID(int=0)
    elif mutation == "binding":
        arguments["binding"] = "invalid"
    elif mutation == "action":
        arguments["action"] = "reserve"
    elif mutation == "call":
        arguments["call"] = original.plan.calls[0].model_copy(
            update={"request_sha256": "b" * 64}
        )
    elif mutation == "observation":
        arguments["action"] = "source_return"
    elif mutation == "oversized":
        arguments["action"] = "source_return"
        arguments["observation"] = CollectionObservation(
            status_code=200,
            received_bytes=original.plan.calls[0].response_bytes + 1,
            body_complete=True,
            elapsed_ms=1,
        )
    else:
        arguments["plan"] = original.plan.model_copy(
            update={
                "model_plan": original.plan.model_plan.model_copy(
                    update={"owner_user_id": UUID(int=990)}
                )
            }
        )
    with pytest.raises(ResearchCostUnavailable):
        repo.collection_command(**arguments)
    session.execute.assert_not_called()


@pytest.mark.parametrize("expired", [False, True])
def test_worker_binds_only_the_active_source_turn(expired: bool) -> None:
    async def run() -> None:
        original = receipt()
        repo, session = repository(original.model_dump(mode="json"))
        task = asyncio.current_task()
        assert task is not None
        work = SourceWork(
            original.owner_user_id,
            UUID(int=994),
            "igdb",
            "report",
            monotonic() + 60,
            24,
            operation=original.run_id,
            step="competition-igdb-100",
        )
        dispatch = SourceDispatch(work, task, monotonic() + (-1 if expired else 24))
        token = SOURCE_TURN.set(dispatch)

        def send() -> None:
            repo.collection_command(
                original.report_id,
                original.run_id,
                "source_dispatch",
                binding=original.binding_sha256,
                plan=original.plan,
                call=original.plan.calls[0],
            )

        try:
            if expired:
                with pytest.raises(SourceWaitRejected):
                    await BffWorkerExecutor().run(send)
            else:
                await BffWorkerExecutor().run(send)
        finally:
            SOURCE_TURN.reset(token)
        statements = session.execute.call_args_list
        bound = [
            call
            for call in statements
            if "set_config('app.source_turn_id'" in str(call.args[0])
        ]
        commands = [
            call
            for call in statements
            if "gmi.competition_collection_command" in str(call.args[0])
        ]
        if expired:
            assert bound == commands == []
        else:
            assert len(bound) == len(commands) == 1
            assert bound[0].args[1] == {"request": str(work.request)}

    asyncio.run(run())


def test_product_source_accounting_uses_lock_without_model_or_daily_charges() -> None:
    async def run() -> None:
        db = Transactions()
        recorder = Mock(spec=ModelExecutionRecorder)
        product = ProductExecutionContext(
            db.current.owner_user_id, UUID(int=995), "c" * 64
        )
        db.operation = replace(
            db.operation,
            product=product,
            execution=cast(ModelExecutionRecorder, recorder),
        )
        await db.adapter().transition(db.current.plan.calls[-1], "dispatched")
        db.daily_products.lock_execution.assert_called_once_with(required=True)
        assert len(db.daily_products.mock_calls) == 1
        assert recorder.mock_calls == []
        assert db.operation.product is product
        assert db.current.collection_receipts[-1].state == "dispatched"

    asyncio.run(run())
