"""Restore a terminal research lane solely for the new blind comparison.

The host authorizes the read, verifies current grants and independently binds
the historical shutdown, statement and signed receipt. Only the old first
lane enters this reducer. No expired product or other lane is read here.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Destination,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Rubric,
    retained_marks,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_closed_pair import restore as closed_pair
from .experiment_evidence import Review
from .experiment_reference_inventory import Item, Schedule
from .experiment_sealed_books import SealedBooks
from .experiment_sealed_projection import project
from .experiment_sequence import Slice
from .experiment_snapshot import Frame, Snapshot

if TYPE_CHECKING:
    from .experiment_deployment import CitedPlan


class SealedUse(Frozen):
    """Only complete joint uses for both arms can be represented here."""

    version: Literal["sealed-pair-use-v1"]
    case: Hash
    inherited_from: Hash
    study: UUID
    sample: UUID
    opens: datetime
    closes: datetime
    authority: Hash
    retain_until: datetime
    revoked: bool
    items: tuple[Item, ...] = Field(min_length=1, max_length=192, repr=False)

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))

    def check(self, reg: Registration, books: SealedBooks, at: datetime) -> None:
        for stamp in (at, self.opens, self.closes, self.retain_until, books.withdrawn):
            require_utc(stamp)
        link = reg.continuation
        if (
            link is None
            or link.sealed != books.transfer()
            or self.case != books.case
            or self.key != books.usage
            or self.study != reg.order.rules.study
            or self.sample != reg.targets[0].sample
            or (self.opens, self.closes) != (reg.order.opens, reg.order.closes)
            or not books.withdrawn <= self.opens <= at < self.closes < self.retain_until
            or self.revoked
            or self.authority in ("0" * 64, self.inherited_from, books.decision)
            or self.inherited_from == "0" * 64
        ):
            raise PermissionError("Missing or expired blind review authority.")
        if len({i.identifier for i in self.items}) != len(self.items) or len(
            {i.permission for i in self.items}
        ) != len(self.items):
            raise PermissionError("Repeated evidence or permission.")
        for item in self.items:
            require_utc(item.until)
            if item.permission == "0" * 64 or item.until <= self.closes:
                raise PermissionError("Missing or expired item grant.")

    def grants(self, prior: tuple[EvidenceUse, ...]) -> tuple[EvidenceUse, ...]:
        """Bind each current permission to one historical record in signed order."""
        uses = []
        for item, old in zip(self.items, prior, strict=True):
            if item.identifier != digest(old.key) or item.record != old.record:
                raise PermissionError("Different approved evidence.")
            grant = EvidenceUse(
                key=old.key,
                record=item.record,
                license_sha256=item.permission,
                control=frozenset({"review", "display", "export", "retain"}),
                candidate=frozenset({"review", "display", "export", "retain"}),
                valid_until=min(item.until, self.retain_until),
                revoked=self.revoked,
            )
            grant.check(self.closes)
            uses.append(grant)
        return tuple(uses)


def _receipt(books: SealedBooks, part: Slice, use: SealedUse) -> None:
    """Reconstruct the exact historical signature bytes from checkpoint metadata."""
    from .experiment_witness import Receipt

    reg = books.registration
    link = reg.continuation
    if not link or not link.draft or len(part.entries) < 3:
        raise ValueError("Missing signed inventory.")
    collection, strategy, entry = part.entries[:3]
    root, proof = retained_marks(reg, books.ticket.binding)
    rubric = Rubric.model_validate_json(entry.content)
    prior = rubric.prior
    if (
        (collection.evidence, strategy.evidence) != (root, proof)
        or not strategy.recorded <= prior.at <= entry.recorded
        or prior.deadline != reg.order.closes
        or not link.draft.binds(prior.strategy)
    ):
        raise ValueError("Different historical schedule or draft.")
    approved = inv.sealed_approval(
        entry,
        expected=books.approval,
        batch=reg.scope,
        rights=reg.order.selections[0].evidence_rights,
        collection=books.collection,
        strategy=prior.strategy,
    )
    review = Review(
        version="paired-placement-review-v1",
        policy=inv.POLICY,
        batch=reg.scope,
        sample=reg.targets[0].key,
        head=entry.prior,
        upstream=digest(["cited-draft-v1", reg.seal, root, proof, entry.prior]),
        links=approved.links,
    )
    receipt = Receipt(
        version="paired-reviewed-inventory-v2",
        registration=reg.seal,
        ticket=books.ticket.ticket,
        root=root,
        review=review,
        approval=approved.key,
        frozen=prior.at,
        proof=entry.evidence,
        checksum=entry.checksum,
        inherited_from=use.inherited_from,
        schedule=Schedule._capture(
            books.decision, approved, prior.deadline, link.draft.trace
        ),
    )
    Receipt.read(receipt.model_dump_json().encode(), books.receipt)


def restore(
    data: CitedPlan,
    reg: Registration,
    frames: tuple[Frame, ...],
    policy: ResearchCostPolicy,
    at: datetime,
) -> Case:
    """Reconcile the original positions and project at a fixed new opening time."""
    archive = data.archive
    books, use = archive.sealed_books, data.sealed_use
    if (
        not books
        or not use
        or not archive.third
        or not archive.review_books
        or not archive.recovery_books
        or not archive.recheck_books
    ):
        raise PermissionError("Incomplete sealed study chain.")
    reg.pack()
    use.check(reg, books, at)
    books.verify(
        reg,
        policy,
        (*archive.records, archive.third),
        archive.review_books,
        archive.recovery_books,
        archive.recheck_books,
    )
    old = books.registration
    snap = Snapshot.read(
        old, frames, policy, seal=old.seal, budget=old.budget.key, day=books.day
    )
    (part,) = snap.slices
    closed = part.ticket.stopped
    if (
        closed is None
        or part.ticket != books.ticket
        or part.head != books.head
        or part.records != books.records
        or tuple(snap.ordinary.get(r.operation) for r in part.records) != books.ordinary
        or any(e.received is None for e in snap.events)
        or tuple(e.operation for e in snap.events if e.status == "completed")
        != tuple(r.operation for r in part.records if r.issued is not None)
    ):
        raise ValueError("Unconfirmed terminal ledger or contacts.")
    _receipt(books, part, use)
    dest = Destination(
        archive.original.source.registration, old, books.collection, old.seal
    )
    original = closed_pair(
        dest, part, policy, head=books.head, approval=books.approval, at=closed
    )
    return project(
        original,
        expected=books.case,
        closed=closed,
        at=reg.order.opens,
        deadline=reg.order.closes,
        sample=reg.targets[0].sample,
        rules=reg.order.rules,
        uses=use.grants(original.custody.evidence),
    )
