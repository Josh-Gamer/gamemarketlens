"""SC21 request ownership; replay and status never dispatch new paid work."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from functools import partial
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.daily_product_usage import ProductAttempt, ProductStage
from game_market_intel.research_reports.models import ResearchObject
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.owned_product_report_phases import (
    OwnedProductReportPhases,
)
from game_market_intel.services.owned_product_request import (
    OwnedProductRequestService,
    ProductStart,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.storage.persistence_errors import PersistenceConflictError


class ProductStageStatus(Closed):
    stage: ProductStage
    state: Literal[
        "pending", "running", "output_received", "complete", "failed", "uncertain"
    ]


class ProductStatus(Closed):
    """No provider IDs, private inputs, permission grants or accounting internals."""

    request_id: UUID
    state: Literal["running", "completed", "partial", "failed"]
    report_id: str | None
    created_at: datetime
    closed_at: datetime | None
    stages: tuple[ProductStageStatus, ...]


def product_status(attempt: ProductAttempt) -> ProductStatus:
    return ProductStatus(
        request_id=attempt.attempt_id,
        state=(
            "completed"
            if attempt.result is not None
            else "running"
            if attempt.closed_at is None
            else "partial"
            if attempt.original is not None
            else "failed"
        ),
        report_id=attempt.original.report_id if attempt.original else None,
        created_at=attempt.created_at,
        closed_at=attempt.closed_at,
        stages=tuple(
            ProductStageStatus(
                stage=row.stage,
                state=(
                    "uncertain"
                    if row.reconciled_at is not None
                    else "complete"
                    if row.state == "native_language"
                    or (row.state == "settled" and attempt.result is not None)
                    else "output_received"
                    if row.state == "settled"
                    else "pending"
                    if row.state == "planned"
                    else "running"
                    if row.state in {"claimed", "dispatched"}
                    else "uncertain"
                    if row.state == "uncertain"
                    else "failed"
                ),
            )
            for row in attempt.stages
        ),
    )


def product_request_context(
    owner: UUID, request_id: UUID, route: str, request: BaseModel
) -> ProductExecutionContext:
    # Validated semantic input only. Hashes are durable; private request bodies
    # are not copied into the journal or a browser persistence envelope.
    document = {
        "version": "research-product-request-v1",
        "route": route,
        "request": request.model_dump(mode="json"),
    }
    canonical = json.dumps(
        document,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return ProductExecutionContext(
        owner, request_id, hashlib.sha256(canonical).hexdigest()
    )


def product_status_response(attempt: ProductAttempt) -> Response:
    status = product_status(attempt)
    return Response(
        json.dumps(
            {
                "data": {
                    "operation": "research_product_status",
                    **status.model_dump(mode="json"),
                },
                "warnings": [],
                "errors": [],
            },
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ),
        status_code=202 if attempt.closed_at is None else 200,
        media_type="application/json",
        headers=dict(common.SECURITY_HEADERS),
    )


@dataclass(frozen=True, slots=True, repr=False)
class ProductPreparation:
    """Server-resolved input; never an alternative source or session grant."""

    language: ReportLanguage | None
    strategy_enabled: bool
    selected: ResearchObject | None = None


class ProductSubmissionBusy(RuntimeError):
    """This HTTP submission never entered its operation; prior tasks are unknown."""


# Bounded short HTTP ingress, separate from durable capacity and execution slots.
# The 1-CPU probe accepted 20 requests in 7.174s. Two active checks plus at most
# 22 waiting inputs bound the backlog near that observed 8s throughput. Waiting
# beyond 8s is refused; this is not a guarantee that every input fits or starts.
# These are offline candidates; production adoption needs separate approval.
SUBMISSION_LIMIT = 24
SUBMISSION_WAIT_SECONDS = 8.0


@dataclass(frozen=True, slots=True, repr=False)
class BffProductRuntime:
    requests: OwnedProductRequestService
    completion: OwnedProductCompletionService
    jobs: OwnedProductJobService | None = None
    # Existing tasks remain readable/cancellable when new queue work is disabled.
    retained_jobs: OwnedProductJobService | None = None
    report_phases: OwnedProductReportPhases | None = None
    _admission_slots: asyncio.Semaphore = field(
        default_factory=lambda: asyncio.Semaphore(2), repr=False, compare=False
    )

    _submission_slots: asyncio.Semaphore = field(
        default_factory=lambda: asyncio.Semaphore(2), repr=False, compare=False
    )

    _submission_pending: set[object] = field(
        default_factory=set, repr=False, compare=False
    )

    async def submit_response(
        self, operation: Callable[[], Awaitable[Response]]
    ) -> Response:
        try:
            return await self.submit(operation)
        except ProductSubmissionBusy:
            from game_market_intel.api.bff_product_job_response import (
                submission_busy_response,
            )

            return submission_busy_response()

    async def submit[T](self, operation: Callable[[], Awaitable[T]]) -> T:
        """Finish one short submission before later submitters enter its phases.

        Hold across authentication, atomic admission and response authorization.
        Nested DB checks use admit() and drain before cancellation releases this
        gate. No model/source execution, reads or cancellation belong in it.
        """
        if self.jobs is None:
            raise RuntimeError("Product queue admission is unavailable.")
        if len(self._submission_pending) >= SUBMISSION_LIMIT:
            raise ProductSubmissionBusy()
        ticket = object()
        self._submission_pending.add(ticket)
        try:
            try:
                async with asyncio.timeout(SUBMISSION_WAIT_SECONDS):
                    await self._submission_slots.acquire()
            except TimeoutError:
                raise ProductSubmissionBusy() from None
            try:
                # The ingress timeout never cancels an operation that has begun.
                return await operation()
            finally:
                self._submission_slots.release()
        finally:
            self._submission_pending.remove(ticket)

    async def admit[T](self, operation: Callable[[], T]) -> T:
        """Bound short submission checks without occupying worker threads in wait.

        These two slots are neither durable queue capacity nor model execution
        slots. Reads, cancellation and background execution do not use them.
        SQL still owns atomic admission across processes; no permission is cached.
        Cancellation while waiting issues no work; once started, await_worker
        drains the transaction before this slot is released.
        """
        if self.jobs is None:
            raise RuntimeError("Product queue admission is unavailable.")
        async with self._admission_slots:
            return await common.await_worker(operation)

    async def execute(
        self,
        context: ProductExecutionContext,
        *,
        language: ReportLanguage | None,
        strategy_enabled: bool,
        operation: Callable[[ProductStart], Awaitable[Response]],
        prepare: Callable[[], Awaitable[ProductPreparation]] | None = None,
    ) -> Response:
        selected = None
        if prepare is not None:
            # A consumed one-use continuation need not still exist for replay.
            # Inspect only owned durable state before looking at its transient
            # authority. begin() repeats the check under its canonical lock.
            prior = await common.await_worker(
                partial(self.requests.read, context.owner_user_id, context.attempt_id)
            )
            if prior is not None:
                if (
                    prior.request_sha256 != context.request_sha256
                    or prior.kind != "report"
                ):
                    raise PersistenceConflictError()
                return product_status_response(prior)
            prepared = await prepare()
            language, strategy_enabled = prepared.language, prepared.strategy_enabled
            selected = prepared.selected
        try:
            start = await common.await_worker(
                partial(
                    self.requests.begin,
                    context,
                    language=language,
                    strategy_enabled=strategy_enabled,
                    selected=selected,
                )
            )
        except Exception as error:
            from game_market_intel.api.bff_product_admission import (
                product_admission_refusal,
            )

            refused = product_admission_refusal(error)
            if refused is None:
                raise
            return refused
        if start.replayed:
            return product_status_response(start.attempt)
        with product_execution_scope(context):
            try:
                response = await operation(start)
            finally:
                # Paid workers must have drained before their caller exits.
                # SQL refuses closure if any exact linked operation is unfenced.
                final = await common.await_owned(
                    lambda: common.await_worker(
                        partial(self.requests.close_unfinished, context)
                    ),
                    check_cancelled=False,
                )
        if response.status_code in (401, 403):
            return response
        # An explicit status does not change the historical response body.
        # Reading the owned request after reconnect obtains this same state.
        response.headers["X-GML-Product-Request"] = str(final.attempt_id)
        response.headers["X-GML-Product-State"] = product_status(final).state
        return response
