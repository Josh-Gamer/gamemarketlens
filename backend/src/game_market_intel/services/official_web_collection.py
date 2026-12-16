"""Scheduled official-web acquisition with mandatory acknowledged journaling.

This coordinator has no production constructor or fallback. Its accounting owner
must atomically enforce the saved plan, worker/session fence, page rights and
shared money/credit admission. The private journal alone cannot supply that
authority. No supplier usage value settles money or credits here.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Protocol

import httpx
from pydantic import SecretStr

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebReleaseReason,
)
from game_market_intel.services.official_web_source_turns import OfficialWebScheduling
from game_market_intel.source_scheduling import SourceTurnExpired, SourceWaitRejected
from game_market_intel.sources.official_web_source import (
    OfficialWebExecutionExpired,
    OfficialWebSource,
    OfficialWebSourceError,
    WebFailure,
    WebObservation,
    WebRequest,
    WebSnapshot,
)


class OfficialWebAccounting(Protocol):
    """Methods acknowledge committed, exact transitions; uncertainty must stop."""

    @property
    def journal(self) -> OfficialWebCollectionRecord: ...
    def require_current(self) -> None: ...
    async def dispatch(self) -> None: ...
    async def observe(self, observation: WebObservation) -> None: ...
    async def project(self, snapshot: WebSnapshot) -> None: ...
    async def fail(self, reason: WebFailure) -> None: ...
    async def release(self, reason: WebReleaseReason) -> None: ...


async def collect_official_web(
    accounting: OfficialWebAccounting,
    *,
    turns: OfficialWebScheduling,
    api_key: SecretStr | Callable[[], SecretStr],
    transport: httpx.AsyncBaseTransport | None = None,
    utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    monotonic: Callable[[], float] = time.monotonic,
    check_grant: Callable[[], None] | None = None,
) -> WebSnapshot | None:
    """Return acknowledged content or a recorded ordinary gap; never redispatch.

    Cancellation, lease/session/rights failure, uncertain bookkeeping and original
    execution expiry remain hard stops. Their recovery belongs to the product
    owner. One unavailable source must not erase independent saved material.
    """
    initial = OfficialWebCollectionRecord.model_validate_json(
        accounting.journal.model_dump_json()
    )
    binding = initial.binding
    now = utc(utc_clock())
    if now < binding.created_at or initial.state != "reserved":
        raise ResearchCostUnavailable()
    remaining = (binding.deadline_at - now).total_seconds()
    # Even an expired registered call needs an acknowledged unsent release.
    deadline = monotonic() + remaining
    pending = False
    entered = False
    dispatched = False
    source: OfficialWebSource | None = None

    def journal() -> OfficialWebCollectionRecord:
        value = OfficialWebCollectionRecord.model_validate_json(
            accounting.journal.model_dump_json()
        )
        if value.binding != binding:
            raise ResearchCostUnavailable()
        return value

    def check(request: WebRequest) -> None:
        if request != binding.request:
            raise ResearchCostUnavailable()
        journal()
        stamp = utc(utc_clock())
        if stamp < binding.created_at:
            raise ResearchCostUnavailable()
        if stamp >= binding.deadline_at or monotonic() >= deadline:
            raise OfficialWebExecutionExpired("The original web execution expired.")
        try:
            accounting.require_current()
        except (OfficialWebSourceError, SourceWaitRejected, SourceTurnExpired) as error:
            raise ResearchCostUnavailable() from error

    async def acknowledge(
        action: Callable[[], Awaitable[None]],
        expected: Callable[[OfficialWebCollectionRecord], bool],
    ) -> None:
        nonlocal pending
        before = journal()
        pending = True
        try:
            await action()
            after = journal()
            if after.revision != before.revision + 1 or not expected(after):
                raise ResearchCostUncertain()
        except (OfficialWebSourceError, SourceWaitRejected, SourceTurnExpired) as error:
            # Accounting failures may not masquerade as ordinary supplier gaps.
            raise ResearchCostUncertain() from error
        pending = False

    def check_dispatch(request: WebRequest) -> None:
        check(request)
        if check_grant is not None:
            check_grant()
        turns.require_dispatch(binding)

    async def dispatch(request: WebRequest) -> None:
        nonlocal dispatched
        check_dispatch(request)
        if journal().state != "reserved":
            raise ResearchCostUnavailable()
        await acknowledge(
            accounting.dispatch, lambda value: value.state == "dispatched"
        )
        dispatched = True

    async def observe(observation: WebObservation) -> None:
        await acknowledge(
            lambda: accounting.observe(observation),
            lambda value: (
                value.state == "returned" and value.observation == observation
            ),
        )

    async def fail(reason: WebFailure) -> None:
        await acknowledge(
            lambda: accounting.fail(reason),
            lambda value: value.state == "finished" and value.failure == reason,
        )

    async def release(reason: WebReleaseReason) -> None:
        await acknowledge(
            lambda: accounting.release(reason),
            lambda value: value.state == "released" and value.release_reason == reason,
        )

    async def acquire() -> WebSnapshot | None:
        nonlocal entered, source
        try:
            async with turns.turn(binding):
                entered = True
                check_dispatch(binding.request)
                source = OfficialWebSource(
                    binding.request,
                    api_key=api_key() if callable(api_key) else api_key,
                    deadline=deadline,
                    check=check_dispatch,
                    before_dispatch=dispatch,
                    on_response=observe,
                    synthetic=binding.supplier_quote.synthetic,
                    transport=transport,
                    utc_clock=utc_clock,
                    clock=monotonic,
                )
                try:
                    snapshot = await source.acquire()
                except OfficialWebSourceError as error:
                    check(binding.request)
                    await fail(error.code)
                    if error.code in {"web_permission", "web_request_rejected"}:
                        raise
                    return None
        except SourceWaitRejected as error:
            reason = error.outcome_reason
            if entered or pending or reason is None or journal().state != "reserved":
                raise
            check(binding.request)
            await release(reason)
            return None
        except SourceTurnExpired:
            # Only a confirmed turn timeout, outside an uncertain acknowledgement,
            # can become a source gap. Preserve received metadata before failure.
            if pending:
                raise ResearchCostUncertain() from None
            check(binding.request)
            if source is not None and source.pending_observation is not None:
                await observe(source.pending_observation)
            value = journal()
            if not dispatched or value.state not in {"dispatched", "returned"}:
                raise
            status = value.observation.status_code if value.observation else None
            if status not in {None, 200}:
                # Never relabel a retained denial or rate limit as a timeout.
                raise
            await fail("web_timeout")
            return None
        # Network capacity is free before projection persistence and review.
        check(binding.request)
        await acknowledge(
            lambda: accounting.project(snapshot),
            lambda value: value.state == "finished" and value.snapshot == snapshot,
        )
        check(binding.request)
        return snapshot

    timer = asyncio.timeout(max(0.0, remaining))
    try:
        try:
            check(binding.request)
            async with timer:
                return await acquire()
        except (TimeoutError, OfficialWebExecutionExpired) as error:
            if isinstance(error, TimeoutError) and not timer.expired():
                raise
            if pending:
                raise ResearchCostUncertain() from error
            # Late metadata can be retained, never used to resume publication.
            if source is not None and source.pending_observation is not None:
                await observe(source.pending_observation)
            raise OfficialWebExecutionExpired(
                "The original web execution expired."
            ) from error
    except (Exception, asyncio.CancelledError) as failure:
        # A sibling failure may cancel this collector while it waits for a turn.
        # Only an acknowledged, untouched reservation can be released. Never
        # infer zero cost after dispatch or an uncertain accounting operation.
        if pending or dispatched or journal().state != "reserved":
            raise
        closing = asyncio.create_task(release("cancelled_before_dispatch"))
        cancelled = isinstance(failure, asyncio.CancelledError)
        while True:
            try:
                await asyncio.shield(closing)
                break
            except asyncio.CancelledError:
                cancelled = True
                if closing.cancelled():
                    raise
            except Exception as close_error:
                if cancelled:
                    raise asyncio.CancelledError(
                        "Unsent web collection closure requires recovery."
                    ) from close_error
                raise ResearchCostUncertain() from close_error
        if cancelled:
            raise asyncio.CancelledError() from failure
        raise
