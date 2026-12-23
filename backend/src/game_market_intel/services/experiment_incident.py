"""Restricted review of an unobserved comparison token after withdrawal.

This produces only an append-only finding. It cannot settle an HTTP slot,
open a window, issue another token, or restart a paid operation. The trusted
reader independently authenticates external evidence and the original books.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Record,
    audit_budget,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_capacity import cost
from game_market_intel.research_reports.quality_pair.experiment_recovery import (
    Closure,
    lineage,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    CALLS,
    Trace,
    group,
    schedule,
)
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_review_books import RecheckBooks, RecoveryBooks, ReviewBooks
from .experiment_sealed_books import SealedBooks


class Incident(Frozen):
    """Original immutable scope. No credential, output, URL or payment data."""

    batch: Hash
    application: Hash
    closure: Closure
    trace: Hash
    sample: UUID
    permit: UUID
    slot: int = Field(strict=True, ge=17, le=37)
    issued: datetime
    failed: datetime
    ledger: Hash

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Finding(Frozen):
    incident: Hash
    application: Hash
    basis: Literal["issuer-no-grant", "issuer-invalid", "independent-no-egress"]
    covers_from: datetime
    covers_until: datetime
    effective: datetime
    verified: datetime
    reference: Hash
    review: Hash

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


@dataclass(frozen=True, repr=False)
class Readback:
    """Custodian inputs, never accepted from a client or a log message."""

    now: datetime
    until: datetime
    incident: Hash
    approved: Hash
    registration: Registration
    trace: Trace
    records: tuple[Record, ...]
    custody: tuple[Hash, ...]
    policy: ResearchCostPolicy
    ordinary: dict[UUID, int]
    day: Hash | None
    third: Record | None = None
    review_books: ReviewBooks | None = None
    recovery_books: RecoveryBooks | None = None
    recheck_books: RecheckBooks | None = None
    sealed_books: SealedBooks | None = None


class Archive(Protocol):
    """Fresh reads. Append once per permit with atomic review and expiry check."""

    def independent(self, permit: UUID) -> Readback: ...

    def append_once(self, permit: UUID, finding: Finding) -> None: ...

    def read(self, permit: UUID) -> Finding | None: ...


def check(event: Incident, finding: Finding, view: Readback) -> None:
    for stamp in (
        event.issued,
        event.failed,
        finding.covers_from,
        finding.covers_until,
        finding.effective,
        finding.verified,
        view.now,
        view.until,
    ):
        require_utc(stamp)
    if (
        Incident.model_validate_json(event.model_dump_json()) != event
        or Finding.model_validate_json(finding.model_dump_json()) != finding
        or event.key != view.incident
        or finding.key != view.approved
        or finding.incident != event.key
        or finding.application != event.application
        or "0" * 64
        in (event.application, event.batch, finding.reference, finding.review)
        or finding.reference == finding.review
        or not finding.covers_from
        <= event.issued
        <= event.failed
        < finding.covers_until
        or not finding.covers_until <= finding.verified <= view.now < view.until
        or not event.issued <= finding.effective <= finding.verified
        or finding.basis == "issuer-invalid"
        and finding.effective < event.failed
    ):
        raise PermissionError("Unapproved or incomplete external evidence.")
    check_history(event, view)


def check_history(event: Incident, view: Readback) -> None:
    """Verify the unresolved history without asserting any issuer finding."""
    closed = event.closure
    reg = view.registration
    order = reg.order
    for stamp in (
        closed.opened,
        closed.stopped,
        event.issued,
        event.failed,
        view.now,
        view.until,
    ):
        require_utc(stamp)
    trace = view.trace
    receipts = trace.receipts
    slot = event.slot
    if (
        Incident.model_validate_json(event.model_dump_json()) != event
        or event.key != view.incident
        or "0" * 64 in (event.application, event.batch, closed.readback)
        or not event.issued <= event.failed <= view.now < view.until
        or closed.lineage != lineage(reg)
        or closed.study != order.rules.study
        or closed.seal != reg.seal
        or closed.opened != order.opens
        or not closed.withdrawn
        or closed.reusable
        or closed.unknown != 1
        or closed.fault != "unknown"
        or closed.assessed
        or closed.reserved
        or not closed.opened <= event.issued < order.closes
        or not event.failed <= closed.stopped <= view.now
        or not event.permit.int
        or trace.key != event.trace
        or trace.owner != order.owner
        or trace.study != closed.study
        or trace.sample != event.sample
        or trace.sample != order.selections[0].sample
        or trace.approval != order.approval
        or len(receipts) != slot
        or CALLS[slot - 1].stage != "token"
        or CALLS[slot - 1] not in schedule(order.rules.maximum_comparisons)
    ):
        raise ValueError("Different closure or uncertain exposure.")
    lost = receipts[-1]
    if (
        lost.call != CALLS[slot - 1]
        or lost.permit != event.permit
        or lost.issued != event.issued
        or lost.complete
        or lost.cost_nano is not None
        or any(v is not None for v in (lost.observed, lost.received, lost.status))
        or closed.usage
        != cost({group(r.call)[0] for r in receipts}, closed.usage.verification)
    ):
        raise ValueError("Expected a single unobserved grant.")
    prior = trace.model_copy(update={"receipts": receipts[:-1]})
    scopes = {r.call: r.scope for r in prior.receipts}
    path = CALLS[: slot - 1]
    if set(scopes) != set(path):
        raise ValueError("Incomplete source history.")
    prior.compare(
        path,
        expected=prior.key,
        bindings=tuple(scopes[CALLS[group(c)[0] - 1]] for c in path),
        seen={event.permit},
        start=closed.opened,
        end=event.issued,
    )
    totals = audit_budget(
        order,
        view.records,
        expected=reg.scope,
        custody=view.custody,
        policy=view.policy,
        budget=reg.budget,
        seal=reg.budget.key,
        day_receipt=view.day,
        ordinary=view.ordinary,
    )
    if (
        totals.receipt != event.ledger
        or totals.unknown
        or totals.held
        or totals.invalid
        or totals.released
        or totals.skipped
        or totals.dispatched != totals.settled
        or totals.dispatched != closed.dispatches
        or totals.spent != closed.posted
        or any(
            r.sample != event.sample
            or r.dispatched is None
            or r.dispatched > event.issued
            for r in view.records
        )
    ):
        raise ValueError("Review the original operations and postings.")


def reconcile(event: Incident, finding: Finding, archive: Archive) -> Hash:
    """Read after uncertainty. Never retry an append or alter execution state."""
    permit = event.permit
    check(event, finding, archive.independent(permit))
    if archive.read(permit) is None:
        try:
            archive.append_once(permit, finding)
        except (ConnectionError, TimeoutError):
            pass
    if archive.read(permit) != finding:
        raise ValueError("Missing or conflicting independent disposition.")
    check(event, finding, archive.independent(permit))
    return finding.key
