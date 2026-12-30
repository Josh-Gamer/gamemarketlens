"""Owned dispatcher cancellation, commit ambiguity and shutdown; no providers."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest
from sqlalchemy.exc import DBAPIError

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_product_job_worker import BffProductJobWorker
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
    current_authorization,
)
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    current_product_execution,
)
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.owned_product_request import (
    OwnedProductRequestService,
    ProductStart,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceNotFoundError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.product_job_worker import (
    PostgresqlProductJobWorkerStore,
)

if TYPE_CHECKING:
    from test_product_job_start import prepared, refusal, start_receipt
    from test_strategy_core import NOW
else:
    from tests.unit.test_product_job_start import prepared, refusal, start_receipt
    from tests.unit.test_strategy_core import NOW


def setup() -> tuple[
    BffProductJobWorker, Mock, Mock, Mock, AsyncMock, ProductJobClaim, ProductStart
]:
    claim, plan = prepared()
    start = ProductStart(
        start_receipt(claim, plan).attempt, False, plan.model_plan, automatic_plan=plan
    )
    store = Mock(spec=PostgresqlProductJobWorkerStore)
    store.claim.return_value = None
    store.reconcile.return_value = 0
    store.renew.return_value = claim.lease
    jobs = Mock(spec=OwnedProductJobService)
    jobs.start_report.return_value = start
    jobs.start_extension.return_value = start
    requests = Mock(spec=OwnedProductRequestService)
    operation = AsyncMock(return_value=None)
    worker = BffProductJobWorker(store, jobs, requests, operation, clock=lambda: NOW)
    return worker, store, jobs, requests, operation, claim, start


@pytest.mark.parametrize("phase", ["claim", "reconcile"])
def test_unconfirmed_claim_failure_waits_without_dispatch_then_recovers_once(
    phase: str, caplog: pytest.LogCaptureFixture
) -> None:
    class LockFailure(RuntimeError):
        sqlstate = "55P03"

    async def run() -> None:
        worker, store, jobs, requests, operation, claim, _ = setup()
        failures = []
        for _ in range(2):
            error = PersistenceUnavailableError()
            error.__cause__ = DBAPIError(
                "PRIVATE_SQL", {"secret": "PRIVATE_PARAMETER"}, LockFailure("PRIVATE")
            )
            failures.append(error)
        store.claim.side_effect = [claim, None]
        if phase == "claim":
            store.claim.side_effect = [*failures, claim, None]
        else:
            store.reconcile.side_effect = [*failures, None, None]
        finished = asyncio.Event()
        delays: list[float] = []

        async def execute(*_args: object) -> None:
            finished.set()

        async def wait(delay: float) -> None:
            delays.append(delay)
            if len(delays) <= 2:
                jobs.start_report.assert_not_called()
                operation.assert_not_called()
                requests.close_unfinished.assert_not_called()
            else:
                await asyncio.wait_for(finished.wait(), timeout=1)
                worker._stopping = True

        operation.side_effect = execute
        worker._wait = AsyncMock(side_effect=wait)  # type: ignore[method-assign]
        worker.start()
        assert worker._runner is not None
        await asyncio.wait_for(worker._runner, timeout=2)
        await worker.aclose()
        assert delays == [2.0, 5.0, 2.0]
        assert store.claim.call_count == (4 if phase == "claim" else 2)
        assert caplog.text.count(f"Product queue {phase} outcome") == 2
        assert "PersistenceUnavailableError; lock_unavailable" in caplog.text
        assert "PRIVATE" not in caplog.text
        jobs.start_report.assert_called_once_with(claim)
        operation.assert_awaited_once()
        requests.close_unfinished.assert_called_once_with(claim.context)
        store.reject_unstarted.assert_not_called()

    asyncio.run(run())


def test_constructor_is_inert_and_committed_scope_reaches_owned_worker() -> None:
    async def run() -> None:
        worker, store, jobs, requests, operation, claim, start = setup()
        store.claim.assert_not_called()
        jobs.start_report.assert_not_called()
        sequence: list[str] = []

        def assert_scope() -> None:
            assert current_authorization() == claim.authorization
            assert (
                current_product_execution(claim.context.owner_user_id) == claim.context
            )
            scoped = current_product_job_execution(claim.context.owner_user_id)
            assert scoped is not None and scoped.worker_id == claim.lease.worker_id
            assert scoped.fence == claim.lease.fence

        def begin(value: ProductJobClaim) -> ProductStart:
            assert value == claim
            assert_scope()
            sequence.append("start committed")
            return start

        async def execute(
            value: ProductJobClaim, product: ProductStart, cancelled: Event
        ) -> None:
            assert value == claim and product == start and not cancelled.is_set()
            assert_scope()
            await await_worker(assert_scope)
            sequence.append("operation drained")

        def close(context: ProductExecutionContext) -> None:
            assert context == claim.context
            assert_scope()
            sequence.append("close")

        jobs.start_report.side_effect = begin
        operation.side_effect = execute
        requests.close_unfinished.side_effect = close
        await worker._execute(claim, Event())
        assert sequence == ["start committed", "operation drained", "close"]
        assert current_authorization() is None
        assert current_product_execution(claim.context.owner_user_id) is None
        store.reject_unstarted.assert_not_called()
        jobs.start_extension.assert_not_called()
        await worker.aclose()

    asyncio.run(run())


@pytest.mark.parametrize(
    "case",
    [
        "unknown_commit",
        "replay",
        "refused",
        "refused_unknown",
        "missing",
        "changed",
        "invalid",
    ],
)
def test_start_failure_or_replay_cannot_dispatch(case: str) -> None:
    async def run() -> None:
        worker, store, jobs, requests, operation, claim, start = setup()
        expected = None
        if case == "unknown_commit":
            jobs.start_report.side_effect = PersistenceUnavailableError()
        elif case == "replay":
            jobs.start_report.return_value = replace(start, replayed=True)
        elif case in {"refused", "refused_unknown"}:
            jobs.start_report.return_value = refusal(claim)
            expected = "failed"
            if case == "refused_unknown":
                store.reject_unstarted.side_effect = PersistenceValidationError()
        elif case == "missing":
            jobs.start_report.side_effect = PersistenceNotFoundError()
            expected = "input_unavailable"
        else:
            jobs.start_report.side_effect = (
                PersistenceConflictError()
                if case == "changed"
                else PersistenceValidationError()
            )
            expected = "plan_changed"
        await worker._execute(claim, Event())
        jobs.start_report.assert_called_once_with(claim)
        operation.assert_not_called()
        requests.close_unfinished.assert_not_called()
        if expected:
            store.reject_unstarted.assert_called_once_with(claim, expected)
        else:
            store.reject_unstarted.assert_not_called()
        await worker.aclose()

    asyncio.run(run())


@pytest.mark.parametrize("failed_close", [False, True])
def test_operation_failure_closes_only_once_and_never_repeats_dispatch(
    failed_close: bool, caplog: pytest.LogCaptureFixture
) -> None:
    async def run() -> None:
        worker, store, jobs, requests, operation, claim, _start = setup()
        operation.side_effect = RuntimeError("PRIVATE-PROVIDER-DETAIL")
        if failed_close:
            requests.close_unfinished.side_effect = RuntimeError(
                "PRIVATE-COMMIT-DETAIL"
            )
        await worker._execute(claim, Event())
        operation.assert_awaited_once()
        jobs.start_report.assert_called_once()
        requests.close_unfinished.assert_called_once_with(claim.context)
        store.reject_unstarted.assert_not_called()
        await worker.aclose()

    asyncio.run(run())
    assert "PRIVATE-" not in caplog.text
    assert "outcome requires stored recovery (RuntimeError)" in caplog.text


@pytest.mark.parametrize("renewal_error", ["refused", "unavailable", "unexpected"])
def test_lease_loss_signals_stop_and_drains_thread_before_close(
    renewal_error: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def run() -> None:
        worker, store, _jobs, requests, operation, claim, _start = setup()
        claim = replace(
            claim,
            lease=claim.lease.model_copy(
                update=dict(expires_at=NOW + timedelta(seconds=1))
            ),
        )
        loop = asyncio.get_running_loop()
        began = loop.time()
        worker._clock = lambda: NOW + timedelta(seconds=loop.time() - began)
        if renewal_error == "unavailable":
            store.renew.side_effect = PersistenceUnavailableError()
        elif renewal_error == "unexpected":
            store.renew.side_effect = RuntimeError("PRIVATE-RENEWAL-DETAIL")
        else:
            store.renew.return_value = None
        drained = Event()
        cancellation = Event()

        def blocking() -> None:
            assert cancellation.wait(2), "lease loss did not signal cancellation"
            drained.set()

        async def execute(
            _claim: ProductJobClaim, _product: ProductStart, cancelled: Event
        ) -> None:
            assert cancelled is cancellation
            await await_worker(blocking, on_cancel=cancelled.set)

        def close(_context: ProductExecutionContext) -> None:
            assert drained.is_set()

        operation.side_effect = execute
        requests.close_unfinished.side_effect = close
        async with asyncio.timeout(3):
            await worker._execute(claim, cancellation)
        assert cancellation.is_set() and drained.is_set()
        requests.close_unfinished.assert_called_once()
        store.renew.assert_called_once_with(claim)
        store.reject_unstarted.assert_not_called()
        assert str(claim.lease.request_id) in caplog.text
        assert "cancelled: renewal authority unavailable" in caplog.text
        assert "PRIVATE-" not in caplog.text
        if renewal_error == "unexpected":
            assert "renewal check failed (RuntimeError)" in caplog.text
        await worker.aclose()

    asyncio.run(run())


def test_transient_renewal_failure_keeps_only_the_last_confirmed_lease() -> None:
    async def run() -> None:
        worker, store, jobs, requests, operation, claim, _start = setup()
        claim = replace(
            claim,
            lease=claim.lease.model_copy(
                update=dict(expires_at=NOW + timedelta(seconds=3))
            ),
        )
        loop = asyncio.get_running_loop()
        began = loop.time()
        worker._clock = lambda: NOW + timedelta(seconds=loop.time() - began)
        confirmed = Event()
        cancellation = Event()
        renewals = 0

        def renew(value: ProductJobClaim) -> ProductJobLease:
            nonlocal renewals
            assert value == claim
            renewals += 1
            if renewals == 1:
                raise PersistenceUnavailableError()
            confirmed.set()
            return claim.lease.model_copy(
                update=dict(expires_at=worker._clock() + timedelta(seconds=30))
            )

        async def execute(*_args: object) -> None:
            assert await asyncio.to_thread(confirmed.wait, 4)
            assert not cancellation.is_set()

        store.renew.side_effect = renew
        operation.side_effect = execute
        async with asyncio.timeout(5):
            await worker._execute(claim, cancellation)
        assert renewals == 2 and not cancellation.is_set()
        jobs.start_report.assert_called_once_with(claim)
        operation.assert_awaited_once()
        requests.close_unfinished.assert_called_once_with(claim.context)
        store.reject_unstarted.assert_not_called()
        await worker.aclose()

    asyncio.run(run())


@pytest.mark.parametrize(
    "remaining,waited,expires", [(1, 0, False), (3, 1, False), (3, 1, True)]
)
def test_renewal_handoff_respects_last_confirmed_deadline(
    monkeypatch: pytest.MonkeyPatch, remaining: int, waited: int, expires: bool
) -> None:
    async def run() -> None:
        worker, store, _, _, _, claim, _ = setup()
        expiry = NOW + timedelta(seconds=remaining)
        claim = replace(
            claim, lease=claim.lease.model_copy(update={"expires_at": expiry})
        )

        def during_wait(owner: UUID, seconds: float) -> bool:
            assert owner == claim.lease.owner_user_id and seconds == 1.0
            store.renew.assert_not_called()
            if expires:
                worker._clock = lambda: expiry
            return False

        wait = Mock(side_effect=during_wait)
        monkeypatch.setattr(
            "game_market_intel.api.bff_product_job_worker.wait_for_owner_transactions",
            wait,
        )
        result = worker._renew(claim)
        assert wait.call_count == waited
        if expires:
            assert result is None
            store.renew.assert_not_called()
        else:
            store.renew.assert_called_once_with(claim)
            assert result == store.renew.return_value
        await worker.aclose()

    asyncio.run(run())


def test_shutdown_during_claim_preserves_unused_lease_without_dispatch() -> None:
    async def run() -> None:
        worker, store, jobs, requests, operation, claim, _start = setup()
        claimed = Event()
        release = Event()

        def acquire(_worker: UUID) -> ProductJobClaim:
            claimed.set()
            assert release.wait(3)
            return claim

        store.claim.side_effect = acquire
        worker.start()
        assert await asyncio.to_thread(claimed.wait, 2)
        close = asyncio.create_task(worker.aclose())
        await asyncio.sleep(0)
        release.set()
        await asyncio.wait_for(close, timeout=3)
        store.claim.assert_called_once()
        jobs.start_report.assert_not_called()
        operation.assert_not_called()
        store.reject_unstarted.assert_not_called()
        requests.close_unfinished.assert_not_called()
        await worker.aclose()
        with pytest.raises(RuntimeError):
            worker.start()

    asyncio.run(run())


def test_background_claim_never_inherits_request_authority_and_quiesce_drains() -> None:
    async def run() -> None:
        worker, store, _jobs, requests, operation, claim, _start = setup()
        entered = asyncio.Event()
        release = asyncio.Event()
        observed: list[BusinessSessionAuthorization | None] = []

        def acquire(identity: UUID) -> ProductJobClaim | None:
            observed.append(current_authorization())
            assert type(identity) is UUID
            return claim if len(observed) == 1 else None

        async def execute(
            _claim: ProductJobClaim, _start: ProductStart, cancelled: Event
        ) -> None:
            entered.set()
            await release.wait()
            assert not cancelled.is_set()

        store.claim.side_effect = acquire
        operation.side_effect = execute
        assert worker.running() is False
        with authorization_scope(claim.authorization):
            worker.start()
        await asyncio.wait_for(entered.wait(), timeout=3)
        assert worker.running() is True
        await worker.quiesce()
        assert worker.running() is False
        assert worker._active
        assert observed and all(proof is None for proof in observed)
        requests.close_unfinished.assert_not_called()
        active = tuple(worker._active)
        release.set()
        await asyncio.wait_for(asyncio.gather(*active), timeout=3)
        await worker.aclose()
        requests.close_unfinished.assert_not_called()
        assert not worker._active

    asyncio.run(run())


def test_cancelled_shutdown_caller_cannot_abandon_owned_workers() -> None:
    async def run() -> None:
        worker, store, _jobs, requests, operation, claim, _start = setup()
        store.claim.side_effect = [claim, None]
        entered = asyncio.Event()
        stopped = asyncio.Event()
        release = asyncio.Event()

        async def execute(
            _claim: ProductJobClaim, _start: ProductStart, cancelled: Event
        ) -> None:
            entered.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                assert cancelled.is_set()
                stopped.set()
                await release.wait()
                raise

        operation.side_effect = execute
        worker.start()
        await asyncio.wait_for(entered.wait(), timeout=3)
        close = asyncio.create_task(worker.aclose())
        await asyncio.wait_for(stopped.wait(), timeout=3)
        close.cancel()
        await asyncio.sleep(0)
        assert not close.done()
        requests.close_unfinished.assert_not_called()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(close, timeout=3)
        requests.close_unfinished.assert_not_called()
        assert not worker._active
        await worker.aclose()

    asyncio.run(run())
