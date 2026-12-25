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
    link = draft.continuation
    saved = link.draft if link else None
    row = view.third
    if (saved is None) != (row is None):
        raise ValueError("Missing or unrelated historical ledger.")
    if saved is not None:
        if (
            not link
            or link.original_seal != original.seal
            or link.operations != tuple(item.operation for item in view.records)
            or row is None
            or row.slot != 3
            or row.state != "answered"
            or row.owner != old.owner
            or row.study in (old.rules.study, new.rules.study)
            or row.sample in (*original.budget.samples, *draft.budget.samples)
            or row.approval in (old.approval, new.approval)
            or row.operation != saved.operation
            or row.response != saved.response_hash
            or row.issued is None
            or row.dispatched is None
            or not event.closure.stopped <= row.issued <= row.dispatched
            or not row.dispatched <= saved.completed < new.opens
            or row.consumed != saved.consumed
            or row.reconcile(view.policy) != (0, saved.consumed)
            or digest(row.model_dump(mode="json")) != saved.ledger
            or any(r.response == row.response for r in view.records)
            or event.closure.posted + saved.consumed
            > min(original.budget.phases[0], draft.budget.phases[0])
        ):
            raise ValueError("Different or unsettled historical ledger.")
    books = view.review_books
    if (link is not None and link.review is not None) != (books is not None):
        raise ValueError("Missing or unrelated review history.")
    recovered = view.recovery_books
    if (link is not None and link.recovery is not None) != (recovered is not None):
        raise ValueError("Missing or unrelated recovered settlement.")
    recheck = view.recheck_books
    if (link is not None and link.recheck is not None) != (recheck is not None):
        raise ValueError("Missing or unrelated recheck history.")
    sealed = view.sealed_books
    if (link is not None and link.sealed is not None) != (sealed is not None):
        raise ValueError("Missing or unrelated sealed pair.")
    paid = event.closure.posted + (saved.consumed if saved else 0)
    caps = [draft.budget]
    # Each predecessor budget already excludes its own inherited charges.
    # Walk backwards, subtracting only physical settlements since that issue.
    # Count the second subject's paid positions once against older caps.
    debit = draft.comparison_debit
    if sealed:
        if not books or not recovered or not recheck or not row:
            raise ValueError("Incomplete first-lane settlement.")
        sealed.verify(draft, view.policy, view.records, books, recovered, recheck)
        if any(r.request == row.request for r in sealed.records):
            raise ValueError("Repeated completed first-lane request.")
        debit += sealed.consumed
        caps.append(sealed.registration.budget.after_research(debit))
    if recheck:
        if not books or not recovered or not row:
            raise ValueError("Incomplete recheck history.")
        recheck.verify(draft, view.policy, view.records, books, recovered)
        if any(r.request == row.request for r in recheck.records):
            raise ValueError("Duplicate historical request.")
        debit += recheck.consumed
        caps.append(recheck.registration.budget.after_research(debit))
    if books:
        books.verify(draft, view.policy, view.records)
        if recovered:
            recovered.verify(draft, view.policy, view.records, books)
            if row is None or recovered.record.request == row.request:
                raise ValueError("Duplicate historical request.")
            debit += recovered.recovery.consumed
            caps.append(recovered.registration.budget.after_research(debit))
        debit += books.consumed
        caps.append(books.registration.budget.after_research(debit))
        paid += debit
    caps.append(original.budget.after_research(paid))
    research = min(b.research for b in caps)
    review = min(b.review for b in caps)
    result = draft.budget.model_copy(
        update={
            "total": min(research + review, *(b.total for b in caps)),
            "research": research,
            "review": review,
            "phases": tuple(map(min, *(b.phases for b in caps))),
            "items": tuple(map(min, *(b.items for b in caps))),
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
    saved = target.continuation.draft if target.continuation else None
    books = view.review_books
    carried = books.records[:-1] if books else ()
    recovery = view.recovery_books
    history = books.records if books else ()
    if recovery:
        carried = (*carried, recovery.record)
        history = (*history, recovery.record)
    recheck = view.recheck_books
    if recheck:
        carried = (*carried, *recheck.records[:-1])
        history = (*history, *recheck.records)
    sealed = view.sealed_books
    if sealed:
        carried = (*carried, *sealed.records)
        history = (*history, *sealed.records)
    comparison = target.comparison
    width = len(prefix) + int(saved is not None) + len(carried)
    offset = width + len(target.second_execution)
    index = len(rows) + offset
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

    # Never add a duplicate logical slot. Prior failures count against the
    # first subject's language and resolution phases respectively. The suffix
    # ceiling already includes both for aggregate research and batch spending.
    phases = list(whole.phases)
    for phase, closed in ((3, books), (4, recheck)):
        if closed:
            debit = closed.records[-1].consumed
            if debit is None or debit >= phases[phase]:
                raise ValueError("Uncovered prior review.")
            phases[phase] -= debit
    first = whole.model_copy(update={"phases": tuple(phases)})

    def check(subject: UUID, position: int, used: int, allowance: int) -> None:
        combined = first if subject == schedule[0][0] else whole
        for budget, start in ((combined, 0), (proof.budget, width)):
            if comparison and start == 0:
                budget = budget.after_research(target.comparison_debit)
            if comparison and subject == proof.budget.samples[1] and position == 3:
                # Only the whole-study view still includes these two costs.
                # Both views must enforce the original per-sample phase cap.
                budget = budget.model_copy(
                    update={
                        "phases": (
                            budget.phases[0] - comparison.consumed,
                            *budget.phases[1:],
                        )
                    }
                )
            if target.frozen and subject == proof.budget.samples[1]:
                # Prior position eight failed. It has a real charge but no
                # accepted answer and must never become a second logical slot.
                limits = list(budget.phases)
                limits[2] -= target.frozen.amounts[4]
                budget = budget.model_copy(update={"phases": tuple(limits)})
            budget.check(
                tuple(prior[start:]),
                sample=subject,
                slot=position,
                day_used=used,
                ordinary=allowance,
                authorized_day=current.day,
            )

    previous_requests = {row.request for row in (*prefix, *history)}
    if view.third:
        previous_requests.add(view.third.request)
    operations = set(proof.operations)
    responses = {r.response for r in prefix}
    historical = event.closure.posted
    if saved is not None:
        if saved.operation in operations or saved.response_hash in responses:
            raise ValueError("Reused historical operation or response.")
        operations.add(saved.operation)
        responses.add(saved.response_hash)
        prior.append((schedule[0][0], 3, saved.consumed))
        historical += saved.consumed
    if books:
        for past in history:
            if past.operation in operations or (
                past.response is not None and past.response in responses
            ):
                raise ValueError("Reused historical review or response.")
            operations.add(past.operation)
            responses.add(past.response)
        for past in carried:
            if past.consumed is None:
                raise ValueError("Missing predecessor charge.")
            prior.append((schedule[0][0], past.slot, past.consumed))
        historical += books.consumed
        if recovery:
            historical += recovery.recovery.consumed
        if recheck:
            historical += recheck.consumed
        if sealed:
            historical += sealed.consumed
    if comparison:
        if operations.intersection(
            comparison.operations
        ) or previous_requests.intersection(comparison.inputs):
            raise ValueError("Reused comparison operation.")
        operations.update(comparison.operations)
        previous_requests.update(comparison.inputs)
        historical += comparison.consumed
    if third := target.third:
        if (
            third.operation in operations
            or third.response_hash in responses
            or third.request in previous_requests
        ):
            raise ValueError("Reused comparison settlement.")
        operations.add(third.operation)
        previous_requests.add(third.request)
        responses.add(third.response_hash)
        historical += third.consumed
    if frozen := target.frozen:
        if (
            operations.intersection(frozen.identities)
            or responses.intersection(frozen.responses)
            or previous_requests.intersection(frozen.requests)
        ):
            raise ValueError("Repeated frozen comparison operation or receipt.")
        operations.update((*frozen.operations, frozen.failed))
        responses.update(frozen.responses)
        previous_requests.update(frozen.requests)
        historical += sum(frozen.amounts)
    latest = order.opens
    held = 0
    additional = 0
    skipped = sum(r.state == "skipped" for r in carried)
    answered = offset - skipped
    status: Status = "complete" if index == len(schedule) else "open"
    for i, (raw, key) in enumerate(zip(rows, current.custody, strict=True), offset):
        row = checked_position(order, schedule[i], raw, key, latest)
        if (
            row.operation in operations
            or (target.frozen and i == offset and row.state == "skipped")
            or (recheck and not sealed and i == width and row.state == "skipped")
            or row.request is not None
            and row.request in previous_requests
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
        historical,
        additional,
        held,
        answered,
        skipped,
        status,
        digest(["prefix-balance-v1", reviewed, head, event.ledger]),
    )
