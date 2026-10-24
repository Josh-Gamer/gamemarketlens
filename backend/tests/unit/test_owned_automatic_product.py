"""Automatic product orchestration with real owners and synthetic IO/storage."""

from __future__ import annotations

import asyncio
import threading
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Literal, cast
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import DailyWindow, ProductAttempt
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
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
from game_market_intel.services.owned_competition_models import (
    CompletedCompetition,
    OwnedCompetitionModels,
)
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)

if TYPE_CHECKING:
    from test_owned_automatic_collection import AutomaticOwner
    from test_owned_competition_models import ModelOwner
else:
    from tests.unit.test_owned_automatic_collection import AutomaticOwner
    from tests.unit.test_owned_competition_models import ModelOwner


class AutomaticProductOwner(AutomaticOwner):
    """Separate transaction doubles reuse the existing source and model journals."""

    def __init__(
        self, *, owner: int = 1, sources: str = "both", translate: bool = False
    ) -> None:
        super().__init__(owner=owner, sources=sources, translate=translate)
        execution = self.execution
        self.start = ProductStart(
            ProductAttempt(
                owner_user_id=execution.owner_user_id,
                attempt_id=execution.attempt_id,
                request_sha256=execution.request_sha256,
                policy_version="synthetic-automatic-product",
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
        self.strategy.read_automatic_plan_bytes.return_value = (
            execution.model_dump_json().encode("utf-8")
        )
        parent = self.start.attempt
        for stage in ("extraction", "synthesis"):
            parent = parent.dispatch(stage, self.clock).settle(stage, 0, self.clock)
        self.daily_products.read.return_value = parent.bind_original(
            self.target.original_report_id, self.target.original_sha256, self.clock
        )
        self.daily_products.operation.side_effect = self.bind
        self.bound = False
        self.payload = b""
        self.model_db = ModelOwner()
        self.client_threads: list[int] = []
        self.close_threads: list[int] = []
        self.unknown_history = False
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
        self.service = OwnedCompetitionProduct(
            self.factory,
            executor,
            self.collection,
            OwnedCompetitionModels(
                self.model_db.factory,
                executor,
                self.model_db.queue,
                clock=lambda: self.clock,
            ),
            lambda *_: self.model_db.recorder,
            clock=lambda: self.clock,
            new_id=lambda: self.current.receipt.run_id,
        )

    def bind(self, context: Any, kind: str, run: UUID, **kwargs: Any) -> None:
        self.event("bind")
        assert (context, kind, run, kwargs) == (
            self.product,
            "strategy",
            self.current.receipt.run_id,
            {"bind": True},
        )
        if self.bound:
            raise ResearchCostUnavailable()

    def commit(self) -> None:
        binding = self.action_names()[-1] == "bind"
        try:
            super().commit()
        finally:
            # A lost acknowledgement may still leave a committed operation link.
            if binding and self.commits:
                self.bound = True

    def history(self, _: httpx.Request) -> httpx.Response:
        assert not self.open and self.bound
        self.history_calls += 1
        if self.unknown_history:
            raise httpx.ReadTimeout("Synthetic missing response.")
        return httpx.Response(200, json=[])

    def publish(
        self, expected: AutomaticCollectionRun, payload: bytes
    ) -> AutomaticCollectionRun:
        receipt = super().publish(expected, payload)
        self.payload = payload
        return receipt

    def client(self) -> OpenAIClient:
        assert (
            not self.open and self.bound and self.current.receipt.state == "collected"
        )
        assert self.scheduler.state.active == self.scheduler.state.waiting == 0
        db = self.model_db
        db.current = self.current.receipt
        db.proof, db.product, db.request = self.proof, self.product, self.request
        db.originals, db.payload = self.originals, self.payload
        db.operation = replace(self.operation, execution=db.recorder)
        db.clock = self.clock
        db.strategy.read_collection_bytes.side_effect = lambda *_: db.payload
        db.strategy.read_automatic_plan_bytes.return_value = (
            self.execution.model_dump_json().encode("utf-8")
        )
        db.strategy.read_automatic_phase.return_value = self.current
        db.strategy.command.side_effect = db.model_command
        db.strategy.plan.side_effect = AssertionError("No per-account model plan.")
        db.strategy.competition_plan.side_effect = AssertionError("No legacy catalog.")
        self.client_threads.append(threading.get_ident())
        setattr(db.transport, "close", self.close)
        return cast(OpenAIClient, db.transport)

    def close(self) -> None:
        assert not self.open and not self.model_db.open
        self.close_threads.append(threading.get_ident())

    async def run(self) -> CompletedCompetition:
        with authorization_scope(self.proof), product_execution_scope(self.product):
            result = await self.service.execute(
                self.start,
                self.target.original_report_id,
                self.request,
                client_factory=self.client,
            )
            assert isinstance(result, CompletedCompetition)
            return result

    def assert_no_dispatch(self) -> None:
        assert not self.open and not self.model_db.open
        assert not self.profiles.called and self.history_calls == 0
        assert not self.model_db.transport.requests and not self.client_threads
        self.strategy.register_automatic_target.assert_not_called()
        self.model_db.queue.acquire.assert_not_called()


@pytest.mark.parametrize("fault", [None, "missing", "hash", "phase", "not-resumed"])
def test_saved_collection_continues_models_without_recollecting(
    fault: str | None,
) -> None:
    async def run() -> None:
        db = AutomaticProductOwner()
        with authorization_scope(db.proof), product_execution_scope(db.product):
            operation, target = db.service._bind_automatic(
                db.start, db.target.original_report_id, db.request
            )
            collected = await db.collection.execute_automatic(
                operation, db.request, db.execution, target
            )
        before = (list(db.profiles.called), db.history_calls)
        db.start = replace(
            db.start,
            attempt=db.daily_products.read.return_value,
            resumed=fault != "not-resumed",
            collection_run_id=collected.receipt.run_id,
        )
        db.strategy.read_collection_bytes.return_value = db.payload
        if fault == "missing":
            db.strategy.read_collection_bytes.return_value = None
        elif fault == "hash":
            db.strategy.read_collection_bytes.return_value = b"changed saved data"
        elif fault == "phase":
            db.strategy.read_automatic_phase.return_value = replace(
                db.current, binding=db.target
            )
            db.strategy.read_automatic_phase.side_effect = None

        def reuse(context: Any, kind: str, run: UUID, **kwargs: Any) -> None:
            assert (context, kind, run, kwargs) == (
                db.product,
                "strategy",
                collected.receipt.run_id,
                {"bind": False},
            )
            db.event("reuse")

        db.daily_products.operation.side_effect = reuse
        if fault is None:
            result = await db.run()
            assert result.collection_receipt == collected.receipt
            assert len(db.model_db.transport.requests) == 2
        else:
            with pytest.raises(ResearchCostUnavailable):
                await db.run()
            assert not db.model_db.transport.requests
        assert before == (db.profiles.called, db.history_calls)
        assert db.strategy.register_automatic_target.call_count == 1
        db.daily_products.reserve_automatic.assert_not_called()
        db.daily_products.finish.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("owner", [1, 2, 100000])
@pytest.mark.parametrize("sources", ["both", "profiles", "history"])
@pytest.mark.parametrize("translate", [False, True])
def test_one_request_binds_collects_and_runs_models_without_account_catalogs(
    owner: int, sources: str, translate: bool
) -> None:
    async def run() -> None:
        db = AutomaticProductOwner(owner=owner, sources=sources, translate=translate)
        result = await db.run()
        assert result.model_receipt.state == "completed"
        assert result.model_receipt.plan == db.execution.model_plan
        assert result.collection_receipt == db.current.receipt
        assert db.model_db.saved_bytes == result.saved.model_dump_json().encode("utf-8")
        assert len(db.model_db.transport.requests) == 2
        assert db.model_db.daily_products.settle_bound.call_count == 2
        assert db.profiles.called == (
            [] if sources == "history" else [100, 101, 102, 103]
        )
        assert db.history_calls == int(sources != "profiles")
        assert db.action_names()[:3] == ["original", "bind", "original"]
        assert db.strategy.register_automatic_target.call_count == 1
        assert db.client_threads == db.close_threads
        assert len(db.client_threads) == 1
        assert db.client_threads[0] != threading.get_ident()
        assert all(t != threading.get_ident() for t in db.validations)
        for repository in (db, db.model_db):
            repository.strategy.plan.assert_not_called()
            repository.strategy.competition_plan.assert_not_called()
            repository.daily_products.reserve.assert_not_called()
            repository.daily_products.reserve_automatic.assert_not_called()
            repository.daily_products.finish.assert_not_called()
        before = (list(db.profiles.called), db.history_calls)
        with pytest.raises(ResearchCostUnavailable):
            await db.run()
        assert before == (db.profiles.called, db.history_calls)
        assert len(db.model_db.transport.requests) == 2

    asyncio.run(run())


@pytest.mark.parametrize("fault", ["none", "changed_journal", "started_strategy"])
def test_saved_original_continues_only_unused_strategy_with_original_budget(
    fault: str,
) -> None:
    async def run() -> None:
        db = AutomaticProductOwner()
        saved = db.daily_products.read.return_value
        assert isinstance(saved, ProductAttempt) and saved.original is not None
        db.start = replace(db.start, attempt=saved, resumed=True)
        if fault == "changed_journal":
            db.daily_products.read.return_value = saved.model_copy(
                update={"request_sha256": "c" * 64}
            )
        elif fault == "started_strategy":
            started = saved.dispatch("strategic_synthesis", db.clock)
            db.start = replace(db.start, attempt=started)
            db.daily_products.read.return_value = started
        if fault == "none":
            result = await db.run()
            assert result.model_receipt.state == "completed"
            assert len(db.model_db.transport.requests) == 2
            assert db.profiles.called == [100, 101, 102, 103]
            assert db.history_calls == 1
            assert db.start.attempt.created_at == db.execution.created_at
            assert db.start.attempt.expires_at == db.execution.deadline_at
            db.daily_products.reserve_automatic.assert_not_called()
            db.daily_products.reserve.assert_not_called()
        else:
            with pytest.raises(ResearchCostUnavailable):
                await db.run()
            db.assert_no_dispatch()
            assert not db.bound

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault",
    [
        "replay",
        "owner",
        "request",
        "stages",
        "budget",
        "closed",
        "model",
        "deadline",
        "session",
        "missing",
        "changed",
        "changed_between",
        "original_hash",
        "original_bytes",
        "limit",
        "future",
    ],
)
def test_invalid_or_changed_binding_stops_before_sources_and_models(fault: str) -> None:
    async def run() -> None:
        db = AutomaticProductOwner()
        if fault == "replay":
            db.start = replace(db.start, replayed=True)
        elif fault in {"owner", "request", "stages", "budget", "closed"}:
            updates: dict[str, dict[str, Any]] = {
                "owner": {"owner_user_id": UUID(int=99)},
                "request": {"request_sha256": "b" * 64},
                "stages": {"stages": db.start.attempt.stages[:2]},
                "budget": {"execution_budget": None},
                "closed": {"closed_at": db.clock},
            }
            db.start = replace(
                db.start, attempt=db.start.attempt.model_copy(update=updates[fault])
            )
        elif fault == "model":
            db.start = replace(db.start, strategy_plan=None)
        elif fault == "deadline":
            db.clock = db.execution.deadline_at
        elif fault == "session":
            db.proof = replace(db.proof, deadline=db.clock)
        elif fault in {"missing", "changed"}:
            db.strategy.read_automatic_plan_bytes.return_value = (
                None if fault == "missing" else b"{}"
            )
        elif fault == "changed_between":
            db.strategy.read_automatic_plan_bytes.side_effect = [
                db.execution.model_dump_json().encode("utf-8"),
                b"{}",
            ]
        elif fault == "original_hash":
            first = db.request.selections[0].model_copy(
                update={"original_sha256": "b" * 64}
            )
            db.request = db.request.model_copy(update={"selections": (first,)})
        elif fault == "original_bytes":
            db.originals[db.target.original_report_id] = b"changed original"
        elif fault == "limit":
            db.request = db.request.model_copy(update={"maximum_comparisons": 1})
        else:
            db.request = db.request.model_copy(
                update={"as_of": db.clock + timedelta(seconds=1)}
            )
        with pytest.raises((ValueError, ResearchCostUnavailable)):
            await db.run()
        db.assert_no_dispatch()
        assert db.commits == 0 and not db.bound

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["before", "after"])
def test_unknown_operation_commit_never_restarts_or_enters_collection(
    failure: Literal["before", "after"],
) -> None:
    async def run() -> None:
        db = AutomaticProductOwner()
        db.fail_commit = failure
        with pytest.raises(ResearchCostUncertain):
            await db.run()
        db.assert_no_dispatch()
        assert db.action_names().count("bind") == 1
        assert db.bound is (failure == "after")
        db.daily_products.finish.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("unknown", [False, True])
def test_repeated_cancellation_drains_binding_and_preserves_unknown_outcome(
    unknown: bool,
) -> None:
    async def run() -> None:
        db = AutomaticProductOwner()
        loop = asyncio.get_running_loop()
        entered, release = asyncio.Event(), threading.Event()

        def hold() -> None:
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(5), "Synthetic commit was not released."
            db.fail_commit = "after" if unknown else None

        db.before_commit = hold
        task = asyncio.create_task(db.run())
        try:
            await asyncio.wait_for(entered.wait(), 5)
            for _ in range(2):
                task.cancel()
                await asyncio.sleep(0)
                assert db.open and not task.done()
        finally:
            release.set()
        with pytest.raises(
            ResearchCostUncertain if unknown else asyncio.CancelledError
        ):
            await task
        db.assert_no_dispatch()
        assert db.bound and db.action_names().count("bind") == 1
        db.daily_products.finish.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("receipt_lost", [False, True])
def test_source_timeout_continues_only_with_confirmed_accounting(
    receipt_lost: bool,
) -> None:
    async def run() -> None:
        db = AutomaticProductOwner()
        db.unknown_history = True

        def lose_timeout_receipt() -> None:
            if receipt_lost and db.action_names()[-1] == "source_timeout":
                db.fail_commit = "before"

        db.before_commit = lose_timeout_receipt
        if receipt_lost:
            with pytest.raises(ResearchCostUncertain):
                await db.run()
            assert db.current.receipt.state == "uncertain"
            assert not db.client_threads and not db.model_db.transport.requests
        else:
            result = await db.run()
            assert result.model_receipt.state == "completed"
            assert result.collection_receipt == db.current.receipt
            assert db.current.receipt.state == "collected"
            assert db.model_db.saved_bytes == result.saved.model_dump_json().encode()
            assert len(db.model_db.transport.requests) == 2
            assert db.model_db.daily_products.settle_bound.call_count == 2
        row = db.current.receipt.collection_receipts[-1]
        assert row.state == ("dispatched" if receipt_lost else "transport_timeout")
        assert row.spent_usd_nano == (None if receipt_lost else 0)
        assert row.observation is None
        assert db.bound and db.history_calls == 1
        assert db.profiles.called == [100, 101, 102, 103]
        assert db.action_names().count("source_timeout") == 1
        assert not db.open and not db.model_db.open
        db.daily_products.finish.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("action", ["reserve", "dispatch", "settle", "complete"])
def test_unknown_model_commit_keeps_collection_and_does_not_retry(action: str) -> None:
    async def run() -> None:
        db = AutomaticProductOwner()
        db.model_db.fail_action = action
        with pytest.raises(ResearchCostUncertain):
            await db.run()
        assert db.current.receipt.state == "collected"
        assert (
            len(db.model_db.transport.requests)
            == {
                "reserve": 0,
                "dispatch": 0,
                "settle": 1,
                "complete": 2,
            }[action]
        )
        assert db.client_threads == db.close_threads
        assert "fail" not in [row[0] for row in db.model_db.model_actions]
        db.model_db.daily_products.finish.assert_not_called()

    asyncio.run(run())
