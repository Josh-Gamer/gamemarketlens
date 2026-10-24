"""Application source isolation using simulated transactions and HTTP only.

Native repository/ACL evidence is separate; these fakes exercise orchestration,
atomic adapter ownership and refusal semantics, not PostgreSQL lock behavior.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, Mock
from uuid import UUID

import httpx
import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUncertain,
)
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
    NewsFailureOutcome,
    NewsProjectionOutcome,
    NewsTransportOutcome,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.services.news_collection import collect_saved_news
from game_market_intel.services.news_collection_accounting import (
    DurableNewsCollection,
    register_news_collection,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.source_scheduling import SourceWaitRejected
from game_market_intel.sources.steam_news_source import SteamNewsSourceError
from game_market_intel.storage.postgresql.news_collection import (
    PostgresqlNewsCollectionRepository,
)

if TYPE_CHECKING:
    from test_news_collection_storage import changed
    from test_saved_news import fixture
else:
    from tests.unit.test_news_collection_storage import changed
    from tests.unit.test_saved_news import fixture


class TimeoutBody(httpx.AsyncByteStream):
    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield b'{"appnews":'
        raise httpx.ReadTimeout("Synthetic timeout after known response headers.")


class Probe:
    def __init__(self, *, identity: bool = False) -> None:
        case = fixture(
            "identity" if identity else "reviewed", source_failure=not identity
        )
        binding = case.value.binding
        plan = binding.plan
        self.saved = NewsCollectionRun(
            run_id=UUID(int=703),
            owner_user_id=case.value.owner_user_id,
            attempt_id=case.value.attempt_id,
            request_sha256=case.value.request_sha256,
            report_id=binding.original.report_id,
            original_sha256=binding.original.content_sha256,
            execution_sha256=binding.execution_sha256,
            binding_sha256=binding.sha256,
            binding=binding,
            collection_receipts=tuple(
                NewsCollectionReceipt(
                    source_sha256=fingerprint(source.model_dump(mode="json")),
                    updated_at=binding.created_at,
                )
                for source in plan.sources
            )
            if plan is not None
            else (),
            state="collecting",
            revision=1,
            created_at=binding.created_at,
            updated_at=binding.created_at,
            source_deadline_at=binding.created_at
            + timedelta(seconds=plan.collection_seconds if plan is not None else 0),
            closed_at=None,
        )
        self.now = binding.created_at + timedelta(seconds=1)
        self.context = ProductExecutionContext(
            self.saved.owner_user_id, self.saved.attempt_id, self.saved.request_sha256
        )
        self.proof = BusinessSessionAuthorization(
            self.context.owner_user_id,
            UUID(int=701),
            bytes(32),
            self.now + timedelta(hours=1),
        )
        self.lease = ProductJobLease(
            owner_user_id=self.context.owner_user_id,
            request_id=self.context.attempt_id,
            request_sha256=self.context.request_sha256,
            worker_id=UUID(int=702),
            fence=1,
            claimed_at=self.now,
            expires_at=self.now + timedelta(seconds=30),
        )
        self.unit = MagicMock()
        self.factory = Mock(return_value=self.unit)
        self.unit.__enter__.side_effect = self.enter
        self.unit.__exit__.side_effect = self.leave
        self.unit.commit.side_effect = self.commit
        self.unit.news_collection.register.side_effect = self.register
        self.unit.news_collection.read.side_effect = self.read
        self.unit.news_collection.command.side_effect = self.command
        self.unit.news_projections.publish.side_effect = self.publish
        self.active = False
        self.pending = self.saved
        self.projections: dict[int, RetainedNewsProjection] = {}
        self.pending_projections = dict(self.projections)
        self.actions: list[str] = []
        self.requests: list[int] = []
        self.statuses: dict[int, int | str] = {}
        self.last = ""
        self.fail_commit: str | None = None
        self.fail_command: str | None = None
        self.denied = False
        self.scheduler = SourceScheduler()
        self.gate = SourceAcquisitionGate(scheduler=self.scheduler)
        self.executor = InlineResearchReportExecutor()

    def scope(self) -> Any:
        return product_job_execution_scope(self.lease, self.proof, now=self.now)

    def check(self) -> None:
        if self.denied:
            raise PermissionError("Synthetic revoked authority.")

    def enter(self) -> Any:
        assert not self.active
        self.active = True
        self.pending = self.saved
        self.pending_projections = dict(self.projections)
        return self.unit

    def leave(self, *_args: Any) -> bool:
        self.active = False
        return False

    def commit(self) -> None:
        assert self.active
        self.saved = self.pending
        self.projections = dict(self.pending_projections)
        if self.fail_commit == self.last:
            raise RuntimeError("Synthetic lost commit acknowledgement.")

    def register(self, context: Any, run: UUID, binding: Any) -> NewsCollectionRun:
        assert context == self.context and run == self.saved.run_id
        assert binding == self.saved.binding
        self.last = "register"
        return self.pending

    def read(self, report: str, run: UUID) -> NewsCollectionRun:
        assert (
            self.active and report == self.saved.report_id and run == self.saved.run_id
        )
        return self.pending

    def command(
        self,
        prior: NewsCollectionRun,
        action: Any,
        source_index: int | None = None,
        observation: CollectionObservation | None = None,
        reason: Any = None,
    ) -> NewsCollectionRun:
        assert self.active and prior == self.pending
        self.last = action
        self.actions.append(action)
        if self.fail_command == action:
            raise RuntimeError("Synthetic transaction refusal.")
        rows = list(prior.collection_receipts)
        if source_index is not None:
            rows[source_index] = PostgresqlNewsCollectionRepository._advance(
                rows[source_index], action, self.now, observation, reason
            )
        state, closed = prior.state, prior.closed_at
        if action == "close":
            state, closed = "known", self.now
        if action == "fail":
            state = (
                "uncertain"
                if any(row.state in {"dispatched", "returned"} for row in rows)
                else "failed"
            )
            closed = self.now
        self.pending = changed(
            prior,
            collection_receipts=tuple(rows),
            state=state,
            closed_at=closed,
            updated_at=self.now,
            revision=prior.revision + 1,
        )
        return self.pending

    def publish(
        self, prior: NewsCollectionRun, index: int, snapshot: Any
    ) -> NewsCollectionRun:
        assert self.active and prior == self.pending
        assert prior.binding.plan is not None
        source = prior.binding.plan.sources[index]
        retained = RetainedNewsProjection.capture(source, snapshot, now=self.now)
        rows = list(prior.collection_receipts)
        rows[index] = retained.classify(rows[index], source, now=self.now)
        self.pending_projections[index] = retained
        self.pending = changed(
            prior,
            collection_receipts=tuple(rows),
            updated_at=self.now,
            revision=prior.revision + 1,
        )
        self.last = "publish"
        return self.pending

    def handle(self, request: httpx.Request) -> httpx.Response:
        assert not self.active  # No transaction/owner lock crosses provider I/O.
        assert self.scheduler.state.providers == ("steam",)
        assert self.saved.binding.plan is not None
        sources = self.saved.binding.plan.sources
        index = next(
            i
            for i, source in enumerate(sources)
            if source.request.steam_app_id == int(request.url.params["appid"])
        )
        assert self.saved.collection_receipts[index].state == "dispatched"
        self.requests.append(index)
        value = self.statuses.get(index, 200)
        if value == "unknown":
            raise httpx.ConnectError("No response headers.")
        if value == "timeout":
            return httpx.Response(
                200, stream=TimeoutBody(), headers={"content-type": "application/json"}
            )
        if value == "invalid":
            return httpx.Response(
                200, content=b"invalid", headers={"content-type": "application/json"}
            )
        source = sources[index]
        items = [
            {
                "appid": source.request.steam_app_id,
                "gid": "123",
                "title": "Synthetic update",
                "url": "https://example.test/news",
                "author": "Synthetic author",
                "feedname": source.feed_names[0],
                "feedlabel": "Synthetic feed",
                "is_external_url": True,
                "date": int(source.request.window_end.timestamp()),
                "contents": "A synthetic substantive update.",
            }
        ]
        body = json.dumps(
            {
                "appnews": {
                    "appid": source.request.steam_app_id,
                    "newsitems": [] if value == "empty" else items,
                }
            }
        ).encode()
        return httpx.Response(
            value if isinstance(value, int) else 200,
            content=body,
            headers={"content-type": "application/json"},
        )

    async def start(self) -> DurableNewsCollection:
        return await register_news_collection(
            self.factory,
            self.executor,
            self.context,
            self.saved.binding,
            self.saved.run_id,
            check=self.check,
        )

    async def collect(self, accounting: DurableNewsCollection) -> NewsCollectionRun:
        return await collect_saved_news(
            accounting,
            self.gate,
            check=self.check,
            transport=httpx.MockTransport(self.handle),
            clock=lambda: self.now,
        )


@pytest.mark.parametrize("failure", [503, 429, 404, "invalid", "timeout", "unknown"])
@pytest.mark.parametrize("survivor", [0, 1])
def test_ordinary_failure_preserves_single_substantive_survivor(
    failure: int | str, survivor: int
) -> None:
    probe = Probe()

    async def run() -> None:
        assert probe.saved.binding.plan is not None
        count = len(probe.saved.binding.plan.sources)
        assert count >= 2
        probe.statuses = {i: failure for i in range(count) if i != survivor}
        with probe.scope():
            accounting = await probe.start()
            result = await probe.collect(accounting)
        assert result.state == "known"
        assert probe.requests == list(range(count))
        assert list(probe.projections) == [survivor]
        assert len(probe.projections[survivor].items) == 1
        assert (
            sum(
                isinstance(row.outcome, NewsProjectionOutcome)
                for row in result.collection_receipts
            )
            == 1
        )
        assert all(
            row.spent_usd_nano == 0
            and isinstance(
                row.outcome,
                NewsProjectionOutcome
                if i == survivor
                else NewsTransportOutcome
                if failure == "unknown"
                else NewsFailureOutcome,
            )
            for i, row in enumerate(result.collection_receipts)
        )
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("empty", [False, True])
def test_no_substantive_evidence_is_known_not_a_model_or_success(empty: bool) -> None:
    probe = Probe()

    async def run() -> None:
        assert probe.saved.binding.plan is not None
        probe.statuses = {
            i: "empty" if empty else 503
            for i in range(len(probe.saved.binding.plan.sources))
        }
        with probe.scope():
            result = await probe.collect(await probe.start())
        assert result.state == "known"
        assert all(not item.items for item in probe.projections.values())
        assert probe.unit.news_model_cost.mock_calls == []
        assert probe.unit.daily_products.mock_calls == []
        assert probe.unit.automatic_reports.mock_calls == []

    asyncio.run(run())


def test_no_verified_identity_inventory_does_not_dispatch() -> None:
    probe = Probe(identity=True)

    async def run() -> None:
        with probe.scope():
            result = await probe.collect(await probe.start())
        assert result.state == "known" and not result.collection_receipts
        assert not probe.requests and not probe.projections

    asyncio.run(run())


@pytest.mark.parametrize("failure", [400, 401, 403])
def test_permission_stop_keeps_previous_evidence(
    failure: int | str,
) -> None:
    probe = Probe()

    async def run() -> None:
        probe.statuses[1] = failure
        with probe.scope(), pytest.raises(SteamNewsSourceError):
            await probe.collect(await probe.start())
        assert probe.saved.state == "failed"
        assert list(probe.projections) == [0]
        assert probe.requests == [0, 1]
        assert probe.saved.collection_receipts[1].spent_usd_nano == 0
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize(
    "point", ["register", "dispatch", "settle", "publish", "close"]
)
def test_unknown_commit_grants_no_retry_or_guessed_closure(point: str) -> None:
    probe = Probe()

    async def run() -> None:
        probe.fail_commit = point
        with probe.scope(), pytest.raises(ResearchCostUncertain):
            await probe.collect(await probe.start())
        assert "fail" not in probe.actions
        expected_calls = (
            0
            if point in {"register", "dispatch"}
            else len(probe.saved.collection_receipts)
            if point == "close"
            else 1
        )
        assert len(probe.requests) == expected_calls
        assert not probe.active

    asyncio.run(run())


def test_response_and_included_settlement_rollback_together() -> None:
    probe = Probe()

    async def run() -> None:
        probe.fail_command = "settle"
        with probe.scope(), pytest.raises(RuntimeError, match="transaction refusal"):
            await probe.collect(await probe.start())
        assert probe.saved.state == "uncertain"
        first = probe.saved.collection_receipts[0]
        assert first.state == "dispatched" and first.observation is None
        assert first.spent_usd_nano is None and not probe.projections

    asyncio.run(run())


def test_missing_worker_cannot_register() -> None:
    probe = Probe()
    with pytest.raises(SessionAuthorizationRequired):
        asyncio.run(probe.start())
    probe.factory.assert_not_called()


def test_pre_dispatch_queue_refusal_is_recorded_then_next_source_runs() -> None:
    probe = Probe()

    async def run() -> None:
        original = probe.scheduler.turn
        calls = 0

        def turn(work: Any) -> Any:
            nonlocal calls
            calls += 1
            if calls == 1:
                raise SourceWaitRejected("source_queue_full")
            return original(work)

        probe.scheduler.turn = turn  # type: ignore[method-assign]
        with probe.scope():
            result = await probe.collect(await probe.start())
        assert result.state == "known"
        assert result.collection_receipts[0].state == "released"
        assert 0 not in probe.requests and probe.projections
        assert result.collection_receipts[0].spent_usd_nano is None

    asyncio.run(run())


def test_response_settlement_after_revocation_cannot_authorize_more_work() -> None:
    probe = Probe()

    async def run() -> None:
        with probe.scope():
            accounting = await probe.start()
            plan = accounting.journal.binding.plan
            assert plan is not None
            source = plan.sources[0]
            await accounting.dispatched(plan, accounting.journal.run_id, source)
            probe.denied = True
            await accounting.observed(
                plan,
                accounting.journal.run_id,
                source,
                CollectionObservation(
                    status_code=503,
                    received_bytes=0,
                    body_complete=False,
                    elapsed_ms=1,
                ),
            )
            with pytest.raises(PermissionError):
                accounting.require_dispatch(plan, accounting.journal.run_id, source)
            result = await accounting.abort()
        assert result.state == "failed"
        assert result.collection_receipts[0].state == "settled"
        assert result.collection_receipts[0].spent_usd_nano == 0
        assert not probe.requests

    asyncio.run(run())


def test_repeated_cancellation_drains_unknown_source_closure() -> None:
    from threading import Event

    from game_market_intel.api.bff_http_common import BffWorkerExecutor

    probe = Probe()
    probe.statuses[0] = "unknown"
    # A refused failure write leaves dispatch unresolved and needs closure.
    probe.fail_command = "transport_failure"
    entered, release = Event(), Event()
    original = probe.commit

    def commit() -> None:
        if probe.last == "fail":
            entered.set()
            assert release.wait(3), "Synthetic closure release did not arrive."
        original()

    probe.unit.commit.side_effect = commit

    async def run() -> None:
        with probe.scope():
            accounting = await register_news_collection(
                probe.factory,
                BffWorkerExecutor(),
                probe.context,
                probe.saved.binding,
                probe.saved.run_id,
                check=probe.check,
            )
            task = asyncio.create_task(probe.collect(accounting))
            try:
                async with asyncio.timeout(3):
                    while not entered.is_set():
                        await asyncio.sleep(0.005)
                task.cancel()
                await asyncio.sleep(0)
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
            finally:
                release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert not probe.active
        assert probe.saved.state == accounting.journal.state == "uncertain"
        assert probe.saved.collection_receipts[0].spent_usd_nano is None
        assert probe.actions.count("fail") == 1 and probe.requests == [0]
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0

    asyncio.run(run())
