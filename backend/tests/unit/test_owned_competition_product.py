"""Admitted B orchestration through real source/model owners, synthetic IO only."""

from __future__ import annotations

import asyncio
import threading
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import (
    DailyWindow,
    ProductAttempt,
    StageCharge,
)
from game_market_intel.research_reports.competition_product_authority import (
    CompetitionProductAuthority,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.services.owned_competition_collection import (
    OwnedCompetitionCollection,
)
from game_market_intel.services.owned_competition_models import OwnedCompetitionModels
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)

if TYPE_CHECKING:
    from test_owned_competition_models import ModelOwner
else:
    from tests.unit.test_owned_competition_models import ModelOwner


class ProductOwner(ModelOwner):
    def __init__(self) -> None:
        super().__init__()
        self.authority = CompetitionProductAuthority(revision=3, plan=self.current.plan)
        cost = self.current.plan.model_plan.cost
        attempt = ProductAttempt(
            owner_user_id=self.product.owner_user_id,
            attempt_id=self.product.attempt_id,
            request_sha256=self.product.request_sha256,
            policy_version="synthetic-orchestration",
            kind="strategy",
            window=DailyWindow.containing(self.clock),
            created_at=self.clock,
            execution_budget=self.authority.budget,
            stages=(
                StageCharge(
                    stage="strategic_synthesis",
                    state="planned",
                    reserved_units=cost.reserve("extraction"),
                    cost_policy=cost,
                ),
                StageCharge(
                    stage="strategic_review",
                    state="planned",
                    reserved_units=cost.reserve("synthesis"),
                    cost_policy=cost,
                ),
            ),
        )
        self.start = ProductStart(
            attempt, False, self.authority.plan.model_plan, self.authority
        )
        self.strategy.competition_plan.return_value = self.authority
        self.strategy.plan.return_value = self.authority.plan.model_plan
        self.strategy.read_collection_bytes.side_effect = lambda *_: self.payload
        self.strategy.command.side_effect = self.model_command
        self.client_threads: list[int] = []
        self.close_threads: list[int] = []
        self.client_error: Exception | None = None
        self.close_error: Exception | None = None
        self.bind_error: Exception | None = None
        self.bound = False
        self.daily_products.operation.side_effect = self.bind
        self.history_calls = 0
        executor = BffWorkerExecutor()
        self.collection = OwnedCompetitionCollection(
            self.factory,
            executor,
            SourceAcquisitionGate(scheduler=self.scheduler),
            profiles=self.profiles,
            history=CompetitiveHistorySource(
                SecretStr("synthetic-history"),
                transport=httpx.MockTransport(self.history),
                utc_clock=lambda: self.clock,
            ),
            clock=lambda: self.clock,
        )
        self.models_owner = OwnedCompetitionModels(
            self.factory, executor, self.queue, clock=lambda: self.clock
        )
        self.service = OwnedCompetitionProduct(
            self.factory,
            executor,
            self.collection,
            self.models_owner,
            lambda *_: self.recorder,
            clock=lambda: self.clock,
            new_id=lambda: self.current.run_id,
        )

    def bind(self, *args: Any, **kwargs: Any) -> None:
        assert self.open
        if kwargs.get("bind"):
            if self.bound:
                raise ResearchCostUnavailable()
            if self.bind_error is not None:
                raise self.bind_error
            self.bound = True

    def history(self, _: httpx.Request) -> httpx.Response:
        assert not self.open and self.bound
        self.history_calls += 1
        return httpx.Response(200, json=[])

    def client(self) -> OpenAIClient:
        assert not self.open and self.current.state == "collected"
        assert self.scheduler.state.active == self.scheduler.state.waiting == 0
        self.client_threads.append(threading.get_ident())
        if self.client_error is not None:
            raise self.client_error
        setattr(self.transport, "close", self.close)
        return cast(OpenAIClient, self.transport)

    def close(self) -> None:
        assert not self.open
        self.close_threads.append(threading.get_ident())
        if self.close_error is not None:
            raise self.close_error

    async def run(self) -> object:
        with authorization_scope(self.proof), product_execution_scope(self.product):
            return await self.service.execute(
                self.start,
                self.current.report_id,
                self.request,
                client_factory=self.client,
            )


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "not_resumed",
        "no_checkpoint",
        "dispatched",
        "parent",
        "plan",
        "payload",
        "binding",
        "expired",
        "original",
    ],
)
def test_saved_source_resume_never_recollects_or_rebinds(fault: str) -> None:
    async def run() -> None:
        db = ProductOwner()
        attempt = db.start.attempt.bind_original(
            db.current.report_id, db.request.selections[0].original_sha256, db.clock
        )
        db.start = replace(db.start, attempt=attempt)
        db.client_error = RuntimeError("Synthetic stop before model reservation.")
        with pytest.raises(RuntimeError, match="Synthetic stop"):
            await db.run()
        assert db.current.state == "collected" and db.model is None
        assert not db.transport.requests
        checkpoint, payload = db.current, db.payload
        source_calls, history_calls = list(db.profiles.called), db.history_calls
        db.client_error = None
        db.start = replace(db.start, resumed=True, collection_run_id=db.current.run_id)
        db.daily_products.read.return_value = attempt
        db.daily_products.operation.reset_mock()
        if fault == "not_resumed":
            db.start = replace(db.start, resumed=False)
        elif fault == "no_checkpoint":
            db.start = replace(db.start, collection_run_id=None)
        elif fault == "dispatched":
            db.start = replace(
                db.start, attempt=attempt.dispatch("strategic_synthesis", db.clock)
            )
        elif fault == "parent":
            db.daily_products.read.return_value = None
        elif fault == "plan":
            db.strategy.competition_plan.return_value = None
        elif fault == "payload":
            db.payload = b"{}"
        elif fault == "binding":
            db.request = db.request.model_copy(
                update={"as_of": db.request.as_of + timedelta(seconds=1)}
            )
            # Also check the owner layer when a repository returns the old
            # receipt instead of rejecting a changed binding itself.
            db.strategy.collection_command.side_effect = None
            db.strategy.collection_command.return_value = checkpoint
        elif fault == "expired":
            db.clock = db.authority.plan.model_plan.expires_at
        elif fault == "original":
            assert attempt.original is not None
            db.start = replace(
                db.start,
                attempt=attempt.model_copy(
                    update={
                        "original": attempt.original.model_copy(
                            update={"content_sha256": "f" * 64}
                        )
                    }
                ),
            )
            db.daily_products.read.return_value = db.start.attempt
        if fault == "none":
            await db.run()
            assert db.model is not None and db.model.state == "completed"
            assert len(db.transport.requests) == 2
            calls = db.daily_products.operation.call_args_list
            assert calls[0].args == (db.product, "strategy", checkpoint.run_id)
            assert calls[0].kwargs == {"bind": False}
            # Later accounting checks the existing binding again, without
            # creating another operation or changing its product identity.
            assert all(c.args[1:] == ("strategy", checkpoint.run_id) for c in calls)
            assert all(not c.kwargs.get("bind", False) for c in calls)
            assert db.payload == payload and db.current == checkpoint
        else:
            with pytest.raises((ResearchCostUnavailable, ValueError)):
                await db.run()
            assert db.model is None and not db.transport.requests
        assert db.profiles.called == source_calls and db.history_calls == history_calls
        db.daily_products.reserve.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("prior", [None, UUID(int=787)])
def test_one_product_collects_then_models_and_cannot_repeat_dispatch(
    prior: UUID | None,
) -> None:
    async def run() -> None:
        db = ProductOwner()
        with authorization_scope(db.proof), product_execution_scope(db.product):
            result = await db.service.execute(
                db.start,
                db.current.report_id,
                db.request,
                client_factory=db.client,
                prior=prior,
            )
        reserve = next(
            call
            for call in db.strategy.command.call_args_list
            if call.args[2] == "reserve"
        )
        assert reserve.kwargs["prior"] == prior
        assert result is not None and db.model is not None
        assert db.model.state == "completed" and db.saved_bytes is not None
        assert len(db.transport.requests) == 2 and db.history_calls == 1
        assert db.client_threads == db.close_threads
        assert len(db.client_threads) == 1
        assert db.client_threads[0] != threading.get_ident()
        assert db.model.synthesis_spent == db.model.review_spent == 440
        db.daily_products.finish.assert_not_called()
        db.daily_products.reserve.assert_not_called()
        db.queue.acquire.assert_called_once()
        calls = list(db.profiles.called)
        with pytest.raises(ResearchCostUnavailable):
            await db.run()
        assert db.profiles.called == calls and db.history_calls == 1
        assert len(db.transport.requests) == 2 and len(db.client_threads) == 1

    asyncio.run(run())


@pytest.mark.parametrize(
    "condition", ["replay", "revision", "model", "budget", "expiry", "proof"]
)
def test_stale_admission_does_not_enter_sources_or_models(condition: str) -> None:
    async def run() -> None:
        db = ProductOwner()
        if condition == "replay":
            db.start = replace(db.start, replayed=True)
        elif condition == "revision":
            db.strategy.competition_plan.return_value = db.authority.model_copy(
                update={"revision": 4}
            )
        elif condition == "model":
            db.strategy.plan.return_value = None
        elif condition == "budget":
            db.start = replace(
                db.start,
                attempt=db.start.attempt.model_copy(update={"execution_budget": None}),
            )
        elif condition == "expiry":
            db.clock = db.start.attempt.expires_at
        else:
            db.proof = replace(db.proof, deadline=db.clock - timedelta(seconds=1))
        with pytest.raises(ResearchCostUnavailable):
            await db.run()
        assert not db.profiles.called and not db.transport.requests
        assert db.history_calls == 0 and not db.client_threads and not db.close_threads
        db.queue.acquire.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("unknown", [False, True])
def test_binding_failure_never_enters_collection(unknown: bool) -> None:
    async def run() -> None:
        db = ProductOwner()
        if unknown:
            db.before_commit = lambda: setattr(db, "fail_commit", True)
        else:
            db.bind_error = ResearchCostUnavailable()
        with pytest.raises(
            ResearchCostUncertain if unknown else ResearchCostUnavailable
        ):
            await db.run()
        assert not db.profiles.called and not db.transport.requests
        assert not db.client_threads
        db.strategy.register_collection.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("where", ["client", "reserve", "complete"])
def test_model_failure_preserves_collection_and_closes_owned_client(where: str) -> None:
    async def run() -> None:
        db = ProductOwner()
        if where == "client":
            db.client_error = RuntimeError("Synthetic creation failure.")
        else:
            db.fail_action = where
            db.close_error = RuntimeError("Synthetic close failure.")
        with pytest.raises(
            RuntimeError if where == "client" else ResearchCostUncertain
        ):
            await db.run()
        assert db.current.state == "collected"
        assert db.history_calls == 1 and len(db.client_threads) == 1
        assert len(db.close_threads) == (0 if where == "client" else 1)
        if where == "complete":
            assert db.model is not None and db.model.state == "completed"
            assert db.saved_bytes is not None
        assert not any(action[0] == "fail" for action in db.model_actions)

    asyncio.run(run())


@pytest.mark.parametrize("unknown", [False, True])
def test_cancelled_binding_drains_commit_without_starting_sources(
    unknown: bool,
) -> None:
    async def run() -> None:
        db = ProductOwner()
        entered, release = threading.Event(), threading.Event()

        def before() -> None:
            entered.set()
            assert release.wait(5)
            db.fail_commit = unknown

        db.before_commit = before
        task = asyncio.create_task(db.run())
        while not entered.is_set():
            await asyncio.sleep(0.001)
            if task.done():
                await task
                raise AssertionError("Binding was not reached.")
        task.cancel()
        await asyncio.sleep(0)
        task.cancel()
        release.set()
        expected = ResearchCostUncertain if unknown else asyncio.CancelledError
        with pytest.raises(expected):
            await task
        assert not db.open and not db.profiles.called and not db.client_threads
        db.strategy.register_collection.assert_not_called()
        db.queue.acquire.assert_not_called()

    asyncio.run(run())


def test_cancellation_while_creating_client_waits_for_cleanup_without_dispatch() -> (
    None
):
    async def run() -> None:
        db = ProductOwner()
        entered, release = threading.Event(), threading.Event()
        original = db.client

        def create() -> OpenAIClient:
            entered.set()
            assert release.wait(5)
            return original()

        async def execute() -> None:
            with authorization_scope(db.proof), product_execution_scope(db.product):
                await db.service.execute(
                    db.start, db.current.report_id, db.request, client_factory=create
                )

        task = asyncio.create_task(execute())
        while not entered.is_set():
            await asyncio.sleep(0.001)
            if task.done():
                await task
                raise AssertionError("Client factory was not reached.")
        task.cancel()
        await asyncio.sleep(0)
        task.cancel()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert db.client_threads == db.close_threads and len(db.close_threads) == 1
        assert not db.transport.requests
        assert db.current.state == "collected" and not db.model
        db.queue.acquire.assert_not_called()

    asyncio.run(run())
