"""Conservative application headroom for independent review, never a ticket.

A verified high-water mark plus complete increments, or one later release
under continuous exclusion, can establish a spare slot without a token list.
The evidence authority, not the caller, supplies current pins for the complete
application (including retired workers), its fence, and the append-only journal.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, get_args

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_authentication import Journal
from .experiment_availability import Feature

# A count of zero must be backed by the same independent coverage as any other.
type Count = Annotated[int, Field(strict=True, ge=0)] | None


class Release(Frozen):
    application: Hash
    operation: Hash
    issued: datetime
    verified_active: datetime
    cleared: datetime
    validated: Hash
    confirmed: Hash
    independently_matched: Hash


class Interval(Frozen):
    application: Hash
    journal: Hash
    deployment_set: Hash
    coverage: tuple[Feature, ...]
    fence: Hash
    audit: Hash
    executor: Hash
    reviewer: Hash
    since: datetime
    through: datetime
    until: datetime
    # The bound includes old unknown grants and all late arrivals at the cut.
    upper_at_cut: Count
    later_issues: Count
    in_flight: Count
    reservations: Count
    dependents: Count
    release: Release | None

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Estimate(Frozen):
    maximum_occupied: int | None
    minimum_free: int | None
    blockers: tuple[str, ...]


def estimate(
    interval: Interval,
    register: Journal,
    *,
    current: Hash,
    deployments: Hash,
    exclusive: Hash,
    at: datetime,
    ceiling: int,
) -> Estimate:
    """Check a current, continuously fenced interval, retaining old uncertainty."""
    for instant in (interval.since, interval.through, interval.until, at):
        require_utc(instant)
    if (
        type(ceiling) is not int
        or ceiling <= 0
        or Interval.model_validate_json(interval.model_dump_json()) != interval
        or Journal.model_validate_json(register.model_dump_json()) != register
        or interval.key != current
        or interval.application != register.application
        or interval.journal != register.key
        or interval.deployment_set != deployments
        or interval.fence != exclusive
        or interval.executor == interval.reviewer
        or "0" * 64
        in (
            interval.application,
            deployments,
            exclusive,
            interval.audit,
            interval.executor,
            interval.reviewer,
        )
        or not interval.since <= interval.through <= at < interval.until
        or any(e.at > interval.through for e in register.events)
    ):
        raise ValueError("Stale scope or unverified coverage.")
    required = set(get_args(Feature.__value__))
    if (
        set(interval.coverage) != required
        or len(interval.coverage) != len(required)
        or interval.later_issues is None
        or interval.in_flight is None
        or interval.reservations is None
        or interval.dependents is None
    ):
        return Estimate(
            maximum_occupied=None, minimum_free=None, blockers=("coverage",)
        )

    upper = interval.upper_at_cut
    released = interval.release
    if upper is not None and upper > ceiling:
        raise ValueError("Contradictory capacity.")
    if released is not None:
        for instant in (released.issued, released.verified_active, released.cleared):
            require_utc(instant)
        receipts = (
            released.validated,
            released.confirmed,
            released.independently_matched,
        )
        if (
            released.application != register.application
            or len(set(receipts)) != 3
            or "0" * 64 in (released.operation, *receipts)
            or not (
                released.issued
                <= interval.since
                <= released.verified_active
                < released.cleared
                <= interval.through
            )
            or any(
                e.operation == released.operation and e.phase == "unknown"
                for e in register.events
            )
            or upper == 0
        ):
            raise ValueError("Unusable release evidence.")
        # One distinct active grant issued before the cut. Never deduct another
        # release, let alone turn an unknown operation into a confirmed one.
        upper = (ceiling if upper is None else upper) - 1
    if upper is None:
        return Estimate(
            maximum_occupied=None, minimum_free=None, blockers=("no-upper-bound",)
        )
    # A current fence must also agree with the journal. Do not infer a
    # lifecycle from a later deployment or subtract independently cleared rows.
    last = {e.operation: e.phase for e in register.events}
    pending = sum(
        phase not in ("closed", "cancelled", "rejected", "unknown")
        for phase in last.values()
    )
    later = interval.later_issues
    occupied = upper + later + interval.in_flight + interval.reservations
    unknown = sum(phase == "unknown" for phase in last.values())
    issued = sum(
        e.phase == "issuing" and e.at > interval.since for e in register.events
    )
    if occupied < unknown + pending or later < issued:
        raise ValueError("Journal contradicts independent counts.")
    blocks = []
    if pending or interval.in_flight or interval.reservations or interval.dependents:
        blocks.append("not-drained")
    if occupied >= ceiling:
        blocks.append("no-spare-slot")
    return Estimate(
        maximum_occupied=occupied,
        minimum_free=max(0, ceiling - occupied),
        blockers=tuple(blocks),
    )
