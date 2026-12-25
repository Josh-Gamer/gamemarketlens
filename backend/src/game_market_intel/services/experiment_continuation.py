"""One new research lane may cite an immutable, paid common prefix.

The host uses experiment_paid.inspect_completed on the original and
reads rights independently. No content, fresh source permit, balance
adjustment or capability to dispatch is conveyed by a reference.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal, Protocol
from uuid import UUID

from pydantic import Field, StrictBool

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Continuation,
)
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    TURNS,
)
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_carry import Suffix, check_next, quote
from .experiment_handover import ROOT
from .experiment_incident import Incident, Readback
from .experiment_paid import CompletedPrefix

_EMPTY = "0" * 64


class Use(Frozen):
    """One independently reviewed original and its original retention end."""

    kind: Literal["projection", "settled", "strategy"]
    position: int = Field(strict=True, gt=0)
    original: Hash
    permission: Hash
    purposes: Literal[
        "both-arms-blind-adjudication-restricted-display-export-retention-v1"
    ]
    valid_from: datetime
    right_end: datetime
    retention_end: datetime
    withdrawn: StrictBool


class References(Frozen):
    version: Literal["completed-prefix-v1"]
    carry: Hash
    ticket: UUID
    prefix: Hash
    protocol: Hash
    common: Hash
    directory: Hash
    cutoff: datetime
    opens: datetime
    closes: datetime
    # Additional answer uses cover 13–16 and 18. Skip and failure confer no use.
    # A completely closed lane adds five original settlement permissions.
    uses: tuple[Use, ...] = Field(min_length=7, max_length=32)

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


@dataclass(frozen=True, repr=False)
class UseScope:
    """Authenticated inputs from the archive, reviewer and new worker.

    The approval covers the exact reference set, input freeze, version
    compatibility and one destination. Read all pins again on every step.
    A revoked or invalid approval yields no current view.
    """

    prior: Readback
    suffix: Suffix
    prefix: CompletedPrefix
    projections: tuple[Hash, ...]
    approved: Hash
    protocol: Hash
    common: Hash
    directory: Hash
    cutoff: datetime
    ticket: UUID
    deadline: datetime


@dataclass(frozen=True, repr=False)
class Current(UseScope):
    """A verified use plus the actual next operation and current account limits."""

    operation: UUID
    sample: UUID
    slot: int
    used: int
    ordinary: int


class Claim(Frozen):
    event: Hash
    batch: Hash
    link: Hash
    destination: Hash
    ticket: UUID
    operations: tuple[UUID, UUID]
    head: Hash
    operation: UUID
    sample: UUID
    slot: (
        Annotated[int, Field(strict=True, ge=3, le=41)]
        | Annotated[int, Field(strict=True, ge=1, le=1)]
    )
    until: datetime

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


def strategy_uses(grant: Continuation) -> tuple[tuple[str, int, Hash], ...]:
    """Name each cited document by its original proof and physical turn."""
    saved = grant.draft
    if saved is None:
        raise ValueError("Missing sealed strategy.")
    return tuple(
        (
            "strategy",
            slot,
            digest(
                ["strategy-use-v1", saved.seal, saved.strategy_proof, saved.trace, slot]
            ),
        )
        for slot, _, _ in TURNS
        if slot in grant.paths[0]
    )


def check_uses(link: References, current: UseScope) -> None:
    """Require separate approval for every original, including a cited draft."""
    expected: list[tuple[str, int, Hash]] = [
        ("projection", pos, pin)
        for pos, pin in zip(sorted(ROOT), current.projections, strict=True)
    ] + [("settled", r.slot, r.binding()) for r in current.prior.records]
    third = current.prior.third
    grant = current.suffix.target.continuation
    if grant and grant.draft:
        if third is None or third.operation != grant.draft.operation:
            raise PermissionError("Missing third settlement.")
        expected.extend(strategy_uses(grant))
        expected.append(("settled", 3, third.binding()))
    elif third is not None:
        raise PermissionError("Unbound third settlement.")
    books = current.prior.review_books
    if grant and grant.review:
        if not books or books.transfer() != grant.review:
            raise PermissionError("Missing independently audited review prefix.")
        expected.extend(
            ("settled", r.slot, r.binding())
            for r in books.records
            if r.state == "answered"
        )
    elif books is not None:
        raise PermissionError("Unexpected review history.")
    recovered = current.prior.recovery_books
    if grant and grant.recovery:
        if not recovered or recovered.recovery != grant.recovery:
            raise PermissionError("Missing independently verified review settlement.")
        expected.append(("settled", 12, recovered.record.binding()))
    elif recovered is not None:
        raise PermissionError("Unexpected recovered review.")
    recheck = current.prior.recheck_books
    if grant and grant.recheck:
        if not recheck or recheck.transfer() != grant.recheck:
            raise PermissionError("Missing independently audited recheck prefix.")
        expected.extend(
            ("settled", r.slot, r.binding())
            for r in recheck.records
            if r.state == "answered"
        )
    elif recheck is not None:
        raise PermissionError("Unexpected recheck history.")
    sealed = current.prior.sealed_books
    if grant and grant.sealed:
        if not sealed or sealed.transfer() != grant.sealed:
            raise PermissionError("Missing first-lane settlement permissions.")
        expected.extend(("settled", r.slot, r.binding()) for r in sealed.records)
    elif sealed is not None:
        raise PermissionError("Unexpected first-lane settlements.")
    if (
        [(use.kind, use.position, use.original) for use in link.uses] != expected
        or len({r.original for r in link.uses}) != len(expected)
        or len({r.permission for r in link.uses}) != len(expected)
    ):
        raise PermissionError("Missing, changed or duplicated original.")
    for row in link.uses:
        for stamp in (row.valid_from, row.right_end, row.retention_end):
            require_utc(stamp)
        if (
            row.withdrawn
            or _EMPTY in (row.original, row.permission)
            or row.valid_from > link.opens
            or link.closes > min(row.right_end, row.retention_end)
        ):
            raise PermissionError("An original is outside its permitted use.")


def prepare(event: Incident, link: References, current: Current) -> Claim:
    """Review completed work. Never extend a source checkpoint's freshness."""
    view = current.prior
    suffix = current.suffix
    prefix = current.prefix
    if not isinstance(prefix, CompletedPrefix):
        raise PermissionError("Missing original collection time.")
    target = suffix.target
    require_utc(prefix.generated)
    grant = target.continuation
    sealed = grant is not None and grant.sealed is not None
    first = target.targets[1 if sealed else 0].sample
    for stamp in (
        link.cutoff,
        link.opens,
        link.closes,
        current.cutoff,
        current.deadline,
        prefix.fresh_until,
    ):
        require_utc(stamp)
    proof = quote(event, view, target, batch=event.batch)
    if (
        References.model_validate_json(link.model_dump_json()) != link
        or link.key != current.approved
        or link.carry != proof.key
        or link.protocol != current.protocol
        or link.common != current.common
        or link.directory != current.directory
        or link.cutoff != current.cutoff
        or link.cutoff != prefix.generated
        or not event.closure.opened <= prefix.generated <= event.issued
        or prefix.generated >= prefix.fresh_until
        or any(
            r.observed is None or r.observed > prefix.generated
            for r in view.trace.receipts[:16]
        )
        or any(r.issued is None or r.issued < prefix.generated for r in view.records)
        or _EMPTY in (link.protocol, link.common, link.directory)
        or not current.ticket.int
        or current.ticket != link.ticket
        or current.ticket == prefix.ticket
        or not target.order.opens <= link.opens <= view.now < link.closes
        or not link.closes <= current.deadline <= target.order.closes
        or (
            sealed
            and (current.slot != len(target.second_execution) + 1 or suffix.records)
        )
        or (not sealed and current.slot < 3)
        or current.sample != first
        or any(r.sample != first for r in suffix.records)
        or link.prefix != prefix.key
        or prefix.incident != event.key
        or not prefix.ticket.int
        or not event.closure.opened < prefix.fresh_until
        or _EMPTY in prefix.model_dump().values()
        or prefix.operations != proof.operations
        or prefix.postings != digest([r.model_dump(mode="json") for r in view.records])
        or len(current.projections) != len(ROOT)
    ):
        raise PermissionError("Unbound continuation, price cutoff or common inputs.")
    check_uses(link, current)
    check_next(
        event,
        view,
        suffix,
        batch=event.batch,
        reviewed=link.carry,
        head=suffix.head,
        operation=current.operation,
        sample=first,
        slot=current.slot,
        day_used=current.used,
        ordinary=current.ordinary,
    )
    return Claim(
        event=event.key,
        batch=event.batch,
        link=link.key,
        destination=target.seal,
        ticket=current.ticket,
        operations=proof.operations,
        head=suffix.head,
        operation=current.operation,
        sample=first,
        slot=current.slot,
        until=min(link.closes, view.until),
    )


class Host(Protocol):
    """Internal boundary. No public API or authority from request parameters."""

    def read(self) -> Current:
        """Fresh independent read of all bindings, live grants, time and books."""
        ...

    def reserve(self, claim: Claim) -> bool:
        """Lock and recheck current state. Atomically bind both old operations
        to one destination, insert one unique position per head and slot.
        No outbound calls or monetary postings. Conflicts cannot grant access.
        """
        ...

    def read_claim(self, claim: Claim) -> Claim | None: ...

    def advance(self, claim: Claim) -> Hash:
        """Only the existing worker may consume the claim. Recheck live rights,
        head and expiry under its fence, using its normal dispatch and billing.
        """
        ...

    def read_result(self, claim: Claim) -> Hash | None: ...


class Unconfirmed(RuntimeError):
    """Inspect durable state independently. Never replay an uncertain turn."""


def resume(event: Incident, link: References, host: Host) -> Hash:
    """One scheduler step. A previously committed claim cannot trigger a send."""
    claim = prepare(event, link, host.read())
    try:
        if not host.reserve(claim):
            raise Unconfirmed()
        if host.read_claim(claim) != claim:
            raise Unconfirmed()
        if prepare(event, link, host.read()) != claim:
            raise Unconfirmed()
        receipt = host.advance(claim)
        if (
            receipt == _EMPTY
            or not re.fullmatch("[a-f0-9]{64}", receipt)
            or host.read_result(claim) != receipt
        ):
            raise Unconfirmed()
        return receipt
    except Exception:
        pass
    raise Unconfirmed("Read the continuation position before any further work.")
