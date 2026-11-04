"""Acknowledged pause and retained-source resume; no live I/O or SQL proof."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, Mock
from uuid import UUID

import pytest

from game_market_intel.api.bff_product_job_worker import BffProductJobWorker
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.services.owned_event_accounting_wait import (
    OwnedEventAccountingWait,
    ResumedEventInput,
)
from game_market_intel.services.owned_news_phase import OwnedNewsPhase
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.owned_product_request import (
    OwnedProductRequestService,
    ProductStart,
)
from game_market_intel.services.product_accounting_pause import ProductAccountingPause
from game_market_intel.storage.postgresql.official_web_wait_repository import (
    RetainedWebWait,
)
from game_market_intel.storage.postgresql.product_job_worker import (
    PostgresqlProductJobWorkerStore,
)

if TYPE_CHECKING:
    from test_bff_product_job_worker import setup
    from test_event_accounting_wait import probe
    from test_event_model_input import acquire, prepared
    from test_recovered_event_input import fixture
else:
    from tests.unit.test_bff_product_job_worker import setup
    from tests.unit.test_event_accounting_wait import probe
    from tests.unit.test_event_model_input import acquire, prepared
    from tests.unit.test_recovered_event_input import fixture


@pytest.mark.parametrize("fault", [None, "write", "commit", "session"])
def test_pause_requires_acknowledged_commit_and_never_checks_old_fence_afterward(
    fault: str | None,
) -> None:
    p = probe(assessed_budget=True)
    value = prepared(p, acquire(p), usable=True)
    unit = MagicMock()
    unit.__enter__.return_value = unit
    unit.__exit__.return_value = False
    unit.official_web_wait.open.side_effect = lambda waiting: waiting
    trace: list[str] = []

    def commit() -> None:
        trace.append("commit")
        p.revoked = True  # The old worker was released atomically.
        if fault == "commit":
            raise RuntimeError("Synthetic lost commit acknowledgement")

    unit.commit.side_effect = commit
    if fault == "write":
        unit.official_web_wait.open.side_effect = ResearchCostUnavailable()
    if fault == "session":
        p.revoked = True
    service = OwnedEventAccountingWait(Mock(return_value=unit), p.executor, clock=p.now)
    original = (
        p.attempt.model_dump_json(),
        tuple(row.model_dump_json() for row in value.web),
    )
    with p.scope():
        call = service.pause(p.captured, p.quote, p.checkpoint, value, check=p.check)
        if fault:
            expected = (
                ResearchCostUncertain
                if fault == "commit"
                else SessionAuthorizationRequired
                if fault == "session"
                else ResearchCostUnavailable
            )
            with pytest.raises(expected):
                asyncio.run(call)
        else:
            result = asyncio.run(call)
            assert isinstance(result, ProductAccountingPause)
            assert result.released_worker == (p.worker.worker_id, p.worker.fence)
            assert result.waiting.closed_at is None and not result.waiting.lookups
    assert trace == (["commit"] if fault in (None, "commit") else [])
    assert len(p.calls) == 2
    assert original == (
        p.attempt.model_dump_json(),
        tuple(row.model_dump_json() for row in value.web),
    )
    assert not p.attempt.successful_report


@pytest.mark.parametrize(
    "fault", [None, "missing", "unavailable", "unposted", "revoked"]
)
def test_resume_requires_current_authority_and_posted_fees_without_recollection(
    fault: str | None,
) -> None:
    r = fixture(source_failed=True)
    p = r.source
    p.worker = r.worker
    unit = MagicMock()
    unit.__enter__.return_value = unit
    unit.__exit__.return_value = False
    unit.official_web_wait.read.return_value = RetainedWebWait(
        r.waiting,
        tuple(row for row in (r.collected.search, r.collected.extraction) if row),
    )
    unit.news_collection.read.return_value = r.initial.journal
    unit.news_projections.capture_known.return_value = r.initial.projections
    if fault == "missing":
        unit.official_web_wait.read.return_value = None
    elif fault == "unavailable":
        unit.official_web_wait.read.side_effect = ResearchCostUnavailable()
    elif fault == "revoked":
        unit.__exit__.side_effect = lambda *_: setattr(p, "revoked", True)
    before = p.captured if fault == "unposted" else r.captured
    service = OwnedEventAccountingWait(Mock(return_value=unit), p.executor, clock=p.now)
    calls = tuple(p.calls)
    with p.scope():
        call = service.resume(
            before, p.execution.policy, p.quote, p.checkpoint, check=p.check
        )
        if fault in {"unavailable", "unposted", "revoked"}:
            with pytest.raises(
                (ResearchCostUnavailable, ValueError, SessionAuthorizationRequired)
            ):
                asyncio.run(call)
        else:
            result = asyncio.run(call)
            if fault == "missing":
                assert result is None
                unit.news_collection.read.assert_not_called()
            else:
                assert isinstance(result, ResumedEventInput)
                assert (
                    result.prepared.records == r.initial.records
                )  # Steam remains useful.
                assert result.waiting == r.waiting
    unit.commit.assert_not_called()
    unit.official_web_wait.open.assert_not_called()
    assert tuple(p.calls) == calls


def test_news_resume_does_not_recollect_or_reopen_the_wait(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    r = fixture()
    p = r.source
    recovered = ResumedEventInput(r.rebuild(), r.waiting)
    wait = Mock(spec=OwnedEventAccountingWait)
    wait.resume = AsyncMock(return_value=recovered)
    wait.pause = AsyncMock()
    collector = AsyncMock(side_effect=AssertionError("No second collection"))
    monkeypatch.setattr(
        "game_market_intel.services.owned_news_phase.collect_event_input", collector
    )
    news = OwnedNewsPhase(
        Mock(),
        p.executor,
        Mock(),
        Mock(),
        web=Mock(),
        accounting_wait=wait,
        clock=p.now,
    )
    result = asyncio.run(
        news._event_input(
            r.captured,
            p.execution.policy,
            p.quote,
            p.checkpoint,
            cancelled=lambda: False,
            check=lambda: None,
        )
    )
    assert result == (recovered.prepared, r.waiting)
    collector.assert_not_awaited()
    wait.pause.assert_not_awaited()


@pytest.mark.parametrize(
    "fault", [None, "worker", "fence", "request", "quote", "plan", "closed"]
)
def test_worker_accepts_only_the_exact_committed_accounting_pause(
    fault: str | None,
) -> None:
    async def run() -> None:
        # Acquiring the fixture outside this event loop is done below.
        value = prepared_source[0]
        p = prepared_source[1]
        unit = MagicMock()
        unit.__enter__.return_value = unit
        unit.__exit__.return_value = False
        unit.official_web_wait.open.side_effect = lambda waiting: waiting
        service = OwnedEventAccountingWait(
            Mock(return_value=unit), p.executor, clock=p.now
        )
        _, _, _, _, _, template, _ = setup()
        lease = ProductJobLease(
            owner_user_id=p.worker.product.owner_user_id,
            request_id=p.worker.product.attempt_id,
            request_sha256=p.worker.product.request_sha256,
            worker_id=p.worker.worker_id,
            fence=p.worker.fence,
            claimed_at=p.now(),
            expires_at=p.now() + timedelta(seconds=30),
        )
        claim = ProductJobClaim(lease, template.stored, p.quote, p.worker.authorization)
        start = ProductStart(
            p.attempt, False, p.execution.model_plan, automatic_plan=p.execution
        )
        jobs, requests, store = (
            Mock(spec=OwnedProductJobService),
            Mock(spec=OwnedProductRequestService),
            Mock(spec=PostgresqlProductJobWorkerStore),
        )
        jobs.start_report.return_value = start
        operation = AsyncMock()

        async def execute(*_: object) -> ProductAccountingPause:
            result = await service.pause(
                p.captured, p.quote, p.checkpoint, value, check=p.check
            )
            assert result is not None
            if fault in {"worker", "fence"}:
                return replace(
                    result,
                    released_worker=(
                        UUID(int=123456) if fault == "worker" else p.worker.worker_id,
                        p.worker.fence + int(fault == "fence"),
                    ),
                )
            if fault in {"request", "quote", "plan"}:
                field = {
                    "request": "request_sha256",
                    "quote": "quote_sha256",
                    "plan": "plan_sha256",
                }[fault]
                return replace(
                    result,
                    checkpoint=result.checkpoint.model_copy(update={field: "e" * 64}),
                )
            if fault == "closed":
                return replace(
                    result,
                    waiting=result.waiting.model_copy(
                        update={"closed_at": p.now(), "close_reason": "cancelled"}
                    ),
                )
            return result

        operation.side_effect = execute
        worker = BffProductJobWorker(store, jobs, requests, operation, clock=p.now)
        await worker._execute(claim, Event())
        unit.commit.assert_called_once()
        operation.assert_awaited_once()
        if fault is None:
            requests.close_unfinished.assert_not_called()
        else:
            requests.close_unfinished.assert_called_once_with(claim.context)
        store.reject_unstarted.assert_not_called()
        assert not start.attempt.successful_report
        await worker.aclose()

    p = probe(assessed_budget=True)
    prepared_source = (prepared(p, acquire(p)), p)
    asyncio.run(run())
