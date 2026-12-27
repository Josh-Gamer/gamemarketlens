"""Send one permitted request, or read one permitted pending response.

The only live client factory is the existing BFF research client. It owns
the fixed endpoint, credential, no-redirect policy and zero retries. The
caller owns the lease and separately checks the registration, full sequence
and authority. No external calls are scheduled by importing this module.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Literal, Protocol, get_args, runtime_checkable
from uuid import UUID, uuid4

import httpx
from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI
from pydantic import Field

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
    read_bounded_response,
)
from game_market_intel.research_reports.automatic_model_recovery import (
    RECOVERY_HTTP_SECONDS,
    ResponseLookupMissing,
    ResponseLookupUnavailable,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.cost_provider import (
    MODEL_DISPATCH_MINIMUM_SECONDS,
    MODEL_RESPONSE_SECONDS,
)
from game_market_intel.research_reports.model_execution import ModelExecutionObservation
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    PanelRule,
    public_rule,
)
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
from game_market_intel.services.experiment_panel_wire import (
    BlindBudget,
    BlindResponses,
)
from game_market_intel.services.experiment_panel_wire import (
    reason as blind_reason,
)
from game_market_intel.services.experiment_timing import (
    Phase,
    StopCause,
    Timing,
    margin,
    outcome,
    request_reference,
    stop_cause,
)
from game_market_intel.sources.database_failure_diagnostics import (
    database_failure_label,
    database_failure_state,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceError,
    PersistenceUnavailableError,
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
            stop_cause("binding_mismatch")
            raise ValueError("Unverified transport receipt.")


class Reviewed(Confirmation):
    """Local observation cutoff. The original database deadline still applies."""

    audit_until: datetime

    def require_live(self, now: datetime) -> None:
        require_utc(self.audit_until)
        require_utc(now)
        if not self.checked <= now < self.audit_until:
            stop_cause("clock_reversal" if now < self.checked else "review_expired")
            raise PermissionError("Expired independent dispatch review.")


@dataclass(frozen=True)
class ContactWindow:
    """Reserve the observed cost of the read/authorize/confirm path before commit."""

    started: datetime
    observed_until: datetime
    lease: datetime
    deadline: datetime
    dispatched: datetime | None
    blind: BlindBudget | None = None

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
        if self.blind is not None:
            self.blind.allowance(now + slack, self.deadline)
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
            stop_cause(
                "clock_reversal"
                if now < self.started
                else "lease_margin"
                if reason == "remaining_lease"
                else "deadline_margin"
            )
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


@runtime_checkable
class _CommittedContact(Protocol):
    def match(
        self,
        identifier: UUID,
        result: experiment_observation.Observation,
        final: str | None,
    ) -> experiment_observation.Match: ...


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


def _reason(error: BaseException) -> str:
    if isinstance(error, SessionAuthorizationRequired):
        return "session"
    if isinstance(error, PermissionError):
        return "permission"
    if isinstance(error, PersistenceUnavailableError):
        return "unavailable"
    if isinstance(error, ResponseLookupMissing):
        return "lookup_missing"
    if isinstance(error, ResponseLookupUnavailable):
        # GET deliberately suppresses the SDK exception. Only its immediate
        # typed transport failure is evidence. Never inspect messages or bodies.
        source = error.__cause__ or error.__context__
        if not isinstance(
            source,
            (
                APIConnectionError,
                APIStatusError,
                httpx.TransportError,
                TimeoutError,
                ConnectionError,
            ),
        ):
            return "unknown"
        error = source
    if label := blind_reason(error):
        return label
    if isinstance(error, APITimeoutError):
        source = error.__cause__
        if isinstance(source, httpx.ConnectTimeout):
            return "connect_timeout"
        if isinstance(source, httpx.ReadTimeout):
            return "read_timeout"
        if isinstance(source, httpx.WriteTimeout):
            return "write_timeout"
        if isinstance(source, httpx.PoolTimeout):
            return "pool_timeout"
        return "timeout"
    if isinstance(error, (APIConnectionError, ConnectionError)):
        return "connection"
    if isinstance(error, APIStatusError):
        return "provider_status"
    if isinstance(error, ValueError):
        return "validation"
    return outcome(error)


@dataclass
class _Step:
    """One local step. Capture first failure before transaction cleanup unwinds."""

    cause: StopCause | None = None
    first: int | None = None
    phase: Phase | None = None
    reason: str = "unknown"
    detail: str = "none"
    commit: str = "unobserved"
    database: str | None = None
    sqlstate: str | None = None

    def finish(self, phase: Phase, error: BaseException | None) -> None:
        if self.first is not None or type(phase) is not str:
            return
        if phase not in get_args(Phase.__value__):
            return
        if phase == "model_commit":
            # A failed commit may already have reached the server. Never infer
            # rollback, delivery or a new dispatch opportunity from this log.
            self.commit = "ack" if error is None else "unknown"
            self.detail = "commit_" + self.commit
        elif phase in ("model_gate", "before_sql", "model_sql", "precommit"):
            self.commit = "not_attempted"
            if error is not None:
                self.detail = phase
        if error is None:
            return
        # Authenticated UoW entry can replace a session refusal with a translated
        # rollback/close error. Preserve only direct evidence before command SQL.
        if (
            phase == "model_unit"
            and self.commit in ("unobserved", "not_attempted")
            and isinstance(error, PersistenceError)
            and error.__cause__ is None
            and isinstance(error.__context__, SessionAuthorizationRequired)
        ):
            error = error.__context__
            self.commit = "not_attempted"
            self.detail = "session_entry"
        # Keep no exception, traceback, SQL or request object. Object identity
        # distinguishes propagation from a second failure and is never logged.
        self.first = id(error)
        self.phase = phase
        self.reason = _reason(error)
        if self.reason == "failed" and self.cause in (
            "session",
            "permission",
            "unavailable",
        ):
            self.reason = self.cause
        self.sqlstate = database_failure_state(error)
        self.database = database_failure_label(error)
        if self.sqlstate == "57014":
            # The code also covers explicit cancellation, not only timeouts.
            self.database = "query_cancelled"

    def category(self) -> str:
        return "unknown" if self.reason in ("failed", "validation") else self.reason


@dataclass
class _ContactTiming(Timing):
    """Track sequential local steps independently of nested SQL and margin samples.

    A return is local evidence only. In particular model_issue is registration,
    model_confirm is a pre-send check and model_wire is a transport attempt.
    No diagnostic can prove delivery or authorize a retry or release.
    """

    last: Phase | None = None
    current: Phase = "model_eligibility"
    model: _Step = field(default_factory=_Step, init=False)
    last_tx_ack: Phase | None = None
    last_write_ack: Phase | None = None
    first_stop: Phase | None = None

    def _remember_commit(self) -> None:
        if self.model.commit == "ack":
            self.last_tx_ack = self.current
            # authorized and matches also commit, but only read the journal.
            if self.current in (
                "model_issue",
                "model_confirm",
                "model_seen",
                "model_settle",
            ):
                self.last_write_ack = self.current

    def step(self, phase: Phase) -> AbstractContextManager[None]:
        self._remember_commit()
        self.last, self.current = self.current, phase
        self.model = _Step()
        return self.measure(phase)

    def stop(
        self,
        attempt: int,
        error: BaseException | None,
        *,
        pending: bool = False,
    ) -> None:
        previous = self.first_stop
        if previous == self.current:
            return
        if previous is None:
            self.first_stop = self.current
        try:
            slot = self.slot if type(self.slot) is int and 1 <= self.slot <= 41 else 0
            step = self.model
            if error is not None and step.first is None:
                step.finish(self.current, error)
            later = error is not None and step.first != id(error)
            self._remember_commit()
            if previous is not None:
                # A lost acknowledgement may have been reconciled before a
                # second failure. Neither event supersedes the ballot finding.
                logging.getLogger(__name__).warning(
                    "study_model_followup first_stop=%s next_stop=%s stage=%s "
                    "reason=%s commit=%s secondary=%s request_id=%s",
                    previous,
                    self.current,
                    step.phase or self.current,
                    step.reason,
                    step.commit,
                    _reason(error) if later and error is not None else "none",
                    request_reference(),
                )
                return
            logging.getLogger(__name__).warning(
                "study_model_stop slot=%d contact=%s last_ok=%s first_stop=%s "
                "detail=%s reason=%s database=%s sqlstate=%s "
                "stage=%s cause=%s commit=%s last_tx_ack=%s last_write_ack=%s "
                "secondary=%s request_id=%s",
                slot,
                "poll" if attempt else "create",
                (self.last or "none") if error is not None else self.current,
                self.current if error is not None else "model_status",
                step.detail,
                step.reason
                if error is not None
                else ("poll_limit" if pending else "unresolved"),
                step.database,
                step.sqlstate,
                step.phase or "model_status",
                step.cause or step.database or step.category(),
                step.commit,
                self.last_tx_ack,
                self.last_write_ack,
                _reason(error) if later and error is not None else "none",
                request_reference(),
            )
        except Exception:
            # Diagnostics must never alter the uncertainty or mask cancellation.
            return


def _rejection(result: experiment_observation.Observation) -> None:
    """A local validation event before persistence, never a settlement receipt."""
    try:
        reply = result.document
        if result.state != "invalid" or not reply or not reply.failure:
            return
        rule = reply.failure.code
        if type(rule) is str and (
            rule in get_args(PanelRule.__value__) or rule == "provider_terminal"
        ):
            logging.getLogger(__name__).warning(
                "study_panel_rejected stage=model_result reason=%s "
                "settlement=not_attempted request_id=%s",
                public_rule(rule),
                request_reference(),
            )
    except Exception:
        return


def _now() -> datetime:
    """UTC clock for the transport fence."""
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
    blind: BlindBudget | None = None,
) -> Outcome:
    """Execute one step. Never resume a wire call from an old dispatch marker.

    An exception before, during or after a commit may leave an outstanding
    operation. Independently reconcile before considering any further work.
    No raw provider or storage error is safe to relay to the caller.
    """
    timing = _ContactTiming(0)
    try:
        # One public timing bucket for all blind reviewers and rulings. The
        # operation, journal and fee checks retain the actual private position.
        slot = action.proposal.slot
        timing.slot = 24 if 24 <= slot <= 41 else slot
        with timing.turn(), timing.measure("model_turn"):
            return _once(
                port,
                transport,
                action,
                attempt,
                policy,
                panel,
                authorize,
                clock,
                timing,
                blind,
            )
    except BaseException as error:
        timing.stop(attempt, error)
        if not isinstance(error, Exception):
            raise
        return "unknown"


def _guard(
    clock: Callable[[], datetime],
    checked: datetime,
    observed: datetime,
    bound: datetime,
) -> Callable[[], None]:
    """Recheck at actual HTTP handoff, never extend a lease over SDK setup."""

    def check() -> None:
        instant = clock()
        require_utc(instant)
        if (
            not checked <= observed <= instant < bound
            or instant.date() != checked.date()
            or instant - checked > timedelta(seconds=5)
        ):
            stop_cause("deadline_margin")
            raise PermissionError("Expired dispatch approval.")

    return check


def _once(
    port: Port,
    transport: Transport,
    action: Action,
    attempt: int,
    policy: ResearchCostPolicy,
    panel: DispatchPanel | None,
    authorize: Callable[[], None],
    clock: Callable[[], datetime],
    timing: _ContactTiming | None = None,
    blind: BlindBudget | None = None,
) -> Outcome:
    p = action.proposal
    if timing is None:
        timing = _ContactTiming(p.slot)
    req = p.request
    if (
        type(attempt) is not int
        or not 0 <= attempt <= 30
        or action.kind != ("bound" if attempt else "reserved")
        or req is None
        or (p.slot > 23) != (panel is not None)
        or (attempt and panel is not None)
        or (blind is not None and panel is None)
        or (isinstance(transport, BlindResponses) and blind is None)
        or (blind is not None and isinstance(transport, Responses))
    ):
        raise ValueError("Not an eligible transport step.")
    with timing.step("model_auth"):
        authorize()
        policy.check_execution()
        if panel is not None:
            require_dispatch(panel, synthetic=policy.synthetic)
            if policy.synthetic and isinstance(transport, (Responses, BlindResponses)):
                raise PermissionError("Use an isolated transport for tests.")
    with timing.step("model_read"):
        before = port.read()
    with timing.step("model_prior_binding" if attempt else "model_reservation"):
        if (
            before.ticket.stopped is not None
            or (panel is not None and panel.key != before.ticket.binding)
            or compare(before, p, policy) != action
            or p.position != before.position
        ):
            stop_cause(
                "ticket_stopped" if before.ticket.stopped else "binding_mismatch"
            )
            raise ValueError("Stale transport step.")
    with timing.step("model_request"):
        # Freeze bytes independently of any mutable reference during database I/O.
        prepared = p.content
        request = Request.model_validate_json(prepared)
        request.cost(policy, p.operation, p.slot)
        identifier = uuid4()
    with timing.step("model_issue_auth"):
        authorize()
        if blind is not None:
            blind.allowance(clock(), before.ticket.deadline)
    with timing.step("model_issue"):
        head = port.issue(action, attempt, identifier)
    with timing.step("model_issue_readback"):
        after = port.read()
    with timing.step("model_issue_check"):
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
            stop_cause("binding_mismatch")
            raise ValueError("Dispatch readback mismatch.")
    with timing.step("model_confirm_auth"):
        authorize()
    with timing.step("model_confirm"):
        confirmation = port.confirm(sending, attempt, identifier)
    with timing.step("model_confirm_check"):
        confirmation.verify(after, sending, attempt, identifier)
    with timing.step("model_fence_auth"):
        authorize()
    with timing.step("model_fence"):
        observed = time.monotonic()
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
        ):
            stop_cause(
                "clock_reversal" if now < confirmation.checked else "deadline_margin"
            )
            raise ValueError("Expired or changed contact.")
        if prepared != p.content:
            stop_cause("binding_mismatch")
            raise ValueError("Expired or changed contact.")
    with timing.step("model_wire"):
        if confirmation.response_id is None:
            seconds, room = (
                blind.window(now, confirmation.deadline)
                if blind is not None
                else (min(30.0, left), left)
            )
            if isinstance(transport, BlindResponses):
                if (
                    blind is None
                    or blind.send_until is None
                    or not isinstance(confirmation, Reviewed)
                ):
                    raise PermissionError("Unfenced review.")
                bound = min(
                    blind.send_until,
                    blind.until,
                    confirmation.audit_until,
                    confirmation.deadline,
                )
                transport.arm(
                    _guard(clock, confirmation.checked, now, bound),
                    until=observed + room,
                    task=after.ticket.ticket,
                    contact=identifier,
                )
            raw = transport.create(p.operation, request.envelope, seconds)
        else:
            raw = transport.retrieve(
                identifier, confirmation.response_id, min(RECOVERY_HTTP_SECONDS, left)
            )
    with timing.step("model_result"):
        result = experiment_observation.inspect(
            after, sending, raw, policy, panel=panel
        )
        del raw
        if panel is not None:
            _rejection(result)
    lost_ack = False
    try:
        with timing.step("model_seen"):
            port.seen(sending, identifier, result.remote)
    except (ConnectionError, TimeoutError, PersistenceUnavailableError) as error:
        # Never repeat a write. A different transaction must attest to the
        # exact terminal observation still in memory, including its fingerprint.
        if (
            panel is None
            or result.state not in ("answered", "invalid")
            or not isinstance(port, _CommittedContact)
        ):
            raise
        timing.stop(attempt, error)
        lost_ack = True
    if result.state == "unknown" or (attempt == 30 and result.state == "pending"):
        timing.stop(attempt, None, pending=result.state == "pending")
        return "unknown"
    with timing.step("model_seen_readback"):
        confirmed: Journal | experiment_observation.Match
        if lost_ack:
            if not isinstance(port, _CommittedContact):
                raise ValueError("Missing independent contact check.")
            confirmed = port.match(identifier, result, None)
            if not isinstance(confirmed, experiment_observation.Match):
                raise ValueError("Missing independent contact proof.")
        else:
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
    with timing.step("model_settle_prepare"):
        bill, document = result.settlement(confirmed)
    with timing.step("model_settle"):
        final = port.complete(sending, identifier, bill, document)
    with timing.step("model_settle_readback"):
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
