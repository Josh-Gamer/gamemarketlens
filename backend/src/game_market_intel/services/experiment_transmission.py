"""Send one permitted request, or read one permitted pending response.

The only live client factory is the existing BFF research client. It owns
the fixed endpoint, credential, no-redirect policy and zero retries. The
caller owns the lease and separately checks the registration, full sequence
and authority. No external calls are scheduled by importing this module.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Literal, Protocol
from uuid import UUID, uuid4

from openai import OpenAI
from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
    read_bounded_response,
)
from game_market_intel.research_reports.automatic_model_recovery import (
    RECOVERY_HTTP_SECONDS,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.cost_provider import (
    MODEL_DISPATCH_MINIMUM_SECONDS,
    MODEL_RESPONSE_SECONDS,
)
from game_market_intel.research_reports.model_execution import ModelExecutionObservation
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Request,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    compare,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
    DispatchPanel,
    require_dispatch,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services import experiment_observation
from game_market_intel.services.experiment_timing import (
    Phase,
    Timing,
    margin,
    transaction,
)


class Confirmation(Frozen):
    operation: UUID
    ordinal: int = Field(strict=True, ge=0, le=30)
    contact: UUID
    head: Hash
    request: Hash
    response_id: str | None = Field(pattern=r"^resp_[A-Za-z0-9_-]{1,160}$", repr=False)
    checked: datetime
    deadline: datetime

    def verify(
        self, journal: Journal, action: Action, attempt: int, identifier: UUID
    ) -> None:
        require_utc(self.checked)
        require_utc(self.deadline)
        row = journal.steps[-1].ledger
        if (
            self.operation != row.operation
            or self.operation != action.proposal.operation
            or self.contact != identifier
            or self.ordinal != attempt
            or self.head != journal.head
            or self.head != action.head
            or self.request != action.proposal.checksum
            or row.dispatched is None
            or self.checked < row.dispatched
            or self.deadline
            != min(
                journal.ticket.deadline,
                row.dispatched + timedelta(seconds=MODEL_RESPONSE_SECONDS),
            )
            or self.checked >= self.deadline
            or (self.response_id is None) != (attempt == 0)
            or (
                sha256(self.response_id.encode()).hexdigest()
                if self.response_id
                else None
            )
            != row.response
            or (not attempt and self.checked.date() != row.dispatched.date())
        ):
            raise ValueError("Unverified transport receipt.")


class Reviewed(Confirmation):
    """Local observation cutoff. The original database deadline still applies."""

    audit_until: datetime

    def require_live(self, now: datetime) -> None:
        require_utc(self.audit_until)
        require_utc(now)
        if not self.checked <= now < self.audit_until:
            raise PermissionError("Expired independent dispatch review.")


@dataclass(frozen=True)
class ContactWindow:
    """Reserve the observed cost of the read/authorize/confirm path before commit."""

    started: datetime
    observed_until: datetime
    lease: datetime
    deadline: datetime
    dispatched: datetime | None

    def require(self, now: datetime, reviewed_until: datetime) -> None:
        for stamp in (
            now,
            reviewed_until,
            self.started,
            self.observed_until,
            self.lease,
            self.deadline,
        ):
            require_utc(stamp)
        # Before issue we have already paid for three authorization checks,
        # a journal read, a full independent review and a transaction checkout.
        # Budget another such pass, plus commit margin. Never extend a review.
        slack = max(timedelta(seconds=3), now - self.started + timedelta(seconds=1))
        limits: dict[Phase, datetime] = {
            "remaining_origin": self.observed_until,
            "remaining_review": reviewed_until,
            "remaining_lease": self.lease,
            "remaining_lane": self.deadline,
        }
        if self.dispatched is None:
            midnight = self.started.replace(hour=0, minute=0, second=0, microsecond=0)
            limits["remaining_day"] = midnight + timedelta(days=1)
            limits["remaining_lane"] -= timedelta(
                seconds=MODEL_DISPATCH_MINIMUM_SECONDS
            )
        else:
            require_utc(self.dispatched)
            if self.dispatched > self.started:
                raise PermissionError("Future creation receipt.")
            limits["remaining_reply"] = self.dispatched + timedelta(
                seconds=MODEL_RESPONSE_SECONDS
            )
        margin("model_elapsed", (now - self.started).total_seconds())
        margin("required_slack", slack.total_seconds())
        reason, end = min(limits.items(), key=lambda pair: pair[1])
        for label, deadline in limits.items():
            margin(
                label,
                (deadline - now).total_seconds(),
                insufficient=label == reason and now + slack >= end,
            )
        if now + slack >= end or now < self.started:  # Fail closed on clock reversal.
            raise PermissionError("Insufficient contact review time.")


class Port(Protocol):
    """Each change returns after commit and each read uses a new snapshot."""

    def read(self) -> Journal: ...
    def issue(self, action: Action, attempt: int, identifier: UUID) -> str: ...
    def confirm(
        self, action: Action, attempt: int, identifier: UUID
    ) -> Confirmation: ...
    def seen(
        self, action: Action, identifier: UUID, remote: ModelExecutionObservation
    ) -> None: ...
    def receipt(
        self,
        identifier: UUID,
        result: experiment_observation.Observation,
        final: str | None,
    ) -> Journal | experiment_observation.Match: ...
    def complete(
        self, action: Action, identifier: UUID, bill: Row, document: bytes
    ) -> str: ...


class Transport(Protocol):
    def create(self, operation: UUID, wire: Row, seconds: float) -> object: ...
    def retrieve(self, identifier: UUID, response: str, seconds: float) -> object: ...


class Responses:
    """The BFF supplies and closes a dedicated client for this one contact."""

    def __init__(self, client: OpenAI) -> None:
        self._lookup = OpenAIResponseLookup(client)
        self._client = client

    def create(self, operation: UUID, wire: Row, seconds: float) -> object:
        deadline = time.monotonic() + seconds
        with self._client.responses.with_streaming_response.create(
            **wire,
            timeout=seconds,
            extra_headers={"X-Client-Request-Id": f"gml-study-{operation}"},
        ) as response:
            return read_bounded_response(
                response.iter_bytes(chunk_size=16384), deadline
            )

    def retrieve(self, identifier: UUID, response: str, seconds: float) -> object:
        return self._lookup.retrieve(response, f"gml-recovery-{identifier}", seconds)


type Outcome = Literal["pending", "unknown", "invalid", "answered"]


def _now() -> datetime:
    return datetime.now(UTC)


def run(
    port: Port,
    transport: Transport,
    action: Action,
    attempt: int,
    policy: ResearchCostPolicy,
    *,
    panel: DispatchPanel | None,
    authorize: Callable[[], None],
    clock: Callable[[], datetime] = _now,
) -> Outcome:
    """Execute one step. Never resume a wire call from an old dispatch marker.

    An exception before, during or after a commit may leave an outstanding
    operation. Independently reconcile before considering any further work.
    No raw provider or storage error is safe to relay to the caller.
    """
    try:
        with Timing(action.proposal.slot).turn(), transaction("model_turn"):
            return _once(
                port, transport, action, attempt, policy, panel, authorize, clock
            )
    except Exception:
        return "unknown"


def _once(
    port: Port,
    transport: Transport,
    action: Action,
    attempt: int,
    policy: ResearchCostPolicy,
    panel: DispatchPanel | None,
    authorize: Callable[[], None],
    clock: Callable[[], datetime],
) -> Outcome:
    p = action.proposal
    req = p.request
    if (
        type(attempt) is not int
        or not 0 <= attempt <= 30
        or action.kind != ("bound" if attempt else "reserved")
        or req is None
        or (p.slot > 23) != (panel is not None)
        or (attempt and panel is not None)
    ):
        raise ValueError("Not an eligible transport step.")
    with transaction("model_auth"):
        authorize()
        policy.check_execution()
        if panel is not None:
            require_dispatch(panel, synthetic=policy.synthetic)
    with transaction("model_read"):
        before = port.read()
    if (
        before.ticket.stopped is not None
        or (panel is not None and panel.key != before.ticket.binding)
        or compare(before, p, policy) != action
        or p.position != before.position
    ):
        raise ValueError("Stale transport step.")
    # Freeze bytes independently of any mutable reference during database I/O.
    prepared = p.content
    request = Request.model_validate_json(prepared)
    request.cost(policy, p.operation, p.slot)
    identifier = uuid4()
    with transaction("model_auth"):
        authorize()
    with transaction("model_issue"):
        head = port.issue(action, attempt, identifier)
    with transaction("model_read"):
        after = port.read()
    sending = compare(after, p, policy)
    if (
        after.ticket != before.ticket
        or after.head != head
        or after.position != p.position
        or not isinstance(sending, Action)
        or sending.kind != ("bound" if attempt else "unknown")
        or after.steps[-1].prepared.content != prepared
        or (attempt and head != action.head)
        or (not attempt and head == action.head)
    ):
        raise ValueError("Dispatch readback mismatch.")
    with transaction("model_auth"):
        authorize()
    with transaction("model_confirm"):
        confirmation = port.confirm(sending, attempt, identifier)
        confirmation.verify(after, sending, attempt, identifier)
    with transaction("model_fence"):
        authorize()
    now = clock()
    require_utc(now)
    if isinstance(confirmation, Reviewed):
        confirmation.require_live(now)
    elif after.references or isinstance(panel, CitedPanel):
        raise PermissionError("Missing independent dispatch review.")
    fence = 5 - (now - confirmation.checked).total_seconds()
    margin("remaining_fence", fence, insufficient=fence < 0 or fence > 5)
    left = (confirmation.deadline - now).total_seconds()

    if (
        left <= 0
        or now < confirmation.checked
        or now - confirmation.checked > timedelta(seconds=5)
        or (
            not attempt
            and (
                now.date() != confirmation.checked.date()
                or left < MODEL_DISPATCH_MINIMUM_SECONDS
            )
        )
        or prepared != p.content
    ):
        raise ValueError("Expired or changed contact.")
    with transaction("model_wire"):
        if confirmation.response_id is None:
            raw = transport.create(p.operation, request.envelope, min(30.0, left))
        else:
            raw = transport.retrieve(
                identifier, confirmation.response_id, min(RECOVERY_HTTP_SECONDS, left)
            )
    with transaction("model_result"):
        result = experiment_observation.inspect(
            after, sending, raw, policy, panel=panel
        )
        del raw
        with transaction("model_seen"):
            port.seen(sending, identifier, result.remote)
    if result.state == "unknown" or (attempt == 30 and result.state == "pending"):
        return "unknown"
    with transaction("model_seen_readback"):
        confirmed = port.receipt(identifier, result, None)
        if isinstance(confirmed, experiment_observation.Match):
            confirmed.verify(result, None)
        elif (
            confirmed.ticket.ticket != after.ticket.ticket
            or confirmed.ticket.binding != after.ticket.binding
            or confirmed.head != head
            or confirmed.position != p.position
            or confirmed.steps[-1].state != "bound"
            or confirmed.steps[-1].ledger.response
            != sha256(result.remote.response_id.encode()).hexdigest()
        ):
            raise ValueError("Unconfirmed observation.")
    if result.state == "pending":
        return "pending"
    bill, document = result.settlement(confirmed)
    with transaction("model_settle"):
        final = port.complete(sending, identifier, bill, document)
    with transaction("model_settle_readback"):
        settled = port.receipt(identifier, result, final)
        if isinstance(settled, experiment_observation.Match):
            settled.verify(result, final)
        elif (
            settled.ticket.ticket != after.ticket.ticket
            or settled.head != final
            or settled.ticket.binding != after.ticket.binding
            or settled.position != p.position
            or settled.steps[-1].reply != result.document
            or settled.steps[-1].ledger.state != result.state
            or settled.steps[-1].ledger.consumed != result.actual
        ):
            raise ValueError("Unconfirmed settlement.")
    return result.state
