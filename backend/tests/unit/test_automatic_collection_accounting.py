"""Owned worker/commit boundaries with synthetic state; not SQL acceptance."""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Literal, cast
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import completing_only
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.competition_receipt import collection_unresolved
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_execution import ModelExecutionRecorder
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.automatic_collection_accounting import (
    AutomaticCollectionAccounting,
)
from game_market_intel.services.owned_strategy import StrategyUnitOfWork
from game_market_intel.storage.postgresql.automatic_candidates import (
    AutomaticCollectionPhase,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository

if TYPE_CHECKING:
    from test_automatic_candidates import prepared
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_candidates import prepared
    from tests.unit.test_strategy_core import NOW


class Transactions:
    """Commit alone updates durable phase; all methods assert closed ownership."""

    def __init__(self) -> None:
        execution, target, prior, source, result = prepared()
        self.execution, self.target, self.source = execution, target, source
        self.current = AutomaticCollectionPhase(target, prior)
        self.expected = AutomaticCollectionPhase(
            type(target).model_validate_json(json.dumps(result["binding"])),
            AutomaticCollectionRun.model_validate_json(json.dumps(result["receipt"])),
        )
        self.pending = self.current
        self.proof = BusinessSessionAuthorization(
            prior.owner_user_id, UUID(int=902), b"x" * 32, NOW + timedelta(hours=1)
        )
        self.operation = ResearchCostOperation(
            prior.run_id,
            prior.owner_user_id,
            prior.plan.model_plan.cost,
            authorization=self.proof,
            execution=Mock(spec=ModelExecutionRecorder),
            product=ProductExecutionContext(
                execution.owner_user_id, execution.attempt_id, execution.request_sha256
            ),
        )
        self.open = False
        self.allowed = True
        self.fail_commit: Literal["before", "after"] | None = None
        self.before_commit: Callable[[], None] = lambda: None
        self.events: list[tuple[str, bool, int]] = []
        self.commits = 0
        self.rollbacks = 0
        self.daily_products = Mock()
        self.strategy = Mock(spec=PostgresqlStrategyRepository)
        self.strategy.read_automatic_phase.side_effect = self.read
        self.strategy.append_automatic_phase.side_effect = self.append
        self.strategy.collection_command.side_effect = self.command

    def event(self, label: str) -> None:
        assert self.open
        self.events.append((label, completing_only(), threading.get_ident()))

    def factory(self, owner: UUID) -> StrategyUnitOfWork:
        assert owner == self.execution.owner_user_id
        assert current_authorization() == self.proof
        return cast(StrategyUnitOfWork, self)

    def __enter__(self) -> Transactions:
        assert not self.open
        self.open = True
        self.pending = self.current
        return self

    def __exit__(self, *args: object) -> Literal[False]:
        self.open = False
        return False

    def commit(self) -> None:
        self.event("commit")
        self.before_commit()
        failure, self.fail_commit = self.fail_commit, None
        if failure == "before":
            raise RuntimeError("Synthetic commit rejection.")
        self.current = self.pending
        self.commits += 1
        if failure == "after":
            raise RuntimeError("Synthetic lost acknowledgement.")

    def rollback(self) -> None:
        self.event("rollback")
        self.rollbacks += 1

    def read(self, execution: Any, target: Any, run: UUID) -> AutomaticCollectionPhase:
        self.event("read")
        assert (execution, target, run) == (
            self.execution,
            self.target,
            self.current.receipt.run_id,
        )
        return self.current

    def append(
        self, execution: Any, target: Any, prior: Any, source: Any, **kwargs: Any
    ) -> AutomaticCollectionPhase:
        self.event("append")
        assert not completing_only()
        assert (execution, target, prior, source, kwargs["now"]) == (
            self.execution,
            self.target,
            self.current.receipt,
            self.source,
            NOW,
        )
        self.pending = self.expected
        return self.pending

    def command(
        self, report: str, run: UUID, action: str, **kwargs: Any
    ) -> AutomaticCollectionRun:
        self.event(action)
        prior = self.current.receipt
        assert (report, run, kwargs["binding"], kwargs["plan"]) == (
            prior.report_id,
            prior.run_id,
            prior.binding_sha256,
            prior.plan,
        )
        if action == "inspect":
            return prior
        if action == "source_dispatch":
            rows = tuple(
                row.advance("dispatched") if row.call == kwargs["call"] else row
                for row in prior.collection_receipts
            )
            updated = prior.model_copy(update=dict(collection_receipts=rows))
        else:
            assert action in {"fail", "expire"}
            rows = tuple(
                row.advance("released") if row.state == "reserved" else row
                for row in prior.collection_receipts
            )
            updated = prior.model_copy(
                update=dict(
                    collection_receipts=rows,
                    state="uncertain" if collection_unresolved(rows) else "failed",
                    closed_at=prior.closed_at or NOW,
                )
            )
        checked = AutomaticCollectionRun.model_validate_json(updated.model_dump_json())
        self.pending = replace(self.current, receipt=checked)
        return checked

    def check(self) -> None:
        if not self.allowed:
            raise ResearchCostUnavailable()

    def adapter(self) -> AutomaticCollectionAccounting:
        return AutomaticCollectionAccounting(
            self.factory,
            BffWorkerExecutor(),
            self.execution,
            self.target,
            self.current.receipt,
            self.operation,
            check=self.check,
            clock=lambda: NOW,
        )


def test_commit_precedes_candidate_dispatch_and_preserves_original_budget() -> None:
    async def run() -> None:
        db = Transactions()
        initial = db.current.receipt
        adapter = db.adapter()
        candidate = db.expected.receipt.plan.calls[4]
        with pytest.raises(ResearchCostUnavailable):
            adapter.require_dispatch(candidate)
        plan = await adapter.freeze(db.source)
        assert plan == db.expected.receipt.plan and not db.open and db.commits == 1
        assert db.current.receipt.deadline_at == initial.deadline_at
        assert db.current.receipt.automatic_budget == initial.automatic_budget
        assert all(
            row in db.current.receipt.collection_receipts
            for row in initial.collection_receipts
        )
        await adapter.transition(candidate, "dispatched")
        closed = await adapter.close()
        assert closed.state == "uncertain"
        assert closed.collection_receipts[4].state == "dispatched"
        assert closed.collection_receipts[4].spent_usd_nano is None
        assert db.events.index(next(e for e in db.events if e[0] == "commit")) < (
            db.events.index(next(e for e in db.events if e[0] == "source_dispatch"))
        )
        assert all(e[2] != threading.get_ident() for e in db.events)
        assert current_authorization() is None and not completing_only()
        with pytest.raises(ResearchCostUnavailable):
            await adapter.freeze(db.source)
        assert db.strategy.append_automatic_phase.call_count == 1

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["before", "after"])
def test_unknown_commit_reconciles_for_closure_without_repeating_append(
    failure: Literal["before", "after"],
) -> None:
    async def run() -> None:
        db = Transactions()
        adapter = db.adapter()
        db.fail_commit = failure
        with pytest.raises(ResearchCostUncertain):
            await adapter.freeze(db.source)
        with pytest.raises(ResearchCostUnavailable):
            adapter.require_dispatch(db.expected.receipt.plan.calls[4])
        closed = await adapter.close()
        assert closed.state == "failed" and not db.open
        expected = db.target if failure == "before" else db.expected.binding
        assert closed.binding_sha256 == expected.sha256
        assert closed.deadline_at == db.expected.receipt.deadline_at
        assert db.strategy.append_automatic_phase.call_count == 1
        assert ("read", True) in [e[:2] for e in db.events]
        assert not any(e[0] == "source_dispatch" for e in db.events)

    asyncio.run(run())


def test_cancellation_drains_commit_then_closes_the_saved_phase() -> None:
    async def run() -> None:
        db = Transactions()
        adapter = db.adapter()
        entered, release = threading.Event(), threading.Event()

        def wait() -> None:
            entered.set()
            assert release.wait(3)

        db.before_commit = wait
        task = asyncio.create_task(adapter.freeze(db.source))
        try:
            for _ in range(100):
                if entered.is_set():
                    break
                await asyncio.sleep(0.01)
            assert entered.is_set()
            task.cancel()
            await asyncio.sleep(0)
            task.cancel()
            assert not task.done() and db.open
            with pytest.raises(ResearchCostUnavailable):
                adapter.require_dispatch(db.expected.receipt.plan.calls[4])
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not db.open and db.current.binding.phase == "candidates"
        db.before_commit = lambda: None
        closed = await adapter.close()
        assert closed.state == "failed"
        assert closed.binding_sha256 == db.expected.binding.sha256
        assert not any(e[0] == "source_dispatch" for e in db.events)

    asyncio.run(run())


def test_failed_reconciliation_preserves_unknown_state_and_refuses_dispatch() -> None:
    async def run() -> None:
        db = Transactions()
        adapter = db.adapter()
        db.fail_commit = "after"
        with pytest.raises(ResearchCostUncertain):
            await adapter.freeze(db.source)
        committed = db.current
        db.strategy.read_automatic_phase.side_effect = RuntimeError("Unavailable read.")
        with pytest.raises(ResearchCostUncertain):
            await adapter.close()
        assert db.current == committed and not db.open
        with pytest.raises(ResearchCostUnavailable):
            adapter.require_dispatch(db.expected.receipt.plan.calls[4])
        assert not any(e[0] == "fail" for e in db.events)

    asyncio.run(run())


@pytest.mark.parametrize("change", ["owner", "attempt", "request", "run", "session"])
def test_mismatched_execution_context_stops_before_opening_a_transaction(
    change: str,
) -> None:
    db = Transactions()
    operation = db.operation
    assert operation.product is not None
    if change in {"owner", "attempt", "request"}:
        product = operation.product
        operation = replace(
            operation,
            owner=UUID(int=99) if change == "owner" else operation.owner,
            product=ProductExecutionContext(
                UUID(int=99) if change == "owner" else product.owner_user_id,
                UUID(int=99) if change == "attempt" else product.attempt_id,
                "b" * 64 if change == "request" else product.request_sha256,
            ),
        )
    elif change == "run":
        operation = replace(operation, operation_id=UUID(int=99))
    else:
        operation = replace(
            operation, authorization=replace(db.proof, owner=UUID(int=99))
        )
    db.operation = operation
    with pytest.raises(ResearchCostUnavailable):
        db.adapter()
    assert db.events == [] and not db.open


def test_revoked_dispatch_check_after_commit_still_allows_only_closure() -> None:
    async def run() -> None:
        db = Transactions()
        adapter = db.adapter()
        db.before_commit = lambda: setattr(db, "allowed", False)
        with pytest.raises(ResearchCostUnavailable):
            await adapter.freeze(db.source)
        assert db.current.binding.phase == "candidates"
        with pytest.raises(ResearchCostUnavailable):
            adapter.require_dispatch(db.expected.receipt.plan.calls[4])
        assert (await adapter.close()).state == "failed"
        assert db.strategy.append_automatic_phase.call_count == 1

    asyncio.run(run())


def test_changed_phase_acknowledgement_rolls_back_without_adopting_candidates() -> None:
    async def run() -> None:
        db = Transactions()
        adapter = db.adapter()
        before = db.current
        db.strategy.append_automatic_phase.side_effect = None
        db.strategy.append_automatic_phase.return_value = replace(
            db.expected,
            receipt=db.expected.receipt.model_copy(update=dict(run_id=UUID(int=999))),
        )
        with pytest.raises(ResearchCostUncertain):
            await adapter.freeze(db.source)
        assert db.current == before and db.commits == 0
        assert (await adapter.close()).binding_sha256 == db.target.sha256

    asyncio.run(run())
