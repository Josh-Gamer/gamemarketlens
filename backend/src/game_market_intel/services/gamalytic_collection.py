"""One scheduled commercial collection, with mandatory durable accounting.

No production factory is installed here. A real caller must provide the shared
Gamalytic scheduler and independently reserved allowance, never a Steam lane or
a local semaphore substituted for the persisted supplier controller.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Protocol

import httpx
from pydantic import SecretStr

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
    GamalyticSourceWindowExpired,
)
from game_market_intel.research_reports.gamalytic_collection_receipt import (
    GamalyticCollectionReceipt,
    GamalyticOrdinaryFailure,
    GamalyticQueueOmission,
    GamalyticTransportFailure,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.services.gamalytic_source_turns import GamalyticSourceScheduling
from game_market_intel.source_scheduling import SourceTurnExpired, SourceWaitRejected
from game_market_intel.sources.gamalytic_detail import (
    GamalyticDetailRequest,
    GamalyticDetailSnapshot,
)
from game_market_intel.sources.gamalytic_detail_source import (
    GamalyticDetailSource,
    GamalyticDetailSourceError,
    GamalyticDetailTransportError,
)


class GamalyticCollectionAccounting(Protocol):
    """Commit acknowledgements against the exact owned row and execution fence.

    Implementation must keep any uncertain dispatch/commit unavailable and let
    owned recovery preserve it. No method is a retry or quota-reset permission.
    """

    @property
    def binding(self) -> GamalyticCollectionBinding: ...
    @property
    def receipt(self) -> GamalyticCollectionReceipt: ...
    def require_current(self) -> None: ...
    async def dispatch(self) -> None: ...
    async def observe(self, observation: CollectionObservation) -> None: ...
    async def publish(self, snapshot: GamalyticDetailSnapshot) -> None: ...
    async def fail(self, reason: GamalyticOrdinaryFailure) -> None: ...
    async def transport_failed(self, reason: GamalyticTransportFailure) -> None: ...
    async def release(self, reason: GamalyticQueueOmission) -> None: ...


async def collect_gamalytic_detail(
    accounting: GamalyticCollectionAccounting,
    *,
    turns: GamalyticSourceScheduling,
    api_key: SecretStr | Callable[[], SecretStr],
    transport: httpx.AsyncBaseTransport | None = None,
    utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    monotonic: Callable[[], float] = time.monotonic,
) -> GamalyticDetailSnapshot | None:
    """Return only persisted evidence, or an acknowledged ordinary source gap.

    Caller owns whole-product closure on cancellation, expired authority, lost
    execution fence or uncertain accounting. Other already saved source evidence
    is not removed. The fixed deadline includes queueing, I/O and publication.
    """
    binding = GamalyticCollectionBinding.model_validate_json(
        accounting.binding.model_dump_json()
    )
    now = utc(utc_clock())
    remaining = (binding.deadline_at - now).total_seconds()
    if now < binding.created_at:
        raise ResearchCostUnavailable()
    if remaining <= 0:
        raise GamalyticSourceWindowExpired(
            "The bound Gamalytic collection window is unavailable."
        )
    deadline = monotonic() + remaining

    def check(request: GamalyticDetailRequest) -> None:
        if (
            request != binding.request
            or accounting.binding != binding
            or accounting.receipt.binding_sha256 != binding.sha256
        ):
            raise ResearchCostUnavailable()
        if utc(utc_clock()) < binding.created_at:
            raise ResearchCostUnavailable()
        if utc(utc_clock()) >= binding.deadline_at or monotonic() >= deadline:
            raise GamalyticSourceWindowExpired(
                "The original Gamalytic execution deadline expired."
            )
        try:
            accounting.require_current()
        except (
            GamalyticDetailSourceError,
            SourceWaitRejected,
            SourceTurnExpired,
        ) as failure:
            raise ResearchCostUnavailable() from failure

    dispatch_acknowledged = False
    response_started = False
    response_acknowledged = False
    journal_pending = False
    source: GamalyticDetailSource | None = None

    async def acknowledge(action: Awaitable[None]) -> None:
        nonlocal journal_pending
        journal_pending = True
        try:
            await action
        except (
            GamalyticDetailSourceError,
            SourceWaitRejected,
            SourceTurnExpired,
        ) as failure:
            # A journal's failure cannot impersonate a supplier or queue outcome.
            raise ResearchCostUncertain() from failure
        # A cancelled/failed acknowledgement stays uncertain even if its commit
        # completed remotely. The turn-expiry handler must never repeat it.
        journal_pending = False

    def check_dispatch(request: GamalyticDetailRequest) -> None:
        check(request)
        turns.require_dispatch(binding)

    async def dispatch(request: GamalyticDetailRequest) -> None:
        nonlocal dispatch_acknowledged
        check_dispatch(request)
        if accounting.receipt.state != "reserved":
            raise ResearchCostUnavailable()
        await acknowledge(accounting.dispatch())
        dispatch_acknowledged = True

    async def observe(observation: CollectionObservation) -> None:
        nonlocal response_started, response_acknowledged
        response_started = True
        await acknowledge(accounting.observe(observation))
        response_acknowledged = True

    check(binding.request)
    if accounting.receipt.state != "reserved":
        # Returned/settled work must be read from storage by the product owner.
        # A missing projection is never authority to repeat a dispatch.
        raise ResearchCostUnavailable()

    async def acquire() -> GamalyticDetailSnapshot | None:
        nonlocal source
        try:
            async with turns.turn(binding):
                check_dispatch(binding.request)
                source = GamalyticDetailSource(
                    binding.request,
                    api_key=api_key() if callable(api_key) else api_key,
                    deadline=deadline,
                    check=check_dispatch,
                    before_dispatch=dispatch,
                    on_response=observe,
                    synthetic=binding.permission.synthetic,
                    transport=transport,
                    utc_clock=utc_clock,
                    clock=monotonic,
                )
                try:
                    snapshot = await source.acquire()
                except GamalyticDetailTransportError as failure:
                    await acknowledge(accounting.transport_failed(failure.reason))
                    return None
                except GamalyticDetailSourceError as failure:
                    code = failure.code
                    if (
                        code == "gamalytic_permission"
                        or code == "gamalytic_request_rejected"
                    ):
                        raise
                    await acknowledge(accounting.fail(code))
                    return None
        except SourceTurnExpired:
            # Only this scheduler's timer may produce an ordinary source gap.
            # Cancellation, expired product authority and uncertain journal
            # acknowledgements remain hard stops, without quota refunds.
            if journal_pending:
                raise
            check(binding.request)
            receipt = GamalyticCollectionReceipt.model_validate_json(
                accounting.receipt.model_dump_json()
            )
            if (
                dispatch_acknowledged
                and not response_started
                and receipt.state == "dispatched"
            ):
                await acknowledge(accounting.transport_failed("gamalytic_timeout"))
                return None
            observation = receipt.observation
            if (
                response_acknowledged
                and receipt.state == "returned"
                and observation is not None
                and observation.status_code not in {400, 401, 403}
            ):
                await acknowledge(accounting.fail("gamalytic_timeout"))
                return None
            raise
        except SourceWaitRejected as failure:
            reason = failure.outcome_reason
            if reason is None or accounting.receipt.state != "reserved":
                raise
            await acknowledge(accounting.release(reason))
            return None
        check(binding.request)
        await acknowledge(accounting.publish(snapshot))
        # Published evidence survives a clock crossing at this final check.
        check(binding.request)
        return snapshot

    timer = asyncio.timeout(remaining)
    try:
        async with timer:
            return await acquire()
    except TimeoutError as failure:
        if not timer.expired() and not isinstance(
            failure, GamalyticSourceWindowExpired
        ):
            raise
        # An interrupted journal acknowledgement is not a known source timeout.
        # The draining executor may have committed it; never send a second write.
        if journal_pending:
            raise ResearchCostUncertain() from failure
        if (
            accounting.binding != binding
            or accounting.receipt.binding_sha256 != binding.sha256
        ):
            raise ResearchCostUnavailable() from failure
        if source is not None and source.pending_observation is not None:
            await observe(source.pending_observation)
        receipt = GamalyticCollectionReceipt.model_validate_json(
            accounting.receipt.model_dump_json()
        )
        if receipt.observation is not None:
            status = receipt.observation.status_code
            if status in {400, 401, 403}:
                raise GamalyticDetailSourceError(
                    "gamalytic_request_rejected"
                    if status == 400
                    else "gamalytic_permission"
                ) from failure
        if accounting.binding != binding or receipt.binding_sha256 != binding.sha256:
            raise ResearchCostUnavailable() from failure
        if (
            not dispatch_acknowledged
            and not response_started
            and receipt.state == "reserved"
        ):
            await acknowledge(accounting.release("source_wait_expired"))
        elif (
            dispatch_acknowledged
            and not response_started
            and receipt.state == "dispatched"
        ):
            await acknowledge(accounting.transport_failed("gamalytic_timeout"))
        elif (
            response_acknowledged
            and receipt.state == "returned"
            and receipt.observation is not None
            and receipt.observation.status_code not in {400, 401, 403}
        ):
            await acknowledge(accounting.fail("gamalytic_timeout"))
        elif receipt.state != "settled":
            # A denial or ambiguous state remains a hard stop.
            raise
        # Completion writes use their existing restricted guards. The enclosing
        # phase must recheck current authority and independently seal the journals.
        return None
