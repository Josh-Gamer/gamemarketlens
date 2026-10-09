"""Bounded owner/session isolation around the existing one-use coordinators."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Lock
from typing import Literal
from uuid import UUID
from weakref import WeakSet

from game_market_intel.services.report_regeneration_intents import (
    REGENERATION_INTENT_TTL_SECONDS,
    RegenerationBrowserCapability,
    RegenerationExecutionKind,
    RegenerationIntentBinding,
    RegenerationIntentCoordinator,
    RegenerationIntentIssue,
)
from game_market_intel.services.steam_browser_handoff import (
    ELIGIBILITY_TTL_SECONDS,
    SteamBrowserHandoffCancelRequest,
    SteamBrowserHandoffCoordinator,
    SteamBrowserPairingIssue,
    SteamBrowserResearchComposite,
    SteamBrowserSubmission,
)

MAX_ACTIVE_FLOWS = 32
MAX_TOTAL_FLOWS = 128
type ContinuationPurpose = Literal["initial", "regeneration"]
type _State = Literal["eligibility", "intent", "pairing", "claimed", "terminal"]


class ContinuationUnavailable(Exception):
    def __init__(self, status: int = 409) -> None:
        self.status = status
        super().__init__("The continuation is unavailable or stale.")


class _Clocks:
    def __init__(
        self, monotonic: Callable[[], float], utc: Callable[[], datetime]
    ) -> None:
        self._monotonic = monotonic
        self._utc = utc
        self._last: float | None = None
        self._last_utc: datetime | None = None
        self._failed = False
        self._lock = Lock()

    def read(self) -> tuple[float, datetime]:
        with self._lock:
            if self._failed:
                raise ContinuationUnavailable(503)
            try:
                now, utc = self._monotonic(), self._utc()
                if (
                    type(now) not in (int, float)
                    or not math.isfinite(now)
                    or now < 0
                    or (self._last is not None and now < self._last)
                    or type(utc) is not datetime
                    or utc.tzinfo is None
                    or utc.utcoffset() != UTC.utcoffset(utc)
                    or (self._last_utc is not None and utc < self._last_utc)
                ):
                    raise ValueError
            except Exception:
                self._failed = True
                raise ContinuationUnavailable(503) from None
            self._last, self._last_utc = now, utc
            return now, utc

    def monotonic(self) -> float:
        return self.read()[0]

    def utc(self) -> datetime:
        return self.read()[1]


@dataclass(slots=True, eq=False, repr=False)
class OwnedContinuationFlow:
    owner: UUID | None
    session: UUID | None
    purpose: ContinuationPurpose
    capability: str
    state: _State
    issued: float
    expires: float
    replay_until: float
    opaque_id: str | None = None
    composite: SteamBrowserResearchComposite | None = None
    binding: RegenerationIntentBinding | None = None
    handoff: SteamBrowserHandoffCoordinator | None = None
    intent: RegenerationIntentCoordinator | None = None
    reserved_pairing: bool = False

    def __repr__(self) -> str:
        return "OwnedContinuationFlow()"


class OwnedReportContinuationRegistry:
    """One process, bounded on-access cleanup, no IO and no raw request retention."""

    def __init__(
        self,
        *,
        monotonic_clock: Callable[[], float],
        utc_clock: Callable[[], datetime],
    ) -> None:
        if not callable(monotonic_clock) or not callable(utc_clock):
            raise ValueError("Invalid continuation clocks.")
        self._clocks = _Clocks(monotonic_clock, utc_clock)
        self._records: list[OwnedContinuationFlow] = []
        self._handoffs: WeakSet[SteamBrowserHandoffCoordinator] = WeakSet()
        self._lock = Lock()
        self._closed = False
        self._clocks.read()

    def __repr__(self) -> str:
        return "OwnedReportContinuationRegistry()"

    def new_handoff(self) -> SteamBrowserHandoffCoordinator:
        # Request-local acquisition state, not a reusable grant or pairing.
        self._clocks.read()
        if self._closed:
            raise ContinuationUnavailable(503)
        coordinator = SteamBrowserHandoffCoordinator(
            monotonic_clock=self._clocks.monotonic, utc_clock=self._clocks.utc
        )
        self._handoffs.add(coordinator)
        return coordinator

    def owns_handoff(self, coordinator: SteamBrowserHandoffCoordinator) -> bool:
        return (
            not self._closed
            and type(coordinator) is SteamBrowserHandoffCoordinator
            and coordinator in self._handoffs
        )

    def require_claimed(self, flow: OwnedContinuationFlow) -> None:
        with self._lock:
            self._access()
            if (
                flow not in self._records
                or flow.state != "claimed"
                or flow.owner is None
                or flow.session is None
            ):
                raise ContinuationUnavailable()

    def _access(self) -> float:
        if self._closed:
            raise ContinuationUnavailable(503)
        now = self._clocks.monotonic()
        for record in self._records:
            if record.state not in ("claimed", "terminal") and now >= record.expires:
                self._terminal(record)
        self._records[:] = [
            r for r in self._records if r.state != "terminal" or now < r.replay_until
        ]
        return now

    @staticmethod
    def _terminal(record: OwnedContinuationFlow) -> None:
        record.state = "terminal"
        record.owner = record.session = None
        record.binding = None
        record.composite = None
        record.handoff = None
        record.intent = None
        record.reserved_pairing = False
        record.capability = ""

    def _capacity(self, *, active: bool = True) -> None:
        total = len(self._records) + sum(r.reserved_pairing for r in self._records)
        if total >= MAX_TOTAL_FLOWS or (
            active
            and sum(r.state != "terminal" for r in self._records) >= MAX_ACTIVE_FLOWS
        ):
            raise ContinuationUnavailable(429)

    @staticmethod
    def _identity(owner: UUID, session: UUID) -> None:
        if type(owner) is not UUID or type(session) is not UUID:
            raise ContinuationUnavailable()

    def _find(
        self,
        owner: UUID,
        session: UUID,
        purpose: ContinuationPurpose,
        capability: str,
        opaque_id: str,
        state: _State,
    ) -> OwnedContinuationFlow:
        self._identity(owner, session)
        for record in self._records:
            if (
                record.owner == owner
                and record.session == session
                and record.purpose == purpose
                and record.capability == capability
                and record.opaque_id == opaque_id
                and record.state == state
            ):
                return record
        raise ContinuationUnavailable()

    def _browser_busy(
        self,
        owner: UUID,
        session: UUID,
        purpose: ContinuationPurpose,
        capability: str,
        *,
        exclude: OwnedContinuationFlow | None = None,
    ) -> bool:
        return any(
            r is not exclude
            and r.owner == owner
            and r.session == session
            and r.purpose == purpose
            and r.capability == capability
            and r.state in ("eligibility", "pairing", "claimed")
            for r in self._records
        )

    def retain_initial_eligibility(
        self,
        owner: UUID,
        session: UUID,
        capability: RegenerationBrowserCapability,
        composite: SteamBrowserResearchComposite,
        coordinator: SteamBrowserHandoffCoordinator,
    ) -> None:
        """Called only after actual direct age-gate failure and completion auth."""
        self._identity(owner, session)
        with self._lock:
            now = self._access()
            # Inspect the existing coordinator's immutable grant, without issuing,
            # recreating, extending, or consuming it. No token algorithm is copied.
            if type(coordinator) is not SteamBrowserHandoffCoordinator:
                raise ContinuationUnavailable()
            grant = coordinator._grant
            if (
                grant is None
                or grant.composite != composite
                or now >= grant.expires_monotonic
                or coordinator._monotonic_clock != self._clocks.monotonic
                or coordinator._utc_clock != self._clocks.utc
            ):
                raise ContinuationUnavailable()
            if self._browser_busy(owner, session, "initial", capability):
                raise ContinuationUnavailable(429)
            self._capacity()
            self._records.append(
                OwnedContinuationFlow(
                    owner,
                    session,
                    "initial",
                    capability,
                    "eligibility",
                    grant.expires_monotonic - ELIGIBILITY_TTL_SECONDS,
                    grant.expires_monotonic,
                    grant.expires_monotonic,
                    composite=composite,
                    handoff=coordinator,
                )
            )

    def begin_initial(
        self,
        owner: UUID,
        session: UUID,
        capability: RegenerationBrowserCapability,
        composite: SteamBrowserResearchComposite,
    ) -> SteamBrowserPairingIssue:
        with self._lock:
            self._access()
            self._identity(owner, session)
            record = next(
                (
                    r
                    for r in self._records
                    if (
                        r.owner == owner
                        and r.session == session
                        and r.purpose == "initial"
                        and r.capability == capability
                        and r.state == "eligibility"
                        and r.composite == composite
                    )
                ),
                None,
            )
            if record is None or record.handoff is None:
                raise ContinuationUnavailable()
            try:
                issue = record.handoff.begin(composite)
                self._set_pairing(record, issue)
                return issue
            except Exception:
                self._terminal(record)
                raise ContinuationUnavailable() from None

    def _set_pairing(
        self, record: OwnedContinuationFlow, issue: SteamBrowserPairingIssue
    ) -> None:
        # Coordinator generation/collision and expiry remain authoritative.
        if any(
            r is not record and r.opaque_id == issue.pairing_id for r in self._records
        ):
            raise ContinuationUnavailable()
        assert record.handoff is not None
        pairing = record.handoff._pairing
        if pairing is None or pairing.pairing_id != issue.pairing_id:
            raise ContinuationUnavailable()
        record.opaque_id = issue.pairing_id
        record.issued = pairing.issued_monotonic
        record.expires = record.replay_until = pairing.expires_monotonic
        record.state = "pairing"

    def create_intent(
        self,
        owner: UUID,
        session: UUID,
        binding: RegenerationIntentBinding,
    ) -> RegenerationIntentIssue:
        self._identity(owner, session)
        with self._lock:
            self._access()
            if any(
                r.owner == owner
                and r.session == session
                and r.binding is not None
                and r.binding.parent_report_id == binding.parent_report_id
                and r.state in ("intent", "claimed")
                for r in self._records
            ):
                raise ContinuationUnavailable(429)
            self._capacity()
            coordinator = RegenerationIntentCoordinator(
                monotonic_clock=self._clocks.monotonic, utc_clock=self._clocks.utc
            )
            issue = coordinator.create(binding)
            if any(r.opaque_id == issue.regeneration_intent_id for r in self._records):
                raise ContinuationUnavailable()
            original = coordinator._active[issue.regeneration_intent_id]
            self._records.append(
                OwnedContinuationFlow(
                    owner,
                    session,
                    "regeneration",
                    binding.browser_capability or binding.generation_operation,
                    "intent",
                    original.issued_monotonic,
                    original.expires_monotonic,
                    original.expires_monotonic + REGENERATION_INTENT_TTL_SECONDS,
                    opaque_id=issue.regeneration_intent_id,
                    binding=binding,
                    intent=coordinator,
                )
            )
            return issue

    def describe_direct_intent(
        self, owner: UUID, session: UUID, intent_id: str
    ) -> RegenerationIntentBinding:
        """Inspect frozen planning inputs without consuming one-use authority."""
        with self._lock:
            self._access()
            self._identity(owner, session)
            for record in self._records:
                if (
                    record.owner == owner
                    and record.session == session
                    and record.purpose == "regeneration"
                    and record.opaque_id == intent_id
                    and record.state == "intent"
                    and record.binding is not None
                    and record.binding.execution_kind == "direct"
                    and record.binding.browser_capability is None
                    and record.intent is not None
                ):
                    return record.binding
            raise ContinuationUnavailable()

    def describe_browser_submission(
        self,
        owner: UUID,
        session: UUID,
        purpose: ContinuationPurpose,
        capability: RegenerationBrowserCapability,
        submission: SteamBrowserSubmission,
    ) -> RegenerationIntentBinding | None:
        """Plan only; claim_submission still validates and consumes the token."""
        with self._lock:
            self._access()
            record = self._find(
                owner, session, purpose, capability, submission.pairing_id, "pairing"
            )
            if record.composite != submission.composite or record.handoff is None:
                raise ContinuationUnavailable()
            return record.binding

    def claim_intent(
        self,
        owner: UUID,
        session: UUID,
        intent_id: str,
        execution_kind: RegenerationExecutionKind,
        capability: RegenerationBrowserCapability | None = None,
    ) -> OwnedContinuationFlow:
        with self._lock:
            self._access()
            self._identity(owner, session)
            record = next(
                (
                    r
                    for r in self._records
                    if (
                        r.owner == owner
                        and r.session == session
                        and r.purpose == "regeneration"
                        and r.opaque_id == intent_id
                        and r.state == "intent"
                        and r.binding is not None
                        and r.binding.execution_kind == execution_kind
                        and r.binding.browser_capability == capability
                    )
                ),
                None,
            )
            if record is None or record.intent is None:
                raise ContinuationUnavailable()
            if capability is not None:
                self._capacity(active=False)
                if self._browser_busy(owner, session, "regeneration", capability):
                    raise ContinuationUnavailable(429)
            record.state = "claimed"
            try:
                record.intent.consume(
                    intent_id,
                    execution_kind=execution_kind,
                    browser_capability=capability,
                )
                record.reserved_pairing = capability is not None
                record.intent = None
                return record
            except Exception:
                self._terminal(record)
                raise ContinuationUnavailable() from None

    def begin_regeneration(
        self,
        record: OwnedContinuationFlow,
        composite: SteamBrowserResearchComposite,
    ) -> SteamBrowserPairingIssue:
        with self._lock:
            self._access()
            if (
                record not in self._records
                or record.state != "claimed"
                or not record.reserved_pairing
                or record.binding is None
                or record.binding.browser_capability is None
            ):
                raise ContinuationUnavailable()
            # A validated saved browser parent is the authority here, not a claim
            # that new live age-gate detection occurred.
            coordinator = self.new_handoff()
            coordinator.register_eligibility(composite)
            issue = coordinator.begin(composite)
            new = OwnedContinuationFlow(
                record.owner,
                record.session,
                "regeneration",
                record.capability,
                "pairing",
                0,
                0,
                0,
                composite=composite,
                binding=record.binding,
                handoff=coordinator,
            )
            self._set_pairing(new, issue)
            self._terminal(record)
            self._records.append(new)
            return issue

    def claim_submission(
        self,
        owner: UUID,
        session: UUID,
        purpose: ContinuationPurpose,
        capability: RegenerationBrowserCapability,
        submission: SteamBrowserSubmission,
    ) -> OwnedContinuationFlow:
        with self._lock:
            self._access()
            record = self._find(
                owner, session, purpose, capability, submission.pairing_id, "pairing"
            )
            if record.composite != submission.composite or record.handoff is None:
                raise ContinuationUnavailable()
            # Outer ownership/capability checks precede every lower token access.
            record.state = "claimed"
            try:
                record.handoff.claim_submission(submission)
                return record
            except Exception:
                self._terminal(record)
                raise ContinuationUnavailable() from None

    def cancel(
        self,
        owner: UUID,
        session: UUID,
        purpose: ContinuationPurpose,
        capability: RegenerationBrowserCapability,
        request: SteamBrowserHandoffCancelRequest,
    ) -> None:
        with self._lock:
            self._access()
            record = self._find(
                owner, session, purpose, capability, request.pairing_id, "pairing"
            )
            if (
                record.handoff is None
                or record.composite
                != SteamBrowserResearchComposite.from_request(request)
            ):
                raise ContinuationUnavailable()
            try:
                record.handoff.cancel(request)
            except Exception:
                raise ContinuationUnavailable() from None
            self._terminal(record)

    def finish(self, record: OwnedContinuationFlow) -> None:
        with self._lock:
            if record in self._records and record.state == "claimed":
                self._terminal(record)

    def close(self) -> None:
        with self._lock:
            if any(r.state == "claimed" for r in self._records):
                raise ContinuationUnavailable(503)
            self._closed = True
            for record in self._records:
                self._terminal(record)
            self._records.clear()
