"""Check an independently reviewed reference before every use of a paired lane.

The seven originals never become fresh acquisition checkpoints. The mandate
covers all lanes, the short audit covers this read only, and execution still
requires the current lane's own ticket, worker lease and source decision.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    LookupRetry,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import Commit
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_carry import Balance, quote, reconcile
from .experiment_continuation import Current, prepare
from .experiment_incident import Incident, Readback
from .experiment_native_capacity import Allocation, Snapshot, budget, inventory
from .experiment_paid import CompletedPrefix
from .experiment_reference_rights import Citation


def terms(review: Citation) -> Hash:
    """Precommit evidence and the seven uses before deriving the residual seal.

    Only the carry (which itself includes the destination seal) is checked
    afterwards. Changing a holder, term, use, period or target changes this pin.
    """
    return digest(
        [
            "paired-use-intent-v1",
            str(review.owner),
            str(review.trial),
            review.original.key,
            review.archived.key,
            review.active.key,
            review.holder,
            review.decisions.model_dump(mode="json", exclude={"carry"}),
        ]
    )


class Decision(Frozen):
    """One immutable operator decision. No model or source permission."""

    request: UUID
    owner: UUID
    origin: UUID
    ticket: UUID
    operations: tuple[UUID, UUID]
    old: Hash
    seal: Hash
    release: Commit
    head: Hash
    basis: Hash
    rights: Hash
    carry: Hash
    expires: datetime

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


@dataclass(frozen=True, repr=False)
class SourceReview:
    """Independent allocation, custody inventory and current source terms."""

    order: Allocation
    live: tuple[Snapshot, ...]
    ledger: Hash

    def verify(self, current: Current, batch: Hash) -> None:
        self.preflight(current.suffix.target, batch, current.prefix, current.prior)

    def preflight(
        self,
        packet: Registration,
        batch: Hash,
        prefix: CompletedPrefix,
        prior: Readback,
    ) -> None:
        self.bind(packet)
        if (
            self.order.batch != batch
            or self.live[0].completed != prefix.key
            or self.live[0].generated != prefix.generated
            or not {r.permit for r in prior.trace.receipts}.issubset(
                self.live[0].permits
            )
        ):
            raise PermissionError("Different source assignment or inherited records.")

    def bind(self, packet: Registration) -> None:
        """Verify transport scope before a ticket or paid-prefix claim exists."""
        grant = packet.continuation
        if grant is None:
            raise PermissionError("Missing continuation.")
        budget(self.order, self.live, approved=grant.allocation, ledger=self.ledger)
        if grant.sealed:
            interrupted_inventory(self, grant.lookup_retry)
        for number, source in enumerate(self.order.lanes, 1):
            item = packet.citation if number == 2 else None
            if source.reused_at != (item.cutoff if item else None) or (
                number == 2
                and (source.retained is None) != (packet.dispatch_retry is None)
            ):
                raise PermissionError("Wrong retained projection scope.")
        saved = self.order.lanes[0].retained
        if (saved is None) != (grant.draft is None) or (
            saved is not None
            and grant.draft is not None
            and (
                saved.report.receipt != grant.draft.trace
                or saved.sealed > grant.draft.completed
            )
        ):
            raise PermissionError("Wrong retained source ledger or approval.")
        if (
            tuple(lane.path for lane in self.order.lanes) != grant.paths
            or len(grant.paths) != len(packet.targets)
            or self.live[0].completed is None
            or any(s.completed is not None for s in self.live[1:])
        ):
            raise PermissionError("Different source order or prior allocation.")
        approved = packet.order
        for snap, target in zip(self.live, packet.targets, strict=True):
            plan = snap.plan
            if (
                plan.owner != approved.owner
                or plan.study != approved.rules.study
                or plan.target != target
                or plan.approval != approved.approval
                or plan.opens != approved.opens
                or plan.closes != approved.closes
                or any(s.expires < approved.closes for s in plan.sources)
            ):
                raise PermissionError("Wrong target, source authority or term.")


def interrupted_inventory(sources: SourceReview, retry: LookupRetry | None) -> Hash:
    """Count every prior permit, including the unresolved lookup, exactly once."""
    if len(sources.order.lanes) != 2:
        raise PermissionError("Missing interrupted pair.")
    lane = sources.order.lanes[1]
    spent = 8
    if retry is not None:
        spent += 6  # Includes the unconfirmed lookup.
        if retry.observer is not None:
            spent += 8  # Expiry never refunds the unsigned collection.
    cited = retry.observer.citation if retry and retry.observer else None
    paid = retry.comparison if retry else None
    reused = retry is not None and retry.dispatch_retry is not None
    if paid:
        spent += len(paid.permits)
    if reused:
        spent += 4
    remaining = 0 if reused else 4 if paid else 6 if cited else 14
    if (
        (lane.retained is not None) != reused
        or (reused and paid is None)
        or lane.comparison_receipt != (paid.receipt if paid else None)
        or lane.reused_at != (cited.cutoff if cited else None)
        or lane.prior.business != spent
        or lane.issued != spent
        or lane.normal_ceiling != spent + remaining
        or len(lane.remaining()) != remaining
    ):
        raise PermissionError("Different interrupted source inventory.")
    if retry is not None:
        if len(sources.live) != 2:
            raise PermissionError("Missing prior permit inventory.")
        permits = sources.live[1].permits
        if (
            len(permits) != spent
            or inventory(permits) != lane.inventory_key
            or lane.inventory_key != retry.history
            or retry.identities & permits
            != {retry.permit, *(paid.permits if paid else ())}
        ):
            raise PermissionError("Different unresolved lookup inventory.")
        if paid:
            from .experiment_projection_citation import comparison_history

            comparison_history(retry, lane.retained, permits)
    return lane.inventory_key


@dataclass(frozen=True, repr=False)
class InFlight:
    """Read-only rights check for one already reserved position.

    No state here permits a send. The normal contact/confirm transactions
    require the same operation, live lease, head and fresh contact ID. A
    recorded dispatch with no receipt still cannot enter the transport.
    """

    operation: UUID
    sample: UUID
    slot: int
    pin: Hash
    request: Hash
    state: Literal["reserved", "unknown", "bound"]
    ledger: Hash

    def match(self, current: Current, balance: Balance) -> None:
        rows = current.suffix.records
        if not rows or self.state not in ("reserved", "unknown", "bound"):
            raise PermissionError("Missing outstanding position.")
        row = rows[-1]
        if (
            balance.state != self.state
            or balance.held <= 0
            or self.ledger != current.suffix.head
            or row.operation != self.operation
            or row.sample != self.sample
            or row.slot != self.slot
            or row.pin != self.pin
            or row.request != self.request
            or row.state is not None
        ):
            raise PermissionError("Unrelated liability.")


def evaluate(
    event: Incident,
    history: Citation,
    current: Current,
    *,
    request: UUID,
    binding: Hash,
    basis: Hash,
    sources: SourceReview,
    outstanding: InFlight | None = None,
    synthetic: bool = False,
) -> Decision:
    """Bind a fresh protected read to the frozen registration, not user input."""
    new = current.suffix.target
    intent = new.continuation
    original = current.prior.registration
    proof = quote(event, current.prior, new, batch=event.batch)
    link = history.verify(current, synthetic=synthetic)
    prefix = current.prefix
    if (
        intent is None
        or original.continuation is not None
        or prefix.incident != event.key
        or prefix.postings
        != digest([r.model_dump(mode="json") for r in current.prior.records])
        or prefix.operations != proof.operations
        or intent.origin != prefix.ticket
        or intent.operations != proof.operations
        or intent.ticket != current.ticket
        or intent.original_seal != original.seal
        or intent.terms != terms(history)
        or set(original.budget.samples).intersection(new.budget.samples)
        or proof.destination != new.seal
        or link.prefix != prefix.key
        or link.carry != proof.key
        or not link.opens <= current.prior.now < link.closes == intent.until
        or not request.int
        or request
        in (intent.origin, intent.ticket, *intent.execution_positions, history.owner)
        or intent.review is not None
        and request in (intent.review.ticket, intent.review.failed)
        or intent.recovery is not None
        and request == intent.recovery.ticket
        or intent.recheck is not None
        and request in (intent.recheck.ticket, intent.recheck.failed)
        or intent.sealed is not None
        and (
            request == intent.sealed.ticket
            or binding != intent.sealed.binding(new.seal)
        )
        or intent.draft is not None
        and request == intent.draft.previous
        or intent.lookup_retry is not None
        and request in intent.lookup_retry.identities
        or new.frozen is not None
        and request in new.frozen.identities
        or len(
            {binding, basis, link.key, link.carry, new.seal, original.seal, "0" * 64}
        )
        != 7
    ):
        raise PermissionError("Different authority, period or reference bindings.")
    sources.verify(current, event.batch)
    balance = reconcile(
        event,
        current.prior,
        current.suffix,
        batch=event.batch,
        reviewed=link.carry,
        head=current.suffix.head,
    )
    if outstanding is not None:
        outstanding.match(current, balance)
    elif balance.state not in ("open", "complete") or balance.held:
        raise PermissionError("Resolve the current liability before further work.")
    if outstanding is None and not current.suffix.records:
        prepare(event, link, current)
    return Decision(
        request=request,
        owner=history.owner,
        origin=intent.origin,
        ticket=intent.ticket,
        operations=intent.operations,
        old=original.seal,
        seal=new.seal,
        release=new.deployment,
        head=binding,
        basis=basis,
        rights=link.key,
        carry=link.carry,
        expires=link.closes,
    )


def confirm(
    expected: Decision,
    current: Decision,
    *,
    approved: Hash,
    observed: datetime,
    audit_until: datetime,
) -> None:
    """Check the independent read and external approval before one use."""
    require_utc(observed)
    require_utc(audit_until)
    if (
        expected != current
        or approved != expected.key
        or observed >= min(audit_until, current.expires)
    ):
        raise PermissionError("Unconfirmed or expired reference.")
