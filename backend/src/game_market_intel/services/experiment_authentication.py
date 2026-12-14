"""Coordinate one-shot application grants without possessing any token.

Only the holder of a separate, reviewed business ticket may propose a turn.
The host must serialize on the application, commit and independently read back
the transition before dispatch. A lost acknowledgement never grants a retry.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Literal, Self, TypeGuard

from pydantic import Field, model_validator

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_availability import Binding, Review, assess
from .research_risk import Dependency

if TYPE_CHECKING:
    from .experiment_lookup import Release

type Phase = Literal[
    "reserved",
    "issuing",
    "granted",
    "validating",
    "validated",
    "querying",
    "observed",
    "cleanup",
    "revoking",
    "closed",
    "rejected",
    "cancelled",
    "unknown",
]

# No grant sharing. A failed validation permits cleanup alone.
_TRANSITIONS: dict[Phase, tuple[Phase, ...]] = {
    "reserved": ("issuing", "cancelled"),
    "issuing": ("granted", "rejected", "unknown"),
    "granted": ("validating", "cleanup", "unknown"),
    "validating": ("validated", "cleanup", "unknown"),
    "validated": ("querying", "cleanup", "unknown"),
    "querying": ("observed", "cleanup", "unknown"),
    "observed": ("revoking", "unknown"),
    "cleanup": ("revoking", "unknown"),
    "revoking": ("closed", "unknown"),
}
_TERMINAL = ("closed", "cancelled", "rejected")
_DISPATCH = ("issuing", "validating", "querying")
_HTTP = (*_DISPATCH, "revoking")
type Send = Literal["issuing", "validating", "querying", "revoking"]


def is_request(phase: Phase) -> TypeGuard[Send]:
    return phase in _HTTP


class Mandate(Frozen):
    """Exact per-operation clearance and independent source accounting pins."""

    binding: Binding
    admission: Hash
    review: Hash
    ticket: Hash
    opens: datetime
    until: datetime
    cleanup_seconds: int = Field(strict=True, gt=0)
    quota: Hash

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Event(Frozen):
    operation: Hash
    mandate: Hash
    phase: Phase
    at: datetime
    receipt: Hash
    # Limit supplied by the issuer and tightened on validation.
    valid_until: datetime | None = None


class Journal(Frozen):
    """Append under a cross-worker compare-and-swap on application and head."""

    application: Hash
    events: tuple[Event, ...]

    @model_validator(mode="after")
    def ordered(self) -> Self:
        """Reject torn or spliced histories before trusting even a closed tail."""
        seen: set[Hash] = set()
        mandates: set[Hash] = set()
        operations: set[Hash] = set()
        last: Event | None = None
        expiry = None
        for event in self.events:
            require_utc(event.at)
            if (
                event.receipt in seen
                or "0" * 64 in (event.mandate, event.operation, event.receipt)
                or last is not None
                and event.at < last.at
            ):
                raise ValueError("Invalid grant history.")
            if event.phase == "reserved":
                if (
                    event.operation in operations
                    or event.mandate in mandates
                    or last is not None
                    and last.phase not in (*_TERMINAL, "unknown")
                ):
                    raise ValueError("Overlapping or repeated reservation.")
                operations.add(event.operation)
                mandates.add(event.mandate)
                expiry = None
            elif (
                last is None
                or last.operation != event.operation
                or last.mandate != event.mandate
                or event.phase not in _TRANSITIONS.get(last.phase, ())
            ):
                raise ValueError("Incomplete grant history.")
            until = event.valid_until
            if (event.phase in ("granted", "validated")) != (until is not None):
                raise ValueError("Missing or unexpected lifetime.")
            if until is not None:
                require_utc(until)
                if until <= event.at or expiry is not None and until > expiry:
                    raise ValueError("Invalid or extended grant lifetime.")
                expiry = until
            seen.add(event.receipt)
            last = event
        return self

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


def _independently_resolved(journal: Journal, review: Review) -> bool:
    # The trusted register retains the original incident and the independently
    # verified finding. Recheck it on every later dispatch, including on restart.
    app = Dependency(resource="application", identity=journal.application)
    for event in journal.events:
        if event.phase != "unknown":
            continue
        op = Dependency(resource="operation", identity=event.operation)
        if not any(
            risk.event == event.receipt
            and risk.kind == "credential-grant"
            and risk.resolution in ("contained", "not-occurred")
            and risk.finding
            and app in risk.impacted
            and op in risk.impacted
            for risk in review.exposures
        ):
            return False
    return True


def dispatch_deadline(
    mandate: Mandate, review: Review, rows: tuple[Event, ...]
) -> datetime:
    """New work must leave time for cleanup under every applicable limit."""
    if review.capacity is None:
        raise PermissionError("No application capacity evidence.")
    return min(
        mandate.until,
        review.expires,
        review.capacity.expires,
        *(e.valid_until for e in rows if e.valid_until is not None),
    ) - timedelta(seconds=mandate.cleanup_seconds)


def transition(
    journal: Journal,
    mandate: Mandate,
    event: Event,
    *,
    previous: Hash,
    expected: Hash,
    review: Review,
    ceiling: int,
    remaining: int,
    release: Release | None = None,
) -> Journal:
    """Produce a candidate successor, never send, confirm or retry a request."""
    target = mandate.binding
    op = target.operation
    at, phase = event.at, event.phase
    for t in (at, mandate.opens, mandate.until):
        require_utc(t)
    if event.valid_until is not None:
        require_utc(event.valid_until)
    if (
        journal.key != previous
        or Journal.model_validate_json(journal.model_dump_json()) != journal
        or Mandate.model_validate_json(mandate.model_dump_json()) != mandate
        or Event.model_validate_json(event.model_dump_json()) != event
        or target.application != journal.application
        or mandate.key != expected
        or mandate.opens >= mandate.until
        or event.mandate != expected
        or event.operation != op
        or "0" * 64 in (mandate.ticket, mandate.admission, mandate.quota, event.receipt)
        or any(e.receipt == event.receipt for e in journal.events)
        or journal.events
        and journal.events[-1].at > at
        or (event.valid_until is not None) != (phase in ("granted", "validated"))
    ):
        raise PermissionError("Stale or foreign application event.")
    last = journal.events[-1] if journal.events else None
    rows = tuple(e for e in journal.events if e.operation == op)
    if phase == "reserved":
        if (
            rows
            or last
            and last.phase not in (*_TERMINAL, "unknown")
            or any(m.binding.operation == op for m in review.history)
        ):
            raise PermissionError("Duplicate or unsettled application turn.")
    elif (
        not rows
        or rows[-1] != last
        or rows[-1].mandate != expected
        or phase not in _TRANSITIONS.get(rows[-1].phase, ())
    ):
        raise PermissionError("Out of sequence or already terminal.")
    if phase in ("reserved", *_DISPATCH):
        state = assess(
            target,
            review,
            expected=target.key,
            current=mandate.review,
            at=at,
            ceiling=ceiling,
        )
        # A fresh operation has no measurement. This is not a health assertion.
        if release is None:
            if not _independently_resolved(journal, review) or (
                state.state,
                state.constraints,
            ) != ("unverified", ("business-unverified",)):
                raise PermissionError("Unresolved grant or insufficient capacity.")
        else:
            # This changes neither the historical incident nor the generic
            # classifier. Only a separate pinned one-lookup release can qualify.
            from .experiment_lookup import Release

            if type(release) is not Release or (state.state, state.constraints) != (
                "unverified",
                ("business-unverified", "capacity", "incident"),
            ):
                raise PermissionError("Unrecognized lookup exception.")
            release.check(journal, mandate, review, at, ceiling, remaining)
        if (
            review.authority != mandate.admission
            or not mandate.opens <= at < dispatch_deadline(mandate, review, rows)
            or type(remaining) is not int
            or remaining < len(_HTTP) - sum(e.phase in _HTTP for e in rows)
        ):
            raise PermissionError("No current grant, time or reserved capacity.")
    if phase == "revoking" and (
        at >= mandate.until or type(remaining) is not int or remaining < 1
    ):
        raise PermissionError("No cleanup authority. Preserve the unresolved grant.")
    if event.valid_until is not None and (
        event.valid_until <= at
        or any(
            e.valid_until is not None and event.valid_until > e.valid_until
            for e in rows
        )
    ):
        raise ValueError("Invalid or extended token lifetime.")
    return Journal(application=journal.application, events=(*journal.events, event))
