"""Original-only service/product acceptance with synthetic storage and model IO."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock, patch
from uuid import UUID

import pytest

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import (
    authorization_scope,
    current_authorization,
)
from game_market_intel.daily_product_usage import DailyWindow, ProductAttempt
from game_market_intel.research_reports.automatic_strategy_inputs import (
    AutomaticOriginalInput,
    prepare_original,
)
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_figures import SavedStrategy
from game_market_intel.research_reports.strategy_inputs import StrategyRequest
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.services.owned_automatic_original import CompletedOriginal
from game_market_intel.services.owned_competition_collection import (
    OwnedCompetitionCollection,
)
from game_market_intel.services.owned_competition_models import OwnedCompetitionModels
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.owned_strategy import (
    StrategyExecutionFailed,
    StrategyUnitOfWork,
)
from tools.verification import strategy_fixtures
from tools.verification.strategy_fixtures import originals, request_for

if TYPE_CHECKING:
    from test_automatic_original import selected_policy
    from test_automatic_research_planning import compile, target
    from test_joint_game_evidence import scope as original_scope
    from test_owned_competition_models import ModelOwner
else:
    from tests.unit.test_automatic_original import selected_policy
    from tests.unit.test_automatic_research_planning import compile, target
    from tests.unit.test_joint_game_evidence import scope as original_scope
    from tests.unit.test_owned_competition_models import ModelOwner


class OriginalOwner(ModelOwner):
    """Reuse the model journal, never its collection execution or receipts."""

    def __init__(
        self,
        *,
        owner: int = 1,
        game: int = 0,
        translate: bool = False,
        permitted: bool = True,
        retention_seconds: int | None = None,
    ) -> None:
        super().__init__()
        shared = selected_policy()
        if not permitted:
            shared = shared.model_copy(
                update={
                    "source_grants": tuple(
                        g.model_copy(update=dict(model_text=False, model_metrics=False))
                        for g in shared.source_grants
                    )
                }
            )
        self.execution = compile(shared, owner=owner, game=game, translate=translate)
        if retention_seconds is None:
            raw = originals(self.clock)[game]
        else:
            end = self.clock + timedelta(seconds=retention_seconds)

            def retained(*args: Any, **kwargs: Any) -> JointScope:
                scope = original_scope(*args, **kwargs)
                return scope.model_copy(
                    update={
                        "use_versions": tuple(
                            use.model_copy(update={"retention_until": end})
                            for use in scope.use_versions
                        )
                    }
                )

            with patch.object(strategy_fixtures, "base_scope", side_effect=retained):
                raw = originals(self.clock)[game]
        self.target = target(self.execution, raw)
        assert self.target.plan is None
        self.originals = {self.target.original_report_id: raw}
        self.base = request_for((raw,), self.clock)
        self.request = CompetitionRequest.model_validate(
            {
                **self.base.model_dump(),
                "maximum_comparisons": shared.maximum_comparisons,
            }
        )
        self.proof = replace(self.proof, owner=self.execution.owner_user_id)
        self.product = ProductExecutionContext(
            self.execution.owner_user_id,
            self.execution.attempt_id,
            self.execution.request_sha256,
        )
        self.operation = replace(
            self.operation,
            owner=self.execution.owner_user_id,
            policy=self.execution.model_plan.cost,
            authorization=self.proof,
            product=self.product,
        )
        execution = self.execution
        self.start = ProductStart(
            ProductAttempt(
                owner_user_id=execution.owner_user_id,
                attempt_id=execution.attempt_id,
                request_sha256=execution.request_sha256,
                policy_version="synthetic-original-product",
                kind="report",
                window=DailyWindow.containing(execution.created_at),
                created_at=execution.created_at,
                execution_budget=execution.budget,
                stages=execution.stages,
            ),
            False,
            execution.model_plan,
            automatic_plan=execution,
        )
        self.bound = False
        self.registered: list[AutomaticOriginalInput] = []
        self.client_threads: list[int] = []
        self.close_threads: list[int] = []
        parent = self.start.attempt
        for stage in ("extraction", "synthesis"):
            parent = parent.dispatch(stage, self.clock).settle(stage, 0, self.clock)
        self.daily_products.read.return_value = parent.bind_original(
            self.target.original_report_id, self.target.original_sha256, self.clock
        )
        self.daily_products.operation.side_effect = self.bind
        self.strategy.read_automatic_plan_bytes.return_value = (
            execution.model_dump_json().encode("utf-8")
        )
        self.strategy.register_automatic_original.side_effect = self.register_original
        self.strategy.command.side_effect = self.model_command
        self.strategy.plan.side_effect = AssertionError("No per-account model catalog.")
        self.strategy.competition_plan.side_effect = AssertionError(
            "No legacy catalog."
        )
        self.collection = Mock(spec=OwnedCompetitionCollection)
        executor = BffWorkerExecutor()
        self.service = OwnedCompetitionProduct(
            self.factory,
            executor,
            self.collection,
            OwnedCompetitionModels(
                self.factory, executor, self.queue, clock=lambda: self.clock
            ),
            lambda *_: self.recorder,
            clock=lambda: self.clock,
            new_id=lambda: self.operation.operation_id,
        )

    def factory(self, owner: UUID) -> StrategyUnitOfWork:
        assert owner == self.execution.owner_user_id
        assert current_authorization() == self.proof
        return cast(StrategyUnitOfWork, self)

    def model_inputs(self) -> tuple[str, UUID, str, StrategyPlan, StrategyRequest]:
        return (
            self.target.original_report_id,
            self.operation.operation_id,
            self.target.sha256,
            self.execution.model_plan,
            self.base,
        )

    def bind(self, context: Any, kind: str, run: UUID, **kwargs: Any) -> None:
        assert self.open
        assert (context, kind, run) == (
            self.product,
            "strategy",
            self.operation.operation_id,
        )
        if kwargs.get("bind"):
            if self.bound:
                raise ResearchCostUnavailable()
            self.bound = True
        else:
            assert self.bound

    def register_original(self, prepared: AutomaticOriginalInput, run: UUID) -> str:
        assert self.open and self.bound and run == self.operation.operation_id
        assert prepared == prepare_original(
            self.execution,
            self.target,
            self.base,
            self.originals[self.target.original_report_id],
            now=self.clock,
        )
        self.registered.append(prepared)
        return self.target.sha256

    def client(self) -> OpenAIClient:
        assert not self.open and self.bound
        self.client_threads.append(threading.get_ident())
        setattr(self.transport, "close", self.close)
        return cast(OpenAIClient, self.transport)

    def close(self) -> None:
        assert not self.open
        self.close_threads.append(threading.get_ident())

    async def run(
        self,
        *,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> CompletedOriginal:
        with authorization_scope(self.proof), product_execution_scope(self.product):
            result = await self.service.execute(
                self.start,
                self.target.original_report_id,
                self.request,
                client_factory=self.client,
                cancelled=cancelled,
            )
            assert isinstance(result, CompletedOriginal)
            return result

    def assert_no_collection(self) -> None:
        self.collection.execute.assert_not_called()
        self.collection.execute_automatic.assert_not_called()
        self.strategy.register_collection.assert_not_called()
        self.strategy.register_automatic_target.assert_not_called()
        self.strategy.collection_command.assert_not_called()
        self.strategy.plan.assert_not_called()
        self.strategy.competition_plan.assert_not_called()
        self.daily_products.reserve.assert_not_called()
        self.daily_products.finish.assert_not_called()
        assert not self.open


@pytest.mark.parametrize("owner", [1, 2, 900])
@pytest.mark.parametrize("game", [0, 2])
@pytest.mark.parametrize("translate", [False, True])
def test_original_only_product_saves_two_roles_without_collection(
    owner: int,
    game: int,
    translate: bool,
) -> None:
    async def run() -> None:
        db = OriginalOwner(owner=owner, game=game, translate=translate)
        result = await db.run()
        assert result.model_receipt.state == "completed"
        assert result.model_receipt.plan == db.execution.model_plan
        assert db.saved_bytes is not None
        assert SavedStrategy.model_validate_json(db.saved_bytes) == result.saved
        assert result.saved.artifact.bundle == db.registered[0].bundle
        assert (
            result.saved.artifact.bundle.limitations
            == db.registered[0].bundle.limitations
        )
        assert len(db.registered) == 2 and db.registered[0] == db.registered[1]
        assert len(db.transport.requests) == 2
        assert db.daily_products.settle_bound.call_count == 2
        assert db.client_threads == db.close_threads
        assert len(db.client_threads) == 1
        assert db.client_threads[0] != threading.get_ident()
        assert all(t == db.client_threads[0] for t in db.transport_threads)
        assert all(t != threading.get_ident() for t in db.validations)
        db.assert_no_collection()
        with pytest.raises(ResearchCostUnavailable):
            await db.run()
        assert len(db.transport.requests) == 2

    asyncio.run(run())


def test_no_permitted_substantive_evidence_stops_before_queue_or_models() -> None:
    async def run() -> None:
        db = OriginalOwner(permitted=False)
        with pytest.raises(ValueError, match="substantive evidence"):
            await db.run()
        assert not db.registered and not db.transport.requests and db.model is None
        db.queue.acquire.assert_not_called()
        assert db.client_threads == db.close_threads
        db.assert_no_collection()

    asyncio.run(run())


@pytest.mark.parametrize("fault", ["plan", "original", "session", "lease", "cancel"])
def test_queue_exit_revalidates_input_and_authority(fault: str) -> None:
    async def run() -> None:
        db = OriginalOwner()
        stopped = False

        def queued(*_: Any, **__: Any) -> None:
            nonlocal stopped
            assert not db.open
            if fault == "plan":
                db.strategy.read_automatic_plan_bytes.return_value = b"{}"
            elif fault == "original":
                db.originals[db.target.original_report_id] = b"{}"
            elif fault == "session":
                db.clock = db.proof.admission_deadline
            elif fault == "lease":
                db.clock = db.execution.deadline_at
            else:
                stopped = True

        db.queue.acquire.side_effect = queued
        with pytest.raises((ValueError, ResearchCostUnavailable)):
            await db.run(cancelled=lambda: stopped)
        assert not db.transport.requests and db.model is None
        assert len(db.registered) == 1
        db.queue.cancel.assert_called_once()
        db.assert_no_collection()

    asyncio.run(run())


@pytest.mark.parametrize("action", ["reserve", "dispatch", "settle", "complete"])
def test_unknown_model_acknowledgement_never_retries_or_overwrites(action: str) -> None:
    async def run() -> None:
        db = OriginalOwner()
        db.fail_action = action
        with pytest.raises(ResearchCostUncertain):
            await db.run()
        assert (
            len(db.transport.requests)
            == {
                "reserve": 0,
                "dispatch": 0,
                "settle": 1,
                "complete": 2,
            }[action]
        )
        assert "fail" not in [a[0] for a in db.model_actions]
        assert db.client_threads == db.close_threads
        db.assert_no_collection()

    asyncio.run(run())


def test_unknown_registration_acknowledgement_stops_before_queue() -> None:
    async def run() -> None:
        db = OriginalOwner()

        def lose() -> None:
            if db.registered:
                db.fail_commit = True

        db.before_commit = lose
        with pytest.raises(ResearchCostUncertain):
            await db.run()
        assert len(db.registered) == 1
        assert db.model is None and not db.transport.requests
        db.queue.acquire.assert_not_called()
        db.assert_no_collection()

    asyncio.run(run())


def test_known_cancel_after_response_settles_usage_but_does_not_publish() -> None:
    async def run() -> None:
        db = OriginalOwner()
        stopped = False

        def cancel() -> None:
            nonlocal stopped
            stopped = True

        db.on_create = cancel
        with pytest.raises(StrategyExecutionFailed):
            await db.run(cancelled=lambda: stopped)
        assert db.model is not None
        assert db.model.synthesis_state == "settled"
        assert db.model.review_state == "released"
        assert db.model.state == "failed" and db.saved_bytes is None
        assert len(db.transport.requests) == 1
        db.assert_no_collection()

    asyncio.run(run())


@pytest.mark.parametrize("after_queue", [False, True])
def test_original_retention_expiry_prevents_more_dispatch(after_queue: bool) -> None:
    async def run() -> None:
        db = OriginalOwner(retention_seconds=10)

        def expire(*_: Any, **__: Any) -> None:
            db.clock += timedelta(seconds=11)

        if after_queue:
            db.on_create = expire
        else:
            db.queue.acquire.side_effect = expire
        with pytest.raises(
            StrategyExecutionFailed if after_queue else ResearchCostUnavailable
        ):
            await db.run()
        assert len(db.transport.requests) == int(after_queue)
        assert db.saved_bytes is None
        if after_queue:
            assert db.model is not None and db.model.synthesis_state == "settled"
            assert db.model.review_state == "released"
        else:
            assert db.model is None
            db.queue.cancel.assert_called_once()
        db.assert_no_collection()

    asyncio.run(run())


def test_queue_cleanup_failure_keeps_unknown_state() -> None:
    async def run() -> None:
        db = OriginalOwner()

        def expire(*_: Any, **__: Any) -> None:
            db.clock = db.execution.deadline_at

        db.queue.acquire.side_effect = expire
        db.queue.cancel.side_effect = RuntimeError("Synthetic cleanup ambiguity.")
        with pytest.raises(ResearchCostUncertain):
            await db.run()
        assert db.model is None and not db.transport.requests
        db.queue.cancel.assert_called_once()
        db.assert_no_collection()

    asyncio.run(run())


@pytest.mark.parametrize("unknown", [False, True])
def test_repeated_cancellation_drains_worker_and_client(unknown: bool) -> None:
    async def run() -> None:
        db = OriginalOwner()
        loop = asyncio.get_running_loop()
        entered, release = asyncio.Event(), threading.Event()

        def hold() -> None:
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(5), "Synthetic transport was not released."
            if unknown:
                raise TimeoutError("Synthetic missing provider response.")

        db.on_create = hold
        task = asyncio.create_task(db.run())
        try:
            await asyncio.wait_for(entered.wait(), 5)
            for _ in range(2):
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
        finally:
            release.set()
        with pytest.raises(
            ResearchCostUncertain if unknown else asyncio.CancelledError
        ):
            await task
        assert db.client_threads == db.close_threads
        assert db.model is not None and db.saved_bytes is None
        assert db.model.synthesis_state == ("dispatched" if unknown else "settled")
        db.assert_no_collection()

    asyncio.run(run())
