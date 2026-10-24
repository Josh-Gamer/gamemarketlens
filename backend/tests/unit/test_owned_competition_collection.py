"""One source graph, with real worker/scheduler/accounting and synthetic storage."""

from __future__ import annotations

import asyncio
import threading
from contextlib import nullcontext
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation_scope import completing_only
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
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
from tools.verification.strategy_fixtures import request_for

if TYPE_CHECKING:
    from test_competition_collection import ProfileFixture
    from test_competition_publication import Publications
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_collection import ProfileFixture
    from tests.unit.test_competition_publication import Publications
    from tests.unit.test_strategy_core import NOW


class CollectionOwner(Publications):
    def __init__(self) -> None:
        super().__init__()
        self.current = self.current.model_copy(
            update={
                "collection_receipts": tuple(
                    CollectionReceipt(call=call) for call in self.current.plan.calls
                )
            }
        )
        self.pending = self.current
        self.product = ProductExecutionContext(
            self.operation.owner, UUID(int=880), "a" * 64
        )
        self.operation = replace(self.operation, product=self.product, execution=Mock())
        self.request = CompetitionRequest.model_validate(
            request_for(tuple(self.originals.values()), NOW).model_dump()
        )
        self.clock = NOW
        self.profiles = ProfileFixture()
        self.scheduler = SourceScheduler()
        self.automatic_reports = Mock()
        self.validations: list[int] = []

        def snapshot(report: str) -> Mock:
            assert self.open
            value = Mock()

            def validate() -> Mock:
                assert not self.open
                self.validations.append(threading.get_ident())
                return Mock(report_json_bytes=self.originals[report])

            value.validate.side_effect = validate
            return value

        self.automatic_reports.read_active_snapshot.side_effect = snapshot
        self.strategy.register_collection.side_effect = self.register

    def register(
        self,
        report: str,
        run: UUID,
        product: ProductExecutionContext,
        **kwargs: Any,
    ) -> CompetitionCollectionRun:
        assert self.open and not completing_only()
        assert (report, run, product) == (
            self.current.report_id,
            self.current.run_id,
            self.product,
        )
        assert kwargs["original_sha256"] == self.request.selections[0].original_sha256
        assert kwargs["plan"] == self.current.plan
        assert kwargs["translation_required"] is False
        self.actions.append(("register", completing_only(), threading.get_ident()))
        self.pending = self.current.model_copy(
            update={"binding_sha256": kwargs["binding"]}
        )
        return self.pending

    async def execute(
        self,
        *,
        unknown_source: bool = False,
        history_stream: httpx.AsyncByteStream | None = None,
        history_transport: httpx.MockTransport | None = None,
    ) -> CollectedCompetition:
        def history(_: httpx.Request) -> httpx.Response:
            assert not self.open
            if unknown_source:
                raise httpx.ReadTimeout("Synthetic missing response.")
            if history_stream is not None:
                return httpx.Response(
                    200,
                    stream=history_stream,
                    headers={"content-type": "application/json"},
                )
            return httpx.Response(200, json=[])

        source = CompetitiveHistorySource(
            SecretStr("synthetic-history"),
            transport=history_transport or httpx.MockTransport(history),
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
            return await service.execute(
                self.current.report_id,
                self.operation,
                self.request,
                self.current.plan,
                translation_required=False,
            )


def test_full_source_graph_publishes_without_a_model_or_product_completion() -> None:
    async def run() -> None:
        db = CollectionOwner()
        loop_thread = threading.get_ident()
        result = await db.execute()
        assert result.receipt == db.current and db.current.state == "collected"
        assert result.bundle.sha256 == db.current.bundle_sha256
        assert db.validations and all(t != loop_thread for t in db.validations)
        assert all(row[2] != loop_thread for row in db.actions)
        assert db.actions[0][0] == "register" and db.actions[-1][0] == "publish"
        assert (
            not db.open and db.scheduler.state.active == db.scheduler.state.waiting == 0
        )
        assert len(db.profiles.called) == len(set(db.profiles.called)) > 0
        db.daily_products.finish.assert_not_called()
        db.daily_products.reserve.assert_not_called()
        db.strategy.command.assert_not_called()
        assert db.operation.execution is not None
        assert isinstance(db.operation.execution, Mock)
        db.operation.execution.finish.assert_not_called()
        assert all(
            row.state in {"settled", "released"}
            for row in db.current.collection_receipts
        )

    asyncio.run(run())


@pytest.mark.parametrize("where", ["register", "publish"])
def test_unknown_commit_is_not_retried_or_closed_as_a_known_failure(where: str) -> None:
    async def run() -> None:
        db = CollectionOwner()

        def fail() -> None:
            db.fail_commit = db.actions[-1][0] == where

        db.before_commit = fail
        with pytest.raises(ResearchCostUncertain):
            await db.execute()
        assert [a[0] for a in db.actions].count(where) == 1
        assert not any(a[0] in {"fail", "expire"} for a in db.actions)
        assert db.current.state == (
            "collecting" if where == "register" else "collected"
        )
        assert not db.open and db.scheduler.state.active == 0
        if where == "register":
            assert db.profiles.called == []

    asyncio.run(run())


@pytest.mark.parametrize("where", ["register", "publish"])
def test_repeated_cancellation_keeps_the_only_mutation_outcome(where: str) -> None:
    async def run() -> None:
        db = CollectionOwner()
        loop = asyncio.get_running_loop()
        entered = asyncio.Event()
        release = threading.Event()

        def hold() -> None:
            if db.actions[-1][0] == where:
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
        actions = [a[0] for a in db.actions]
        assert actions.count(where) == 1 and not db.open
        assert db.scheduler.state.active == db.scheduler.state.waiting == 0
        if where == "register":
            assert db.current.state == "failed" and actions.count("fail") == 1
            assert db.profiles.called == []
            assert all(r.state == "released" for r in db.current.collection_receipts)
        else:
            assert db.current.state == "collected" and "fail" not in actions

    asyncio.run(run())


def test_included_history_timeout_preserves_independent_publication() -> None:
    async def run() -> None:
        db = CollectionOwner()
        result = await db.execute(unknown_source=True)
        assert result.bundle.base == db.bundle.base and result.bundle.evidence
        assert result.bundle.histories == () and db.current.state == "collected"
        row = db.current.collection_receipts[-1]
        assert row.state == "transport_timeout" and row.observation is None
        assert row.spent_usd_nano == 0
        assert [a[0] for a in db.actions].count("source_timeout") == 1
        assert not any(a[0] in {"fail", "expire"} for a in db.actions)
        db.strategy.publish_collection.assert_called_once()
        db.daily_products.finish.assert_not_called()
        assert not db.open and db.scheduler.state.active == 0

    asyncio.run(run())


def test_changed_original_prevents_registration_and_dispatch() -> None:
    async def run() -> None:
        db = CollectionOwner()
        db.originals[db.current.report_id] = b"changed"
        with pytest.raises(ValueError, match="absent or changed"):
            await db.execute()
        assert db.actions == [] and db.commits == 0 and not db.open
        assert db.profiles.called == []

    asyncio.run(run())


def test_elapsed_registration_does_not_reset_source_deadline() -> None:
    async def run() -> None:
        db = CollectionOwner()

        def advance() -> None:
            if db.actions[-1][0] == "register":
                db.clock = db.current.deadline_at - timedelta(seconds=30)

        db.before_commit = advance
        with pytest.raises(ResearchCostUnavailable):
            await db.execute()
        assert db.current.state == "failed"
        assert db.profiles.called == []
        assert [a[0] for a in db.actions].count("fail") == 1

    asyncio.run(run())


def test_rejected_publication_closes_collected_sources_without_retry() -> None:
    async def run() -> None:
        db = CollectionOwner()
        db.strategy.publish_collection.side_effect = ResearchCostUnavailable()
        with pytest.raises(ResearchCostUnavailable):
            await db.execute()
        assert db.current.state == "failed"
        assert [a[0] for a in db.actions].count("fail") == 1
        db.strategy.publish_collection.assert_called_once()
        assert all(
            row.state in {"settled", "released"}
            for row in db.current.collection_receipts
        )
        assert not db.open and db.scheduler.state.active == 0

    asyncio.run(run())


def test_partly_dispatched_registration_is_not_a_restart_permission() -> None:
    async def run() -> None:
        db = CollectionOwner()
        rows = db.current.collection_receipts
        db.current = db.current.model_copy(
            update={"collection_receipts": (rows[0].advance("dispatched"), *rows[1:])}
        )
        with pytest.raises(ResearchCostUnavailable):
            await db.execute()
        assert db.current.collection_receipts[0].state == "dispatched"
        assert db.commits == 0 and db.profiles.called == []
        assert not any(a[0] in {"fail", "expire"} for a in db.actions)

    asyncio.run(run())


def test_expired_session_is_rejected_before_originals_are_read() -> None:
    async def run() -> None:
        db = CollectionOwner()
        db.proof = replace(db.proof, deadline=NOW)
        db.operation = replace(db.operation, authorization=db.proof)
        with pytest.raises(ResearchCostUnavailable):
            await db.execute()
        db.automatic_reports.read_active_snapshot.assert_not_called()
        assert db.actions == [] and db.commits == 0

    asyncio.run(run())


@pytest.mark.parametrize(
    "missing", ["authorization", "product", "scheduler", "history"]
)
def test_absent_authority_or_runtime_prevents_any_read_or_write(missing: str) -> None:
    async def run() -> None:
        db = CollectionOwner()
        service = OwnedCompetitionCollection(
            db.factory,
            BffWorkerExecutor(),
            SourceAcquisitionGate(
                scheduler=None if missing == "scheduler" else db.scheduler
            ),
            profiles=db.profiles,
            history=None
            if missing == "history"
            else Mock(spec=CompetitiveHistorySource),
            clock=lambda: NOW,
        )
        with (
            authorization_scope(None if missing == "authorization" else db.proof),
            nullcontext()
            if missing == "product"
            else product_execution_scope(db.product),
        ):
            with pytest.raises(ResearchCostUnavailable):
                await service.execute(
                    db.current.report_id,
                    db.operation,
                    db.request,
                    db.current.plan,
                    translation_required=False,
                )
        db.automatic_reports.read_active_snapshot.assert_not_called()
        assert db.actions == [] and db.commits == 0

    asyncio.run(run())
