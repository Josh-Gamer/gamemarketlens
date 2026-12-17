"""Read-only cost review for a new plan citing a withdrawn research prefix.

Only the restricted reader supplies the incident, books and independent pins.
A balance proof cannot change rights, import content, reopen a ticket, resolve
an unknown source grant or authorize a reservation. The ordinary sequence and
its refusal to skip positions remain in force.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Record,
    checked_position,
    positions,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_incident import Incident, Readback, check_history


class Carry(Frozen):
    """Both seals bind the ordered subjects. The ledger includes original days."""

    version: Literal["paired-cost-carry-v1"]
    batch: Hash
    incident: Hash
    ledger: Hash
    source: Hash
    destination: Hash
    operations: tuple[UUID, UUID]
    budget: Budget

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


def quote(
    event: Incident, view: Readback, draft: Registration, *, batch: Hash
) -> Carry:
    """Issue a residual quote only while the proposed window can still run."""
    result = _derive(event, view, draft, batch=batch)
    if draft.order.closes <= view.now:
        raise ValueError("Closed execution window.")
    return result


def _derive(
    event: Incident, view: Readback, draft: Registration, *, batch: Hash
) -> Carry:
    """Reproduce the reviewed digest for an independently authorized reader."""
    check_history(event, view)
    original = view.registration
    old, new = original.order, draft.order
    draft.pack()
    day, proposed = original.budget.daily, draft.budget.daily
    if (
        event.batch != batch
        or original.trial != draft.trial
        or old.owner != new.owner
        or old.quote != new.quote
        or old.rules.study == new.rules.study
        or new.approval in (old.approval, day.receipt if day else None, "0" * 64)
        or new.rules.max_seconds > old.rules.max_seconds
        or new.rules.maximum_comparisons > old.rules.maximum_comparisons
        or new.opens < event.closure.stopped
        or len(view.records) != 2
        or tuple(r.slot for r in view.records) != (1, 2)
        or event.closure.completed_inputs
        or tuple((t.title, t.steam) for t in original.targets)
        != tuple((t.title, t.steam) for t in draft.targets)
        or any(
            x.sample != y.sample and y.sample in original.budget.samples
            for x, y in zip(original.targets, draft.targets, strict=True)
        )
        or proposed is not None
        and (
            day is None
            or proposed.nano > day.nano
            or proposed.receipt in (old.approval, day.receipt, "0" * 64)
        )
    ):
        raise ValueError("Different cohort, charge history or daily authority.")
    residual = original.budget.after_research(event.closure.posted)
    limits = draft.budget
    research = min(residual.research, limits.research)
    review = min(residual.review, limits.review)
    result = limits.model_copy(
        update={
            "total": min(residual.total, limits.total, research + review),
            "research": research,
            "review": review,
            "phases": tuple(map(min, limits.phases, residual.phases)),
            "items": tuple(map(min, limits.items, residual.items)),
        }
    )
    result.bind(new, expected=result.key)
    packet = draft.model_copy(update={"budget": result})
    return Carry(
        version="paired-cost-carry-v1",
        batch=batch,
        incident=event.key,
        ledger=event.ledger,
        source=original.seal,
        destination=packet.seal,
        operations=(view.records[0].operation, view.records[1].operation),
        budget=result,
    )


@dataclass(frozen=True, repr=False)
class Suffix:
    """Independent current position readback, including skips and unsettled rows."""

    target: Registration
    records: tuple[Record, ...]
    custody: tuple[Hash, ...]
    ordinary: dict[UUID, int]
    day: Hash | None

    @property
    def head(self) -> Hash:
        """Pin all current positions, even when there is no settled amount."""
        return digest(
            [
                self.target.seal,
                self.day,
                self.custody,
                [r.model_dump(mode="json") for r in self.records],
                [self.ordinary.get(r.operation) for r in self.records],
            ]
        )


def check_next(
    event: Incident,
    view: Readback,
    current: Suffix,
    *,
    batch: Hash,
    reviewed: Hash,
    head: Hash,
    operation: UUID,
    sample: UUID,
    slot: int,
    day_used: int,
    ordinary: int,
) -> None:
    """Review the next operation only, never a replay of a current row."""
    _review(
        event,
        view,
        current,
        batch=batch,
        reviewed=reviewed,
        head=head,
        request=(operation, sample, slot, day_used, ordinary),
    )


type Status = Literal[
    "open", "complete", "reserved", "bound", "unknown", "invalid", "released"
]


@dataclass(frozen=True, repr=False)
class Balance:
    """Independent readback only. No new grant to send, confirm or post."""

    original: int
    additional: int
    held: int
    answered: int
    skipped: int
    state: Status
    receipt: Hash


def reconcile(
    event: Incident,
    view: Readback,
    current: Suffix,
    *,
    batch: Hash,
    reviewed: Hash,
    head: Hash,
) -> Balance:
    """Also accept an unresolved final position or a complete paired roster."""
    return _review(
        event, view, current, batch=batch, reviewed=reviewed, head=head, request=None
    )


def _review(
    event: Incident,
    view: Readback,
    current: Suffix,
    *,
    batch: Hash,
    reviewed: Hash,
    head: Hash,
    request: tuple[UUID, UUID, int, int, int] | None,
) -> Balance:
    target = current.target
    derive = _derive if request is None else quote
    proof = derive(event, view, target, batch=batch)
    order = target.order
    rows = current.records
    schedule = positions(order)
    prefix = view.records
    index = len(rows) + len(prefix)
    if (
        proof.key != reviewed
        or current.head != head
        or proof.destination != target.seal
        or view.now < order.opens
        or index > len(schedule)
        or request is not None
        and (index == len(schedule) or schedule[index] != request[1:3])
        or len(rows) != len(current.custody)
    ):
        raise PermissionError("Unreviewed, stale or duplicate position.")
    if (proof.budget.daily.receipt if proof.budget.daily else None) != current.day:
        raise ValueError("Day authorization differs.")
    # Align ceilings with new identities, charging the original phase once.
    old = view.registration.budget
    whole = old.model_copy(
        update={
            "samples": proof.budget.samples,
            "daily": proof.budget.daily,
            "phases": proof.budget.phases,
        }
    )
    prior: list[tuple[UUID, int, int]] = []
    for original in prefix:
        if original.state != "answered" or original.consumed is None:
            raise ValueError("Incomplete predecessor.")
        prior.append((schedule[0][0], original.slot, original.consumed))

    def check(subject: UUID, position: int, used: int, allowance: int) -> None:
        for budget, offset in ((whole, 0), (proof.budget, len(prefix))):
            budget.check(
                tuple(prior[offset:]),
                sample=subject,
                slot=position,
                day_used=used,
                ordinary=allowance,
                authorized_day=current.day,
            )

    operations = set(proof.operations)
    responses = {r.response for r in prefix}
    latest = order.opens
    held = additional = skipped = 0
    answered = len(prefix)
    status: Status = "complete" if index == len(schedule) else "open"
    for i, (raw, key) in enumerate(
        zip(rows, current.custody, strict=True), len(prefix)
    ):
        row = checked_position(order, schedule[i], raw, key, latest)
        if (
            row.operation in operations
            or row.state not in ("answered", "skipped")
            and (request is not None or i != index - 1)
            or row.state in ("answered", "invalid")
            and row.dispatched is None
            or (row.response is not None and row.response in responses)
            or any(t is not None and t > view.now for t in (row.issued, row.dispatched))
        ):
            raise ValueError("Replayed or unsettled operation.")
        held, spent = row.reconcile(view.policy)
        additional += spent
        answered += row.state == "answered"
        skipped += row.state == "skipped"
        if row.state is None:
            if row.response is not None:
                status = "bound"
            else:
                status = "unknown" if row.dispatched is not None else "reserved"
        elif row.state in ("invalid", "released"):
            status = row.state
        if row.issued is not None:
            check(
                row.sample,
                row.slot,
                sum(row.postings[0].prior[2]),
                current.ordinary.get(row.operation, -1),
            )
            latest = row.dispatched or row.issued
        operations.add(row.operation)
        responses.add(row.response)
        prior.append((row.sample, row.slot, spent))
    if request is not None:
        operation, sample, slot, day_used, ordinary = request
        if not operation.int or operation in operations:
            raise PermissionError("Missing or reused operation identity.")
        check(sample, slot, used=day_used, allowance=ordinary)
    return Balance(
        event.closure.posted,
        additional,
        held,
        answered,
        skipped,
        status,
        digest(["prefix-balance-v1", reviewed, head, event.ledger]),
    )
