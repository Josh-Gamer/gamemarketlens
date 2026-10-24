"""Automatic owner lifecycle with real workers and synthetic source transports."""

from __future__ import annotations

import asyncio
import hashlib
import threading
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Literal, cast
from unittest.mock import Mock, patch
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation_scope import completing_only
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_strategy_inputs import (
    AutomaticCollectionInput,
    prepare_target,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.services.owned_competition_collection import (
    CollectedCompetition,
    OwnedCompetitionCollection,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.storage.postgresql.automatic_candidates import (
    AutomaticCollectionPhase,
)
from tools.verification.strategy_fixtures import originals, request_for

if TYPE_CHECKING:
    from test_automatic_collection_flow import CollectionTransactions
    from test_automatic_research_planning import compile, policy, target
    from test_competition_collection import ProfileFixture
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_collection_flow import CollectionTransactions
    from tests.unit.test_automatic_research_planning import compile, policy, target
    from tests.unit.test_competition_collection import ProfileFixture
    from tests.unit.test_strategy_core import NOW


class AutomaticOwner(CollectionTransactions):
    def __init__(
        self, *, owner: int = 1, sources: str = "both", translate: bool = False
    ) -> None:
        super().__init__(lost_append=False)
        shared = policy()
        if sources == "history":
            shared = policy(profile_permission=None, maximum_comparisons=0)
        elif sources == "profiles":
            shared = policy(history_permission=None)
        self.execution = compile(shared, owner=owner, translate=translate)
        self.target = target(self.execution)
        assert self.target.plan is not None
        receipt = AutomaticCollectionRun.model_validate_json(
            self.current.receipt.model_copy(
                update=dict(
                    owner_user_id=self.execution.owner_user_id,
                    binding_sha256=self.target.sha256,
                    plan=self.target.plan,
                    automatic_budget=self.execution.budget,
                    deadline_at=NOW
                    + timedelta(seconds=self.execution.budget.collection_seconds),
                    collection_receipts=tuple(
                        CollectionReceipt(call=c) for c in self.target.plan.calls
                    ),
                )
            ).model_dump_json()
        )
        self.current = AutomaticCollectionPhase(self.target, receipt)
        self.pending = self.current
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
        self.originals = {self.target.original_report_id: originals(NOW)[0]}
        self.request = CompetitionRequest.model_validate(
            {
                **request_for(tuple(self.originals.values()), NOW).model_dump(),
                "maximum_comparisons": shared.maximum_comparisons,
                "history_days": shared.history_days,
            }
        )
        self.clock = NOW
        self.profiles, self.scheduler = ProfileFixture(), SourceScheduler()
        self.history_calls = 0
        self.automatic_reports = Mock()
        self.validations: list[int] = []
        self.strategy.register_automatic_target.side_effect = self.register
        self.strategy.publish_collection.side_effect = self.publish
        self.strategy.plan.side_effect = AssertionError("No per-owner plan lookup.")
        self.strategy.competition_plan.side_effect = AssertionError(
            "No per-owner competition lookup."
        )
        self.automatic_reports.read_active_snapshot.side_effect = self.snapshot

    def snapshot(self, report: str) -> Mock:
        self.event("original")
        value = Mock()

        def validate() -> Mock:
            assert not self.open
            self.validations.append(threading.get_ident())
            return Mock(report_json_bytes=self.originals[report])

        value.validate.side_effect = validate
        return value

    def register(self, prepared: AutomaticCollectionInput, run: UUID) -> Any:
        self.event("register")
        assert not completing_only()
        assert (
            prepared.execution,
            prepared.target,
            prepared.original_bytes,
            run,
        ) == (
            self.execution,
            self.target,
            self.originals[self.target.original_report_id],
            self.current.receipt.run_id,
        )
        return self.current.receipt

    def publish(
        self, expected: AutomaticCollectionRun, payload: bytes
    ) -> AutomaticCollectionRun:
        self.event("publish")
        assert not completing_only() and expected == self.current.receipt
        assert self.current.binding.phase == "candidates"
        updated = AutomaticCollectionRun.model_validate_json(
            expected.model_copy(
                update=dict(
                    state="collected",
                    bundle_sha256=hashlib.sha256(payload).hexdigest(),
                    closed_at=self.clock,
                    updated_at=self.clock,
                )
            ).model_dump_json()
        )
        self.pending = replace(self.current, receipt=updated)
        return updated

    async def execute(self, *, unknown_history: bool = False) -> CollectedCompetition:
        def handle(_: httpx.Request) -> httpx.Response:
            assert not self.open
            self.history_calls += 1
            if unknown_history:
                raise httpx.ReadTimeout("Synthetic missing history response.")
            return httpx.Response(200, json=[])

        source = CompetitiveHistorySource(
            SecretStr("synthetic-history"),
            transport=httpx.MockTransport(handle),
            utc_clock=lambda: self.clock,
        )
        service = OwnedCompetitionCollection(
            self.factory,
            BffWorkerExecutor(),
            SourceAcquisitionGate(scheduler=self.scheduler),
            profiles=self.profiles,
            history=source,
            clock=lambda: self.clock,
        )
        with authorization_scope(self.proof), product_execution_scope(self.product):
            return await service.execute_automatic(
                self.operation, self.request, self.execution, self.target
            )

    def action_names(self) -> list[str]:
        return [
            name for name, _, _ in self.events if name not in {"commit", "rollback"}
        ]


@pytest.mark.parametrize("owner", [1, 2, 100000])
@pytest.mark.parametrize("sources", ["both", "profiles", "history"])
@pytest.mark.parametrize("translate", [False, True])
def test_owner_flow_reads_registers_collects_and_publishes_once(
    owner: int, sources: str, translate: bool
) -> None:
    async def run() -> None:
        db = AutomaticOwner(owner=owner, sources=sources, translate=translate)
        initial = db.current.receipt
        loop_thread = threading.get_ident()
        result = await db.execute()
        assert result.receipt == db.current.receipt
        assert result.receipt.state == "collected"
        assert result.receipt.bundle_sha256 == result.bundle.sha256
        assert result.receipt.automatic_budget == initial.automatic_budget
        assert result.receipt.deadline_at == initial.deadline_at
        assert db.action_names()[0:2] == ["original", "register"]
        assert db.action_names()[-1] == "publish"
        assert db.strategy.register_automatic_target.call_count == 1
        assert db.strategy.publish_collection.call_count == 1
        assert db.profiles.called == (
            [] if sources == "history" else [100, 101, 102, 103]
        )
        assert db.history_calls == int(sources != "profiles")
        assert db.strategy.append_automatic_phase.call_count == 1
        assert all(t != loop_thread for t in db.validations)
        assert all(t != loop_thread for _, _, t in db.events)
        assert (
            not db.open and db.scheduler.state.active == db.scheduler.state.waiting == 0
        )
        db.strategy.plan.assert_not_called()
        db.strategy.competition_plan.assert_not_called()
        db.strategy.command.assert_not_called()
        db.daily_products.reserve.assert_not_called()
        db.daily_products.finish.assert_not_called()
        assert cast(Mock, db.operation.execution).mock_calls == []

    asyncio.run(run())


@pytest.mark.parametrize("invalid", [False, True])
def test_registration_prepares_before_transaction_and_dispatch(invalid: bool) -> None:
    async def run() -> None:
        db = AutomaticOwner()
        loop_thread = threading.get_ident()
        preparations: list[int] = []

        def prepare(*args: Any) -> AutomaticCollectionInput:
            assert not db.open
            preparations.append(threading.get_ident())
            if invalid:
                raise ResearchCostUnavailable()
            return prepare_target(*args)

        with patch(
            "game_market_intel.services.owned_competition_collection.prepare_target",
            side_effect=prepare,
        ):
            if invalid:
                with pytest.raises(ResearchCostUnavailable):
                    await db.execute()
                db.strategy.register_automatic_target.assert_not_called()
                db.strategy.publish_collection.assert_not_called()
                assert db.profiles.called == [] and db.history_calls == 0
                assert db.action_names() == ["original"]
            else:
                assert (await db.execute()).receipt.state == "collected"
        assert len(preparations) == 1 and preparations[0] != loop_thread
        assert not db.open

    asyncio.run(run())


@pytest.mark.parametrize("where", ["register", "publish"])
@pytest.mark.parametrize("failure", ["before", "after"])
def test_unknown_commit_never_restarts_collection_or_refunds(
    where: str, failure: Literal["before", "after"]
) -> None:
    async def run() -> None:
        db = AutomaticOwner()

        def fail() -> None:
            if db.action_names()[-1] == where:
                db.fail_commit = failure

        db.before_commit = fail
        with pytest.raises(ResearchCostUncertain):
            await db.execute()
        assert db.action_names().count(where) == 1
        assert not set(db.action_names()) & {"fail", "expire"}
        assert not db.open and db.scheduler.state.active == 0
        if where == "register":
            assert db.profiles.called == [] and db.history_calls == 0
        else:
            assert db.current.receipt.state == (
                "collected" if failure == "after" else "collecting"
            )

    asyncio.run(run())


@pytest.mark.parametrize("where", ["register", "append", "publish"])
def test_repeated_cancellation_drains_exact_registration_or_publication(
    where: str,
) -> None:
    async def run() -> None:
        db = AutomaticOwner(sources="history" if where == "append" else "both")
        loop = asyncio.get_running_loop()
        entered, release = asyncio.Event(), threading.Event()

        def hold() -> None:
            if db.action_names()[-1] == where:
                loop.call_soon_threadsafe(entered.set)
                assert release.wait(5), "Synthetic commit was not released."

        db.before_commit = hold
        task = asyncio.create_task(db.execute())
        try:
            await asyncio.wait_for(entered.wait(), 5)
            for _ in range(2):
                task.cancel()
                await asyncio.sleep(0)
                assert db.open and not task.done()
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert db.action_names().count(where) == 1
        assert (
            not db.open and db.scheduler.state.active == db.scheduler.state.waiting == 0
        )
        if where != "publish":
            assert db.current.receipt.state == "failed"
            assert db.action_names().count("fail") == 1
            assert db.profiles.called == [] and db.history_calls == 0
        else:
            assert db.current.receipt.state == "collected"
            assert "fail" not in db.action_names()

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["before", "after"])
def test_unknown_empty_phase_commit_stops_before_history_dispatch(
    failure: Literal["before", "after"],
) -> None:
    async def run() -> None:
        db = AutomaticOwner(sources="history")

        def fail() -> None:
            if db.action_names()[-1] == "append":
                db.fail_commit = failure

        db.before_commit = fail
        with pytest.raises(ResearchCostUncertain):
            await db.execute()
        assert db.action_names().count("append") == 1
        assert db.current.binding.phase == (
            "candidates" if failure == "after" else "target"
        )
        assert db.history_calls == 0 and db.profiles.called == []
        assert db.current.receipt.state == "failed"
        assert all(
            r.state == "released" for r in db.current.receipt.collection_receipts
        )
        db.strategy.publish_collection.assert_not_called()
        assert not db.open and db.scheduler.state.active == 0

    asyncio.run(run())


def test_elapsed_registration_closes_without_starting_a_new_source_budget() -> None:
    async def run() -> None:
        db = AutomaticOwner()

        def advance() -> None:
            if db.action_names()[-1] == "register":
                db.clock = db.current.receipt.deadline_at - timedelta(seconds=30)

        db.before_commit = advance
        with pytest.raises(ResearchCostUnavailable):
            await db.execute()
        assert db.current.receipt.state == "failed"
        assert db.profiles.called == [] and db.history_calls == 0
        assert db.action_names().count("fail") == 1

    asyncio.run(run())


def test_included_history_timeout_keeps_automatic_publication() -> None:
    async def run() -> None:
        db = AutomaticOwner()
        result = await db.execute(unknown_history=True)
        assert db.current.receipt.state == "collected"
        history = db.current.receipt.collection_receipts[-1]
        assert history.call.stage == "history" and history.state == "transport_timeout"
        assert history.spent_usd_nano == 0 and history.observation is None
        assert result.bundle.histories == () and result.bundle.evidence
        assert db.history_calls == 1
        db.strategy.publish_collection.assert_called_once()
        assert db.scheduler.state.active == db.scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize(
    "changed", ["original", "partial_dispatch", "rejected_publish"]
)
def test_changed_or_used_authority_is_not_silently_replayed(changed: str) -> None:
    async def run() -> None:
        db = AutomaticOwner()
        if changed == "original":
            db.originals[db.target.original_report_id] = b"changed"
        elif changed == "partial_dispatch":
            rows = db.current.receipt.collection_receipts
            db.current = replace(
                db.current,
                receipt=db.current.receipt.model_copy(
                    update=dict(
                        collection_receipts=(rows[0].advance("dispatched"), *rows[1:])
                    )
                ),
            )
        else:
            db.strategy.publish_collection.side_effect = ResearchCostUnavailable()
        with pytest.raises((ValueError, ResearchCostUnavailable)):
            await db.execute()
        if changed == "rejected_publish":
            assert db.current.receipt.state == "failed"
            assert db.action_names().count("fail") == 1
            assert all(
                r.state in {"settled", "released"}
                for r in db.current.receipt.collection_receipts
            )
        else:
            assert db.commits == 0 and db.profiles.called == []
            assert "fail" not in db.action_names()
        assert not db.open and db.scheduler.state.active == 0

    asyncio.run(run())


@pytest.mark.parametrize(
    "change", ["request", "owner", "attempt", "limit", "original_hash", "session"]
)
def test_invalid_product_binding_or_session_prevents_any_source_work(
    change: str,
) -> None:
    async def run() -> None:
        db = AutomaticOwner()
        if change in {"request", "owner", "attempt"}:
            db.product = ProductExecutionContext(
                UUID(int=99) if change == "owner" else db.product.owner_user_id,
                UUID(int=99) if change == "attempt" else db.product.attempt_id,
                "b" * 64 if change == "request" else db.product.request_sha256,
            )
            if change == "owner":
                db.proof = replace(db.proof, owner=db.product.owner_user_id)
            db.operation = replace(
                db.operation,
                owner=db.product.owner_user_id,
                authorization=db.proof,
                product=db.product,
            )
        elif change == "limit":
            db.request = db.request.model_copy(update=dict(maximum_comparisons=1))
        elif change == "original_hash":
            selection = db.request.selections[0].model_copy(
                update=dict(original_sha256="b" * 64)
            )
            db.request = db.request.model_copy(update=dict(selections=(selection,)))
        else:
            db.proof = replace(db.proof, deadline=NOW)
            db.operation = replace(db.operation, authorization=db.proof)
        with pytest.raises((ValueError, ResearchCostUnavailable)):
            await db.execute()
        db.automatic_reports.read_active_snapshot.assert_not_called()
        assert not db.events and db.commits == 0 and db.profiles.called == []

    asyncio.run(run())
