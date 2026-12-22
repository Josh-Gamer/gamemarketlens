"""Reconstruct a sealed comparison and third answer without a source turn.

Use the old allocation for physical provenance and acquisition clocks. The
active window owns screening, current rights and the inventory endorsement.
Neither the stored envelope nor this decoder authorizes a read.
"""

from __future__ import annotations

import json
from datetime import datetime
from hashlib import sha256
from typing import TYPE_CHECKING

from pydantic import Field

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_delivery import (
    Rechecked,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
    WIDTH,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    RetainedDraft,
)
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_history_contract import HistorySnapshot

from .experiment_collection import Projected
from .experiment_native import (
    STEAM,
    ComparisonCustody,
    require_history,
    require_strategy_terms,
    strategy_uses,
)
from .experiment_native_capacity import SealedSources
from .experiment_native_reader import Material
from .experiment_native_strategy import Inspection, reconstruct
from .experiment_origin import Origin, Reviewed
from .experiment_permissions import License, Permissions, Terms
from .experiment_sealed_sources import documents
from .experiment_snapshot import Frame, Snapshot

if TYPE_CHECKING:
    from .experiment_bridge import Worker
    from .experiment_linked_supervisor import Plan


class _Projection(Frozen):
    scope: Hash
    checked: datetime
    approved: datetime
    proof: Hash
    receipt: Hash
    prior: Hash
    checksum: Hash


def _rights(
    terms: Terms,
    licenses: tuple[License, License] | None,
    old: Registration,
    new: Registration,
    *,
    synthetic: bool,
) -> tuple[Permissions, Permissions]:
    """Authenticate the original execution horizon and a separate current use."""
    if not licenses:
        raise PermissionError("Missing separate comparison authorizations.")

    def check(packet: Registration, license: License) -> Permissions:
        return terms.bind(
            license,
            packet.targets[0],
            packet.order,
            trial=packet.trial,
            expected_order=packet.scope,
            synthetic=synthetic,
        )

    original, current = check(old, licenses[0]), check(new, licenses[1])
    stop = terms.citation_end(
        original, new.order.opens, new.order.closes, synthetic=synthetic
    )
    if (
        stop != new.order.closes
        or old.trial != new.trial
        or old.order.owner != new.order.owner
        or old.targets[0].steam != new.targets[0].steam
        or old.targets[0].title != new.targets[0].title
        or original.uses != current.uses
        or original.history.model_dump(exclude={"expires_at"})
        != current.history.model_dump(exclude={"expires_at"})
        or tuple(g.model_dump(exclude={"expires_at"}) for g in original.grants)
        != tuple(g.model_dump(exclude={"expires_at"}) for g in current.grants)
    ):
        raise PermissionError("Changed comparison or price rights.")
    return original, current


class _Revalidated(ComparisonCustody):
    """In-memory use proof. Never serialize it into the historical strategy."""

    pin: Hash = Field(exclude=True)
    previous_end: datetime = Field(exclude=True)
    use_end: datetime = Field(exclude=True)
    reviewed: datetime = Field(exclude=True)
    approved: Permissions = Field(exclude=True, repr=False)

    def validate_original(
        self,
        original: JointReportExport,
        *,
        expected: str,
        deadline: datetime,
        synthetic: bool = False,
    ) -> None:
        if (
            self.pin != expected
            or deadline != self.use_end
            or not self.at <= self.reviewed < deadline
            or not self.approved.license.valid_from <= self.reviewed
            or self.approved.license.valid_until <= deadline
        ):
            raise PermissionError("Unrelated retained use or deadline.")
        super().validate_original(
            original, expected=expected, deadline=self.previous_end, synthetic=synthetic
        )
        self.captured.require_retained(deadline)
        request = self.captured.histories[0].snapshot.request
        require_history(
            request,
            self.approved.history.history(request),
            self.reviewed,
            deadline,
            synthetic,
        )
        required = strategy_uses(
            original.descriptor.scope,
            {s.stream for s in original.report.source_records},
            deadline,
        )
        for item in self.reports:
            required.update(strategy_uses(item.descriptor.scope, set(STEAM), deadline))
        require_strategy_terms(required, self.approved.grants, deadline, synthetic)


def restore(
    state: Origin,
    frames: tuple[Frame, ...],
    plan: Plan,
    audit: Inspection,
    sealed: SealedSources,
    *,
    at: datetime,
) -> Reviewed:
    """Verify the journal, contact chain, three books and every old projection."""
    reg = state.destination.successor
    link = reg.continuation
    if (
        link is None
        or link.draft is None
        or len(audit.reports) != 1
        or len(state.journal.checkpoints) < 2
        or not state.evidence.current.prior.now <= at < state.until
        or sealed != state.evidence.sources.order.lanes[0].retained
    ):
        raise PermissionError("Absent or unapproved retained strategy.")
    saved = link.draft
    policy = state.evidence.current.prior.policy
    rows = tuple(row for row in frames if row[0] != "projection")
    packets = [row[-1] for row in rows if row[0] == "packet"]
    if (
        len(packets) != 1
        or not isinstance(packets[0], bytes)
        or sha256(packets[0]).hexdigest() != saved.seal
    ):
        raise PermissionError("No exact prior registration.")
    old = Registration.model_validate_json(packets[0])
    prior = old.continuation
    if (
        not prior
        or prior.allocation != sealed.allocation
        or prior.ticket != saved.previous
        or old.order.owner != sealed.plan.owner
        or old.order.rules.study != sealed.plan.study
        or old.order.approval != sealed.plan.approval
        or old.targets[0] != sealed.plan.target
        or (old.order.opens, old.order.closes)
        != (sealed.plan.opens, sealed.plan.closes)
    ):
        raise PermissionError("Wrong original plan.")
    snapshot = Snapshot.read(
        old,
        rows,
        policy,
        seal=saved.seal,
        budget=old.budget.key,
        day=old.budget.daily.receipt if old.budget.daily else None,
    )
    (lane,) = snapshot.slices
    (record,) = lane.records
    retained = RetainedDraft(old, lane.ticket, lane.entries, record)
    root, mark, _, _, answer = lane.entries
    original = sealed.report
    current = audit.reports[0]
    if (
        lane.head != answer.head
        or lane.head != saved.head
        or mark.recorded != sealed.sealed
        or original.receipt != saved.trace
        or original.trace != current.trace
        or not root.recorded <= original.checked <= sealed.sealed
        or not state.journal.checkpoints[0].recorded <= current.checked <= at
    ):
        raise PermissionError("Changed journal, revalidation or trace.")
    prior_rights, current_rights = _rights(
        state.evidence.citation.active,
        sealed.licenses,
        old,
        reg,
        synthetic=policy.synthetic,
    )
    payload = []
    proof = None
    for tag, number, slot, meta, body in frames:
        if tag != "projection":
            continue
        info = _Projection.model_validate_json(json.dumps(meta))
        if (
            type(number) is not int
            or number != 1
            or not isinstance(body, bytes)
            or sha256(body).hexdigest() != info.checksum
            or info.proof != saved.strategy_proof
            or info.prior != root.head
            or info.receipt != original.receipt
            or info.checked != original.checked
            or not info.checked <= info.approved <= sealed.sealed
            or proof is not None
            and info.model_copy(update={"checksum": proof.checksum}) != proof
        ):
            raise PermissionError("Changed source endorsement.")
        proof = info
        payload.append((slot, body))
    history, *others = documents(old, lane.ticket, mark, original.trace, tuple(payload))
    price = history.data
    if (
        proof is None
        or history.slot != HISTORY
        or not isinstance(price, HistorySnapshot)
        or price.request != plan.history
        or price.use != prior_rights.history.history(price.request)
        or plan.use != current_rights.history.history(price.request)
        or audit.terms != current_rights.grants
        or history.captured > original.checked
        or len(others) != 2 * len(plan.scopes)
    ):
        raise PermissionError("Changed history or number of comparisons.")
    require_history(price.request, plan.use, at, reg.order.closes, policy.synthetic)
    pairs = []
    for n, scope in enumerate(plan.scopes):
        first = HISTORY + 1 + n * WIDTH
        store, reviews = others[2 * n : 2 * n + 2]
        if (
            (store.slot, reviews.slot) != (first, first + 1)
            or not isinstance(store.data, Projected)
            or not isinstance(reviews.data, Projected)
        ):
            raise PermissionError("Wrong comparison projections.")
        for item in (store.data, reviews.data):
            PublicationSource.capture(item.row).require_binding(
                scope, reg.order.closes, policy.synthetic
            )
        pairs.append(Material(store.data.row, reviews.data.row, reviews.captured))
    subject = state.paid.root.collection
    report = state.paid.report
    result = reconstruct(
        subject,
        report,
        plan.scopes,
        price,
        tuple(pairs),
        Inspection((original,), audit.grants, prior_rights.grants, original.checked),
        sealed.plan,
        old,
        lane.ticket,
        cited=True,
        synthetic=policy.synthetic,
    )
    if (
        result.attestation(old.seal, saved.previous, root.head, subject, report)
        != proof.scope
    ):
        raise PermissionError("Original comparison attestation differs.")
    retained.recover(state.destination, result.strategy, policy)
    strategy = _Revalidated(
        **{k: getattr(result.strategy, k) for k in ComparisonCustody.model_fields},
        pin=result.strategy.key,
        previous_end=old.order.closes,
        use_end=reg.order.closes,
        reviewed=at,
        approved=current_rights,
    )
    strategy.validate_original(
        report,
        expected=result.strategy.key,
        deadline=reg.order.closes,
        synthetic=policy.synthetic,
    )
    return Reviewed(current, strategy, proof.scope, retained)


def review_history(
    worker: Worker, state: Origin
) -> tuple[Journal, bytes | None, Rechecked | None]:
    """Verify both original books before consuming an attested replacement."""
    from .experiment_review_books import ReviewBooks
    from .experiment_sequence import Statement

    prior = state.evidence.current.prior
    books = prior.review_books
    successor = worker.bridge.registration
    link = successor.continuation
    if (
        not link
        or books is None
        or len(state.journal.checkpoints) < 3
        or books.transfer() != link.review
        or prior.policy != worker.bridge.policy
        or (prior.recovery_books is None) != (link.recovery is None)
        or (prior.recheck_books is None) != (link.recheck is None)
        or state.journal.recovery_key != (link.recovery.key if link.recovery else None)
    ):
        raise PermissionError("No approved review transfer.")
    books.verify(successor, prior.policy, prior.records)
    if prior.recovery_books is not None:
        prior.recovery_books.verify(successor, prior.policy, prior.records, books)
    extra = prior.recheck_books
    if extra:
        if prior.recovery_books is None:
            raise PermissionError("Missing verified prior review.")
        extra.verify(
            successor, prior.policy, prior.records, books, prior.recovery_books
        )
    frames, product = _read(worker, state, reviewed=True)
    old = books.registration
    snapshot = Snapshot.read(
        old,
        frames,
        prior.policy,
        seal=old.seal,
        budget=old.budget.key,
        day=books.day,
    )
    statement = Statement(
        old.seal, old.budget.key, books.day, snapshot.ordinary, books.custody
    )
    if ReviewBooks.from_snapshot(old, snapshot, statement, prior.policy) != books:
        raise PermissionError("Unmatched predecessor ledger.")
    (lane,) = snapshot.slices
    history = Journal.read(
        old.order,
        lane.ticket,
        lane.entries,
        lane.records,
        head=books.head,
        expected=old.scope,
        policy=prior.policy,
        registration=old,
    )
    if not extra:
        return history, product, None
    frames, _ = _read(worker, state, reviewed=False, recheck=True)
    predecessor = extra.registration
    before = Snapshot.read(
        predecessor,
        frames,
        prior.policy,
        seal=predecessor.seal,
        budget=predecessor.budget.key,
        day=extra.day,
    )
    (part,) = before.slices
    if (
        part.ticket != extra.ticket
        or part.records != extra.records[:-1]
        or before.ordinary
        != {
            r.operation: a
            for r, a in zip(extra.records[:-1], extra.ordinary[:-1], strict=True)
            if a is not None
        }
    ):
        raise PermissionError("Unmatched recheck ledger.")
    trail = Journal.read(
        predecessor.order,
        part.ticket,
        part.entries,
        part.records,
        head=part.head,
        expected=predecessor.scope,
        policy=prior.policy,
        registration=predecessor,
    )
    return history, product, Rechecked(trail, extra.records[-1])


def read(worker: Worker, state: Origin) -> tuple[Frame, ...]:
    """Read the retained strategy only, never the subsequent review."""
    frames, _ = _read(worker, state, reviewed=False)
    return frames


def _read(
    worker: Worker, state: Origin, *, reviewed: bool, recheck: bool = False
) -> tuple[tuple[Frame, ...], bytes | None]:
    bridge = worker.bridge
    pin = state.evidence.observed
    scope = bridge.approval.scope
    head = state.journal.head
    link = bridge.registration.continuation
    recovery = link.recovery if reviewed and link else None
    prior = state.evidence.current.prior
    if (
        worker.ticket != state.journal.ticket
        or worker.ticket.lane != 1
        or worker.ticket.stopped is not None
        or bridge.registration != state.destination.successor
        or not bridge.reference_gate
        or bridge.reference_gate.expected != pin
        or bridge.reference_gate.approval != pin.key
        or worker.ticket.ticket != pin.ticket
        or state.until
        > min(worker.lease.until, pin.expires, worker.ticket.deadline, prior.until)
        or bridge.policy.synthetic
    ):
        raise PermissionError("Different live citation.")

    def checked() -> tuple[object, ...]:
        bridge.current()
        lease_args = worker.args(head)
        if not prior.now <= bridge.clock() < state.until:
            raise PermissionError("Expired retained read.")
        return (
            *lease_args,
            pin.request,
            pin.origin,
            *pin.operations,
            pin.old,
            pin.basis,
            pin.rights,
            pin.carry,
            pin.expires,
            state.until,
        )

    product = None
    with bridge.factory(scope.owner) as tx:
        bound = checked()
        if recheck:
            if reviewed or not link or not link.recheck or not prior.recheck_books:
                raise PermissionError("No independent recheck grant.")
            frames = tx.evaluation.rechecked(scope, bound)
        else:
            frames = tx.evaluation.cited(
                scope, bound, reviewed=reviewed, retained=not reviewed
            )
    if recovery is not None:
        # The first fence locks the same account as independent session
        # validation. Release it before opening and authorizing the next read.
        with bridge.factory(scope.owner) as tx:
            if checked() != bound:
                raise PermissionError("Changed retained read.")
            product = tx.evaluation.key_order(scope, bound)
            if sha256(product).hexdigest() != recovery.product:
                raise PermissionError("Different attested review.")
    if checked() != bound:
        raise PermissionError("Changed retained read.")
    return frames, product
