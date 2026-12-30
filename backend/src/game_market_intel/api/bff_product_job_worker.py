"""Application-owned durable task dispatch; HTTP disconnects do not own jobs.

Database claims, policies, fences and accounting remain authoritative. This
controller never retries a dispatched stage or turns a lost commit into success.
Only proven checkpoints may continue under their original execution plan.
The supplied operation must drain its owned provider workers before returning.
Composition must stop HTTP admission before quiescing this controller, and close
it before recovery, provider clients or database pools.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextvars import Context
from dataclasses import replace
from datetime import UTC, datetime
from functools import partial
from threading import Event
from typing import Literal
from uuid import UUID, uuid4

from game_market_intel.api.bff_http_common import await_owned, await_worker
from game_market_intel.api.product_job_diagnostics import (
    observe_product_database,
    product_job_diagnostics,
)
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.authentication.password_revalidation_scope import (
    protected_session,
)
from game_market_intel.product_job_claim import (
    ProductJobClaim,
    ProductJobVerification,
)
from game_market_intel.product_job_commands import ReportJobCommand
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_jobs import ProductJobLease, ProductJobStartRefused
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.cost_provider import RootReservationParked
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.owned_product_phase import ProductPhaseProgress
from game_market_intel.services.owned_product_request import (
    OwnedProductRequestService,
    ProductStart,
)
from game_market_intel.services.product_accounting_pause import ProductAccountingPause
from game_market_intel.sources.database_failure_diagnostics import (
    database_failure_label,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceNotFoundError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.owner_transaction_activity import (
    wait_for_owner_transactions,
)
from game_market_intel.storage.postgresql.product_job_worker import (
    PostgresqlProductJobWorkerStore,
)

_LOG = logging.getLogger(__name__)
# An in-process safety ceiling matching the control schema, not adopted capacity.
# PostgreSQL's explicit maximum_progress remains the actual admission limit.
_MAX_LOCAL_TASKS = 32
_POLL_SECONDS = 2.0
_FAILURE_SECONDS = (2.0, 5.0, 15.0, 60.0)
type JobOperation = Callable[
    [ProductJobClaim, ProductStart, Event],
    Awaitable[ProductPhaseProgress | ProductAccountingPause | None],
]


class BffProductJobWorker:
    def __init__(
        self,
        store: PostgresqlProductJobWorkerStore,
        jobs: OwnedProductJobService,
        requests: OwnedProductRequestService,
        operation: JobOperation,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        revalidate: Callable[[UUID], None] | None = None,
    ) -> None:
        self._revalidate = revalidate
        self._store, self._jobs, self._requests = store, jobs, requests
        self._operation, self._clock = operation, clock
        self._loop = asyncio.get_running_loop()
        self._wake = asyncio.Event()
        self._stopping = False
        self._runner: asyncio.Task[None] | None = None
        self._closing: asyncio.Task[None] | None = None
        self._active: dict[asyncio.Task[None], Event] = {}

    def __repr__(self) -> str:
        return "BffProductJobWorker()"

    def _bound(self) -> None:
        if asyncio.get_running_loop() is not self._loop:
            raise RuntimeError("Product worker loop is unavailable.")

    def start(self) -> None:
        self._bound()
        if self._runner is not None or self._stopping:
            raise RuntimeError("Product worker was already started or closed.")
        # Never inherit a request, owner, session or diagnostic context.
        self._runner = asyncio.create_task(self._run(), context=Context())

    def running(self) -> bool:
        """Observe this loop's live runner without waking it or claiming a job."""
        self._bound()
        runner = self._runner
        return (
            runner is not None
            and not self._stopping
            and self._closing is None
            and not runner.done()
            and not runner.cancelling()
        )

    def changed(self) -> None:
        """Wake the worker on the owning event loop."""
        self._bound()
        if not self._stopping:
            self._wake.set()

    async def _wait(self, delay: float) -> None:
        try:
            await asyncio.wait_for(self._wake.wait(), timeout=delay)
        except TimeoutError:
            pass

    def _done(self, task: asyncio.Task[None]) -> None:
        self._active.pop(task, None)
        if not task.cancelled() and task.exception() is not None:
            # Never include private input, provider output or exception messages.
            _LOG.warning("Product worker outcome requires stored recovery.")
        self._wake.set()

    async def _run(self) -> None:
        failures = 0
        while not self._stopping:
            self._wake.clear()
            phase = "reconcile"
            try:
                await await_worker(self._store.reconcile)
                if self._stopping:
                    break
                if len(self._active) >= _MAX_LOCAL_TASKS:
                    await self._wait(_POLL_SECONDS)
                    continue
                phase = "claim"
                claim = await await_worker(partial(self._store.claim, uuid4()))
                phase = "dispatch"
                if self._stopping:
                    # An already committed unused claim expires/requeues in SQL.
                    # Shutdown is not a user cancellation or a failed paid attempt.
                    break
                failures = 0
                if claim is not None:
                    cancelled = Event()
                    work = (
                        self._verify(claim, cancelled)
                        if isinstance(claim, ProductJobVerification)
                        else self._execute(claim, cancelled)
                    )
                    task = asyncio.create_task(work, context=Context())
                    self._active[task] = cancelled
                    task.add_done_callback(self._done)
                    await asyncio.sleep(0)
                    continue
                delay = _POLL_SECONDS
            except asyncio.CancelledError:
                raise
            except Exception as error:
                delay = _FAILURE_SECONDS[min(failures, len(_FAILURE_SECONDS) - 1)]
                failures += 1
                _LOG.warning(
                    "Product queue %s outcome is unavailable (%s; %s).",
                    phase,
                    type(error).__name__,
                    database_failure_label(error) or "unclassified",
                )
            if not self._stopping:
                await self._wait(delay)

    def _check_password(self, proof: BusinessSessionAuthorization) -> None:
        if proof.admission_deadline <= self._clock():
            raise SessionAuthorizationRequired()
        if self._revalidate is not None:
            with protected_session(proof.owner, proof.session, proof.credential_digest):
                self._revalidate(proof.owner)

    async def _verify(
        self, candidate: ProductJobVerification, cancelled: Event
    ) -> None:
        """Refresh one stored session observation without any product dispatch."""
        try:
            if self._revalidate is None or self._stopping or cancelled.is_set():
                return
            with authorization_scope(candidate.authorization):
                await await_worker(
                    partial(self._check_password, candidate.authorization),
                    on_cancel=cancelled.set,
                )
                if self._stopping or cancelled.is_set():
                    return
                await await_worker(partial(self._store.resume_verified, candidate))
        except asyncio.CancelledError:
            cancelled.set()
        except Exception:
            # The committed awaiting_auth state and finite clocks remain. Never
            # loop on one account or discard its result, reservation or fees.
            _LOG.warning("Product task awaits authentication verification.")

    def _renew(self, claim: ProductJobClaim) -> ProductJobLease | None:
        # Neither the password check nor the local handoff holds a connection
        # across the two operations or grants a lease extension.
        self._check_password(claim.authorization)
        lease = claim.lease
        deadline = min(lease.expires_at, claim.authorization.admission_deadline)
        slack = (deadline - self._clock()).total_seconds()
        if slack > 2.0:
            # Leave the final two seconds for the existing SQL statement budget.
            wait_for_owner_transactions(lease.owner_user_id, min(1.0, slack - 2.0))
        if self._clock() >= deadline:
            return None
        return self._store.renew(claim)

    async def _heartbeat(
        self,
        claim: ProductJobClaim,
        finished: asyncio.Event,
        cancelled: Event,
        execution: asyncio.Task[None],
    ) -> None:
        # Renew before the original finite lease ends. This never extends the
        # execution, source-license, session or daily-accounting deadline.
        lease = claim.lease
        delay = min(5.0, (lease.expires_at - lease.claimed_at).total_seconds() / 3)
        while not finished.is_set():
            remaining = max(0.0, (lease.expires_at - self._clock()).total_seconds())
            try:
                await asyncio.wait_for(finished.wait(), timeout=min(delay, remaining))
                return
            except TimeoutError:
                pass
            try:
                renewed = (
                    await await_worker(partial(self._renew, claim))
                    if self._clock() < lease.expires_at
                    else None
                )
            except PersistenceUnavailableError:
                # Renewal of the same fence is idempotent. A transient lock or
                # lost renewal response does not revoke an unexpired confirmed
                # lease, but never grants extra time or repeats paid execution.
                delay = 1.0
                continue
            except Exception as error:
                _LOG.warning(
                    "Product task %s renewal check failed (%s).",
                    claim.lease.request_id,
                    type(error).__name__,
                )
                renewed = None
            if renewed is None:
                cancelled.set()
                if not finished.is_set():
                    _LOG.warning(
                        "Product task %s cancelled: renewal authority unavailable.",
                        claim.lease.request_id,
                    )
                    execution.cancel()
                return
            lease = renewed
            claim = replace(claim, lease=renewed)
            delay = min(5.0, (lease.expires_at - self._clock()).total_seconds() / 3)

    async def _reject_unused(
        self,
        claim: ProductJobClaim,
        reason: Literal["failed", "input_unavailable", "permission", "plan_changed"],
    ) -> None:
        try:
            await await_worker(partial(self._store.reject_unstarted, claim, reason))
        except Exception:
            # A failed refusal commit is not a reason to issue that write again.
            _LOG.warning("Unused product rejection outcome requires stored recovery.")

    async def _execute(self, claim: ProductJobClaim, cancelled: Event) -> None:
        heartbeat: asyncio.Task[None] | None = None
        finished = asyncio.Event()
        start: ProductStart | None = None
        paused = False
        try:
            with (
                product_job_execution_scope(
                    claim.lease, claim.authorization, now=self._clock()
                ),
                product_job_diagnostics(
                    claim.lease.request_id, claim.lease.worker_id, claim.lease.fence
                ),
            ):
                execution = asyncio.current_task()
                assert execution is not None
                heartbeat = asyncio.create_task(
                    self._heartbeat(claim, finished, cancelled, execution)
                )
                try:
                    if cancelled.is_set():
                        return
                    begin = (
                        self._jobs.start_report
                        if isinstance(claim.stored.command, ReportJobCommand)
                        else self._jobs.start_extension
                    )
                    receipt = await await_worker(
                        partial(begin, claim), on_cancel=cancelled.set
                    )
                    if isinstance(receipt, ProductJobStartRefused):
                        await self._reject_unused(claim, "failed")
                        return
                    start = receipt
                    if start.replayed:
                        return
                    if cancelled.is_set():
                        raise asyncio.CancelledError()
                    with observe_product_database("execute"):
                        outcome = await self._operation(claim, start, cancelled)
                    if outcome is not None:
                        if start.automatic_plan is None:
                            raise PersistenceValidationError()
                        if type(outcome) is ProductAccountingPause:
                            outcome.require_pause(claim, start.automatic_plan)
                        elif type(outcome) is ProductPhaseProgress:
                            outcome.require_authentication_pause(
                                claim, start.automatic_plan
                            )
                        else:
                            raise PersistenceValidationError()
                        # The committed handoff already fenced this worker and
                        # preserved its task, results, reservations and clocks.
                        # Stop renewal without closing the unfinished product.
                        paused = True
                        finished.set()
                except RootReservationParked:
                    # Reconciliation transfers the original unexpired reservation
                    # only after this lease ends. Do not close the product.
                    paused = True
                    finished.set()
                except (
                    PersistenceConflictError,
                    PersistenceNotFoundError,
                    PersistenceValidationError,
                    SessionAuthorizationRequired,
                    ResearchCostUnavailable,
                ) as error:
                    if start is None:
                        reason: Literal[
                            "input_unavailable", "permission", "plan_changed"
                        ] = (
                            "input_unavailable"
                            if isinstance(error, PersistenceNotFoundError)
                            else "permission"
                            if isinstance(
                                error,
                                (SessionAuthorizationRequired, ResearchCostUnavailable),
                            )
                            else "plan_changed"
                        )
                        await self._reject_unused(claim, reason)
                    else:
                        _LOG.warning(
                            "Product execution stopped before complete acceptance."
                        )
                finally:
                    if (
                        start is not None
                        and not start.replayed
                        and not self._stopping
                        and not paused
                    ):
                        # Shutdown leaves the finite lease/checkpoint to recovery.
                        # Operation has drained its workers; SQL independently
                        # refuses closure while any owned paid work is unfenced.
                        with observe_product_database("close_unfinished"):
                            await await_owned(
                                lambda: await_worker(
                                    partial(
                                        self._requests.close_unfinished, claim.context
                                    )
                                ),
                                check_cancelled=False,
                            )
        except asyncio.CancelledError:
            cancelled.set()
            if not self._stopping:
                _LOG.warning(
                    "Product task %s execution cancelled; inspect committed outcome.",
                    claim.lease.request_id,
                )
        except Exception as error:
            # Includes unknown claim/start/publication/close commits. Never
            # repeat the product, release risk locally, or declare it stopped.
            _LOG.warning(
                "Product task %s outcome requires stored recovery (%s).",
                claim.lease.request_id,
                type(error).__name__,
            )
        finally:
            finished.set()
            if heartbeat is not None:
                await await_owned(lambda: heartbeat, check_cancelled=False)

    async def quiesce(self) -> None:
        self._bound()
        self._stopping = True
        self._wake.set()
        runner = self._runner
        if runner is not None:
            await await_owned(lambda: runner, check_cancelled=False)

    async def _close(self) -> None:
        await self.quiesce()
        tasks = tuple(self._active)
        for task in tasks:
            self._active[task].set()
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def aclose(self) -> None:
        self._bound()
        if self._closing is None:
            self._closing = asyncio.create_task(self._close(), context=Context())
        closing = self._closing
        await await_owned(lambda: closing, check_cancelled=False)
