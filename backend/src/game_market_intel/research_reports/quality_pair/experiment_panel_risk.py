"""Reconcile panel attempts against sealed research and prior blind contacts.

The independent reader must check custody, withdrawals, physical submissions
(including failures), other activity and new evidence before projecting history.
The decision pin and approved panel protocol come from separate custody. This
calculation cannot authorize a contact, resolve a hold or validate a vote.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid5

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc

from ..cost_policy import ResearchCostPolicy
from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_accounting import Balances, Record, checked_position
from .experiment_admission import Registration
from .experiment_batch import Order, charges
from .experiment_budget import Amount, Budget
from .experiment_journal import CITATION_INHERITED, Ticket
from .experiment_panel_compact import CHOICE, CITATION, COMBINED, ORDERED
from .experiment_protocol import SLOTS
from .experiment_risk import Check, reconcile

UNIT = 255_076_000
R2_LIMIT = 36 * UNIT
BLIND_LIMIT = R2_LIMIT + UNIT
TOTAL_LIMIT = 14_000_000_000
SUBMISSION_LIMIT = 82
PRIOR_FEE = 13_274_675
COMBINED_LIMIT = BLIND_LIMIT + PRIOR_FEE
COMBINED_CALLS = SUBMISSION_LIMIT + 1
COMBINED_FEE = 11_908_300
ORDERED_LIMIT = COMBINED_LIMIT + COMBINED_FEE
ORDERED_CALLS = COMBINED_CALLS + 1
ORDERED_TOTAL = 9_600_713_295
ORDERED_FEES = (12_613_925, 11_690_180, 12_623_305, 11_745_430, 10_903_930)
CITATION_CALLS = 86
CITATION_LIMIT = 8_757_343_745
CITATION_TOTAL = 8_895_062_065
CITATION_FEE = 12_513_425
# R6 keeps the same three inherited slots and carries one paid R5 invalid.
CHOICE_CALLS = CITATION_CALLS + 1
CHOICE_LIMIT = CITATION_LIMIT + CITATION_FEE
CHOICE_TOTAL = CITATION_TOTAL + CITATION_FEE
# The replacement changes the execution grant, never the R6 review method.
# Carry the unresolved R6 contact at its full reservation in addition to R1.
REPLACEMENT_CALLS = CHOICE_CALLS + 1
REPLACEMENT_LIMIT = CHOICE_LIMIT + UNIT
REPLACEMENT_TOTAL = CHOICE_TOTAL + UNIT
# SC170 carries SC169's unconfirmed fourth position on a third separate book entry.
INLINE_CALLS = REPLACEMENT_CALLS + 1
INLINE_LIMIT = REPLACEMENT_LIMIT + UNIT
INLINE_TOTAL = REPLACEMENT_TOTAL + UNIT

# SC171. Carry the inline submission as an additional unresolved liability.
BLOCKS_CALLS = INLINE_CALLS + 1
BLOCKS_LIMIT = INLINE_LIMIT + UNIT
BLOCKS_TOTAL = INLINE_TOTAL + UNIT

# SC172 keeps SC171's review method and accounts for its unresolved contact.
RENEWED_CALLS = BLOCKS_CALLS + 1
RENEWED_LIMIT = BLOCKS_LIMIT + UNIT
RENEWED_TOTAL = BLOCKS_TOTAL + UNIT


def panel_limits(
    protocol: Hash,
    *,
    replacement: bool = False,
    inline: bool = False,
    blocks: bool = False,
    renewed: bool = False,
) -> tuple[int, int, int]:
    """Physical submissions, cumulative blind exposure and full batch exposure."""
    if blocks or renewed:
        if protocol != CHOICE or not replacement or inline or not blocks:
            raise ValueError("Incomplete block execution history.")
        if renewed:
            return RENEWED_CALLS, RENEWED_LIMIT, min(RENEWED_TOTAL, TOTAL_LIMIT)
        return BLOCKS_CALLS, BLOCKS_LIMIT, min(BLOCKS_TOTAL, TOTAL_LIMIT)
    if inline:
        if protocol != CHOICE or not replacement:
            raise ValueError("Incomplete execution history.")
        return INLINE_CALLS, INLINE_LIMIT, min(INLINE_TOTAL, TOTAL_LIMIT)
    if replacement:
        if protocol != CHOICE:
            raise ValueError("No replacement grant for this review method.")
        return REPLACEMENT_CALLS, REPLACEMENT_LIMIT, min(REPLACEMENT_TOTAL, TOTAL_LIMIT)
    if protocol == CHOICE:
        return CHOICE_CALLS, CHOICE_LIMIT, min(CHOICE_TOTAL, TOTAL_LIMIT)
    if protocol == CITATION:
        return CITATION_CALLS, CITATION_LIMIT, min(CITATION_TOTAL, TOTAL_LIMIT)
    if protocol == ORDERED:
        return ORDERED_CALLS, ORDERED_LIMIT, min(ORDERED_TOTAL, TOTAL_LIMIT)
    if protocol == COMBINED:
        return COMBINED_CALLS, COMBINED_LIMIT, TOTAL_LIMIT
    return SUBMISSION_LIMIT, BLIND_LIMIT, TOTAL_LIMIT


class ExcludedReview(Frozen):
    """One settled invalid contact. No vote or model text."""

    seal: Hash
    study: UUID
    ticket: UUID
    operation: UUID
    pin: Hash
    request: Hash
    response: Hash
    decision: Hash
    paid: Amount
    closed: datetime

    @property
    def identities(self) -> set[UUID]:
        return {self.study, self.ticket, self.operation}

    @property
    def pins(self) -> set[Hash]:
        return {self.seal, self.pin, self.request, self.response, self.decision}

    def check(
        self,
        floor: datetime,
        order: Order,
        reserved: set[UUID],
        *,
        fee: int = PRIOR_FEE,
        position: Literal[1, 4] = 1,
    ) -> None:
        require_utc(self.closed)
        ids, pins = self.identities, self.pins
        if (
            len(ids) != 3
            or not all(key.int for key in ids)
            or ids & reserved
            or len(pins) != 5
            or "0" * 64 in pins
            or self.operation != uuid5(self.ticket, f"blind-v1/{position}")
            or self.paid != fee
            or not floor <= self.closed <= order.opens
        ):
            raise ValueError("Invalid closed review or overlapping exposure.")


class OrderedEntry(Frozen):
    """One paid R4 attempt, identified without a ballot."""

    operation: UUID
    pin: Hash
    request: Hash
    response: Hash
    paid: Amount
    evidence: Hash
    review_seal: Hash | None


class OrderedHistory(Frozen):
    """Keep all five payments and only the three eligible R4 seals.

    The fourth entry is paid but outside the inherited cell. Its missing
    seal here reflects the projection scope, not a failed historical vote.
    """

    seal: Hash
    study: UUID
    ticket: UUID
    closed: datetime
    decision: Hash
    binding: Hash
    opened: datetime
    entries: tuple[OrderedEntry, ...] = Field(min_length=5, max_length=5)

    @property
    def identities(self) -> set[UUID]:
        return {self.study, self.ticket, *(e.operation for e in self.entries)}

    @property
    def pins(self) -> set[Hash]:
        result = {self.seal, self.decision, self.binding}
        for entry in self.entries:
            result.update((entry.pin, entry.request, entry.response, entry.evidence))
            if entry.review_seal is not None:
                result.add(entry.review_seal)
        return result

    def check(
        self,
        floor: datetime,
        order: Order,
        reserved: set[UUID],
        seen: set[Hash | None],
    ) -> None:
        require_utc(self.opened)
        require_utc(self.closed)
        ids, pins = self.identities, self.pins
        if (
            not floor <= self.opened < self.closed <= order.opens
            or len(ids) != 7
            or not all(key.int for key in ids)
            or ids & reserved
            or len(pins) != 3 + 5 * 4 + CITATION_INHERITED
            or "0" * 64 in pins
            or seen.intersection(pins)
            or tuple(e.paid for e in self.entries) != ORDERED_FEES
            or any(
                e.operation != uuid5(self.ticket, f"blind-v1/{i}")
                or (e.review_seal is not None) != (i <= CITATION_INHERITED)
                for i, e in enumerate(self.entries, 1)
            )
        ):
            raise ValueError("Different ordered history, seals or expenses.")

    def reference(self, binding: Hash, position: int) -> Hash:
        if type(position) is not int or not 1 <= position <= CITATION_INHERITED:
            raise ValueError("Only the complete historical cell can be referenced.")
        seal = self.entries[position - 1].review_seal
        if seal is None:
            raise ValueError("An inherited position requires a historical seal.")
        text = f"gml-cell-v5:{binding}:{self.decision}:{position}:{seal}"
        return sha256(text.encode("ascii")).hexdigest()


class UnresolvedChoice(Frozen):
    """Closed R6 execution, still held. Never a settlement or a ballot."""

    seal: Hash
    study: UUID
    ticket: UUID
    operation: UUID
    pin: Hash
    request: Hash
    decision: Hash
    binding: Hash
    held: Amount
    checked: datetime
    closed: datetime

    @property
    def identities(self) -> set[UUID]:
        skipped = (uuid5(self.ticket, f"blind-v1/{i}") for i in (1, 2, 3))
        return {self.study, self.ticket, self.operation, *skipped}

    @property
    def pins(self) -> set[Hash]:
        return {self.seal, self.pin, self.request, self.decision, self.binding}

    def check(
        self, floor: datetime, order: Order, reserved: set[UUID], seen: set[Hash | None]
    ) -> None:
        require_utc(self.checked)
        require_utc(self.closed)
        ids, pins = self.identities, self.pins
        if (
            order.rules.review_protocol != CHOICE
            or self.operation != uuid5(self.ticket, "blind-v1/4")
            or self.held != UNIT
            or not floor < self.checked <= self.closed <= order.opens
            or len(ids) != 6
            or not all(key.int for key in ids)
            or ids & reserved
            or len(pins) != 5
            or "0" * 64 in pins
            or seen.intersection(pins)
        ):
            raise ValueError("Different R6 contact, closure or reservation.")


class PanelHistory(Frozen):
    """The original exposure and unresolved list cover R1 only."""

    version: Literal["paired-panel-risk-r2"]
    order: Order
    budget: Budget
    ticket: Ticket
    withdrawn: datetime
    checks: tuple[Check, Check, Check, Check]
    heads: tuple[Hash, Hash]
    positions: tuple[UUID, ...] = Field(min_length=46, max_length=46)
    submissions: tuple[UUID, ...] = Field(min_length=42, max_length=45)
    research_paid: Amount
    exposure: Amount
    unresolved: tuple[UUID, ...]
    new_evidence: bool
    excluded: ExcludedReview | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    prior_combined: ExcludedReview | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    prior_ordered: OrderedHistory | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    prior_citation: ExcludedReview | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    prior_choice: UnresolvedChoice | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    prior_launch: UnresolvedChoice | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    prior_inline: UnresolvedChoice | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    prior_blocks: UnresolvedChoice | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @property
    def contacts(self) -> tuple[UnresolvedChoice, ...]:
        sequence = (
            self.prior_choice,
            self.prior_launch,
            self.prior_inline,
            self.prior_blocks,
        )
        present = tuple(c for c in sequence if c is not None)
        if sequence[: len(present)] != present:
            raise ValueError("Missing earlier unresolved R6 contact.")
        return present

    @property
    def legacy_held(self) -> int:
        return UNIT + sum(contact.held for contact in self.contacts)

    def covered(
        self, balances: Balances, day: date, spent: int, *, reserved: bool
    ) -> bool:
        """Keep historical holds and a current reservation disjoint in each book."""
        current = UNIT if reserved else 0
        if not self.contacts:
            # Historical grants checked cumulative floors, not joint isolation.
            return all(
                balance[0] >= UNIT + current and balance[1] >= spent
                for balance in balances[:2]
            )
        # Each old confirmation is bound to its original UTC reservation day.
        # Only a new reservation can occupy an executor under joint isolation.
        daily = UNIT if self.checks[-1].checked.date() == day else 0
        for contact in self.contacts:
            if contact.checked.date() == day:
                daily += contact.held
        if self.prior_blocks is not None:
            # The independent transfer receipt binds each of the five original
            # assessments. Other assessments may coexist on the same books.
            exposure = self.legacy_held
            return (
                balances[2][0] == current
                and balances[2][2] >= daily
                and all(
                    balance[0] == current
                    and balance[1] >= spent
                    and balance[2] >= exposure
                    and balance[3] == int(reserved)
                    for balance in balances[:2]
                )
            )
        return balances[2][0] == daily + current and all(
            balance[0] == self.legacy_held + current
            and balance[1] >= spent
            and balance[3] == int(reserved)
            for balance in balances[:2]
        )

    @property
    def exclusions(self) -> tuple[ExcludedReview, ...]:
        failed = (self.excluded, self.prior_combined, self.prior_citation)
        return tuple(e for e in failed if e is not None)

    def pin(
        self,
        old: Record,
        order: Order,
        budget: Budget,
        ticket: UUID,
        deadline: datetime,
    ) -> Hash:
        """Bind enrollment before the actual opening time and panel key exist."""
        require_utc(deadline)
        if not ticket.int or not order.opens < deadline <= order.closes:
            raise ValueError("Invalid panel enrollment.")
        protocol = order.rules.review_protocol
        mixed = protocol in (CITATION, CHOICE)
        if (
            (mixed or protocol in (COMBINED, ORDERED)) != (self.excluded is not None)
            or (mixed or protocol == ORDERED) != (self.prior_combined is not None)
            or mixed != (self.prior_ordered is not None)
            or (protocol == CHOICE) != (self.prior_citation is not None)
        ):
            raise ValueError("Missing or unexpected earlier payment.")
        reserved = {
            ticket,
            self.ticket.ticket,
            self.order.rules.study,
            order.rules.study,
            order.owner,
            old.operation,
            *self.positions,
            *self.submissions,
            *self.unresolved,
            *self.budget.samples,
            *budget.samples,
        }
        seen = {old.pin, old.request, self.ticket.binding, *self.heads}
        floor = self.withdrawn
        for failed, fee in (
            (self.excluded, PRIOR_FEE),
            (self.prior_combined, COMBINED_FEE),
        ):
            if failed is None:
                continue
            failed.check(floor, order, reserved, fee=fee)
            repeated = failed is self.prior_combined and failed.closed == floor
            if repeated or seen.intersection(failed.pins):
                raise ValueError("Repeated or unordered historical review.")
            reserved.update(failed.identities)
            seen.update(failed.pins)
            floor = failed.closed
        ordered, citation = self.prior_ordered, self.prior_citation
        if ordered is not None:
            ordered.check(floor, order, reserved, seen)
            if citation is not None:
                citation.check(
                    ordered.closed,
                    order,
                    reserved | ordered.identities,
                    fee=CITATION_FEE,
                    position=4,
                )
                if (
                    citation.closed == ordered.closed
                    or seen.intersection(citation.pins)
                    or ordered.pins & citation.pins
                ):
                    raise ValueError("Repeated or unordered citation review.")
        if self.contacts:
            if ordered is None or citation is None:
                raise ValueError("Incomplete R6 history.")
            floor = citation.closed
            reserved.update(ordered.identities | citation.identities)
            seen.update(ordered.pins | citation.pins | {order.approval, protocol})
            for contact in self.contacts:
                contact.check(floor, order, reserved, seen)
                reserved.update(contact.identities)
                seen.update(contact.pins)
                floor = contact.closed
        return digest(
            [
                self.model_dump(mode="json"),
                old.model_dump(mode="json"),
                order.key,
                order.rules.review_protocol,
                budget.key,
                str(ticket),
                deadline.isoformat(),
            ]
        )


@dataclass(frozen=True)
class PanelExposure:
    """USD nanos. The old contact has no place among the R2 positions."""

    legacy_held: int
    research_paid: int
    review_paid: int
    submissions: int
    remaining_positions: int

    @property
    def ceiling(self) -> int:
        future = self.remaining_positions * UNIT
        return self.research_paid + self.legacy_held + self.review_paid + future


def verify_legacy(
    registration: Registration,
    history: PanelHistory,
    *,
    paid: tuple[UUID, ...],
    positions: tuple[UUID, ...],
    panel: Hash,
    heads: tuple[Hash, Hash],
) -> None:
    """Bind SC161 to independent closed-lane and payment reads before R2.

    Positions and their paid subsequence follow lane then slot order. Actual
    submissions include three failed predecessors in physical ledger order.
    The reader still verifies individual charges and the sealed skip decisions.
    reconcile_panel separately requires the pending contact's exact ledger.
    """
    registration.pack()
    h = PanelHistory.model_validate_json(history.model_dump_json())
    require_utc(h.withdrawn)
    ticket = h.ticket
    link, frozen = registration.continuation, registration.frozen
    if (
        not link
        or not link.draft
        or not link.review
        or not link.recovery
        or not link.recheck
        or not link.sealed
        or not link.lookup_retry
        or not registration.third
        or not frozen
        or h.order != registration.order
        or h.budget != registration.budget
        or ticket.lane
        or ticket.stopped != h.withdrawn
        or ticket.binding != panel
        or h.heads != heads
        or len({panel, *heads}) != 3
        or "0" * 64 in {panel, *heads}
        or positions != h.positions
        or positions[:23] != link.execution_positions
        or positions[23:30] != registration.second_execution
    ):
        raise ValueError("Missing SC161 closure or different historical panel.")

    ticket.schedule(h.order)
    ticket.references(registration)
    failed = (link.review.failed, link.recheck.failed, frozen.failed)
    attempts = {*positions, *failed}
    reserved = {
        registration.trial,
        h.order.owner,
        h.order.rules.study,
        *h.budget.samples,
        link.origin,
        link.ticket,
        link.draft.previous,
        link.review.ticket,
        link.recovery.ticket,
        link.recheck.ticket,
        link.sealed.ticket,
        *(link.lookup_retry.identities - set(registration.second_prefix)),
        frozen.study,
        frozen.sample,
        frozen.ticket,
    }
    pending = uuid5(ticket.ticket, "blind-v1/1")
    answered = set(paid)
    if (
        len(attempts) != 49
        or any(not op.int for op in attempts)
        or attempts & reserved
        or ticket.ticket in attempts | reserved
        or pending in attempts | reserved
        or len(paid) != 42
        or tuple(op for op in positions if op in answered) != paid
        or len(h.submissions) != 45
        or set(h.submissions) != answered.union(failed)
    ):
        raise ValueError("Different research addresses or physical submissions.")

    # SC161 inherits ReviewBooks and RecheckBooks with three verified skips.
    # A second-lane revision and its recheck are always taken or skipped together.
    prior_skips = {positions[8], positions[9], positions[16]}
    if set(positions[:23]) - answered != prior_skips or not answered.issuperset(
        registration.second_execution
    ):
        raise ValueError("Different paid prefix or historical skip.")
    for slot in SLOTS:
        index = 23 + 7 + slot.ordinal - 1
        sent = positions[index] in answered
        if (
            slot.purpose in ("content_review", "language", "final_review")
            and not sent
            or slot.purpose in ("content_recheck", "language_recheck")
            and sent != (positions[index - 1] in answered)
        ):
            raise ValueError("Missing required position or partial repair pair.")

    known = (
        link.draft.consumed
        + link.review.consumed
        + link.recovery.consumed
        + link.recheck.consumed
        + link.sealed.consumed
        + registration.comparison_debit
    )
    if (
        h.new_evidence
        or h.unresolved != (pending,)
        or h.research_paid < known
        or h.exposure != h.research_paid + UNIT
        or h.exposure + R2_LIMIT > TOTAL_LIMIT
    ):
        raise ValueError("Missing research costs or changed old risk.")
    latest = ticket.opens
    stages = ("admit", "reserve", "dispatch", "confirm")
    for stage, check in zip(stages, h.checks, strict=True):
        require_utc(check.checked)
        check.verify(h.budget, R2_LIMIT if stage == "admit" else UNIT)
        if (
            check.reason != stage
            or check.ticket != ticket.ticket
            or check.operation != (None if stage == "admit" else pending)
            or not latest <= check.checked <= h.withdrawn
            or check.checked >= ticket.deadline
        ):
            raise ValueError("Foreign or late historical risk evidence.")
        latest = check.checked


def _legacy(history: PanelHistory, old: Record, policy: ResearchCostPolicy) -> None:
    h = history
    require_utc(h.withdrawn)
    ticket = h.ticket
    pending = uuid5(ticket.ticket, "blind-v1/1")
    research = set(h.positions)
    submitted = set(h.submissions)
    if (
        h.new_evidence
        or h.unresolved != (pending,)
        or len(h.order.selections) != 2
        or ticket.lane
        or old.operation != pending
        or old.response is not None
        or old.dispatched is None
        or old.reconcile(policy) != (UNIT, 0)
        or old.issued is None
        or old.issued < ticket.opens
        or h.checks[-1].checked > h.withdrawn
        or len(set(h.heads)) != 2
        or "0" * 64 in h.heads
        or len(research) != 46
        or len(submitted) != len(h.submissions)
        or len(research & submitted) != 42
        or any(not k.int for k in research | submitted)
        or pending in research | submitted
        or h.exposure != h.research_paid + UNIT
    ):
        raise ValueError("Changed historical exposure or incomplete custody.")
    reconcile(
        h.order,
        h.budget,
        ticket,
        (old,),
        h.checks,
        seal=h.budget.key,
        day_receipt=h.budget.daily.receipt if h.budget.daily else None,
    )


def reconcile_panel(
    history: PanelHistory,
    old: Record,
    order: Order,
    ticket: Ticket,
    records: tuple[Record, ...],
    *,
    expected: Hash,
    protocol: Hash,
    deadline: datetime,
    binding: Hash,
    budget: Budget,
    policy: ResearchCostPolicy,
    checks: tuple[Check, ...],
    custody: tuple[Hash, ...],
) -> PanelExposure:
    """Audit settlement independently of scoring. Skips never transfer capacity.

    R5 and R6 inherit only the complete first R4 cell. Five R4 charges
    follow their original slots. R6 also carries the invalid R5 contact at
    the fourth logical position. It grants neither a vote nor a free slot.
    """
    policy.check_execution()
    ticket = Ticket.model_validate_json(ticket.model_dump_json())
    schedule = ticket.schedule(order)
    h = PanelHistory.model_validate_json(history.model_dump_json())
    old = Record.model_validate_json(old.model_dump_json())
    _legacy(h, old, policy)
    previous = h.order
    exclusions = h.exclusions
    extra = sum(failed.paid for failed in exclusions)
    prior_calls = len(h.submissions) + 1 + len(exclusions)
    limit, blind, total = panel_limits(
        protocol,
        replacement=bool(h.contacts),
        inline=h.prior_launch is not None and h.prior_inline is None,
        blocks=h.prior_inline is not None,
        renewed=h.prior_blocks is not None,
    )
    blocked = {*h.positions, *h.submissions, old.operation, h.ticket.ticket}
    for choice in h.contacts:
        if binding in choice.pins:
            raise ValueError("Reused R6 panel binding.")
        blocked.update(choice.identities)
        prior_calls += 1
    for failed in exclusions:
        blocked.update(failed.identities)
    ordered = h.prior_ordered
    inherited = 0
    if ordered is not None:
        blocked.update(ordered.identities)
        extra += sum(e.paid for e in ordered.entries)
        prior_calls += len(ordered.entries)
        inherited = CITATION_INHERITED
        if (
            len(h.submissions) != 45
            or (
                not policy.synthetic
                and h.research_paid != CITATION_TOTAL - CITATION_LIMIT
            )
            or binding in ordered.pins
            or (h.prior_citation is not None and binding in h.prior_citation.pins)
        ):
            raise ValueError("Different citation history or binding.")
    # Admission remains conservative for all 36 logical positions. Only
    # positions after the inherited cell can consume a new allowance.
    physical = len(schedule) - inherited
    if (
        h.pin(old, order, budget, ticket.ticket, deadline) != expected
        or ticket.binding != binding
        or ticket.deadline > min(deadline, ticket.opens + timedelta(hours=3))
        or order.owner != previous.owner
        or order.rules.study == previous.rules.study
        or order.approval in (previous.approval, "0" * 64)
        or protocol in (previous.rules.review_protocol, "0" * 64)
        or order.rules.review_protocol != protocol
        or tuple(s.steam for s in order.selections)
        != tuple(s.steam for s in previous.selections)
        or order.opens < h.withdrawn
        or ticket.lane
        or ticket.ticket in blocked
        or ticket.binding in (h.ticket.binding, "0" * 64)
        or charges()[23:] != (UNIT,) * 18
        or budget.review != R2_LIMIT
        or budget.total < R2_LIMIT
        or budget.phases[5:] != (9 * UNIT, 9 * UNIT)
        or budget.items[23:] != (UNIT,) * 18
        or len(schedule) != 36
        or h.research_paid + h.legacy_held + extra + physical * UNIT > total
        or h.legacy_held + extra + physical * UNIT > blind
        or prior_calls + physical > limit
        or len(records) != len(custody)
    ):
        raise ValueError("Different panel, protocol or risk limits.")
    day = budget.daily.receipt if budget.daily else None
    ordinary = reconcile(
        order,
        budget,
        ticket,
        records,
        checks,
        seal=budget.key,
        day_receipt=day,
    )
    # Account and site are cumulative. A new UTC day has its own book.
    floor = h.research_paid + extra
    minimum: dict[UUID | None, int] = {None: floor}
    for record in records:
        minimum[record.operation] = floor
        if record.state == "answered" and record.consumed is not None:
            floor += record.consumed
    if any(
        not h.covered(
            gate.balances,
            gate.checked.date(),
            minimum[gate.operation],
            reserved=gate.reason != "admit",
        )
        for gate in checks
    ):
        raise ValueError("Missing historical hold or spend in current books.")

    latest = ticket.opens
    seen = {old.pin, old.request}
    for choice in h.contacts:
        seen.update(choice.pins)
    for failed in exclusions:
        seen.update(failed.pins)
    if ordered is not None:
        seen.update(ordered.pins)
    paid: list[tuple[UUID, int, int]] = []
    for i, (raw, key) in enumerate(zip(records, custody, strict=True)):
        row = checked_position(order, schedule[i], raw, key, latest)
        if (
            ordered is not None
            and i < inherited
            and (row.state != "skipped" or row.pin != ordered.reference(binding, i + 1))
        ):
            raise ValueError("Missing or changed inherited position.")
        held, spent = row.reconcile(policy, inherited=i < inherited)
        if (
            row.operation in blocked
            or row.operation != uuid5(ticket.ticket, f"blind-v1/{i + 1}")
            or row.state not in ("answered", "skipped")
            or held
            or row.pin in seen
            or (ordered is not None and row.evidence in ordered.pins)
            or (h.prior_citation is not None and row.evidence in h.prior_citation.pins)
            or any(row.evidence in contact.pins for contact in h.contacts)
        ):
            raise ValueError("Unsettled or repeated blind position.")
        blocked.add(row.operation)
        seen.add(row.pin)
        if row.state == "skipped":
            continue
        if any(
            not h.covered(
                posting.prior,
                posting.account_day,
                minimum[row.operation],
                reserved=posting.reason == "settle",
            )
            or not h.covered(
                posting.balances,
                posting.account_day,
                minimum[row.operation] + posting.spent_change,
                reserved=posting.reason == "reserve",
            )
            for posting in row.postings
        ):
            raise ValueError("Historical hold or spend missing after settlement.")
        if row.request in seen or row.response in seen or row.request == row.response:
            raise ValueError("Repeated blind contact or result.")
        seen.update((row.request, row.response))
        budget.check(
            tuple(paid),
            sample=row.sample,
            slot=row.slot,
            day_used=sum(row.postings[0].prior[2]),
            ordinary=ordinary[row.operation],
            authorized_day=day,
        )
        latest = row.dispatched or latest
        paid.append((row.sample, row.slot, spent))
    return PanelExposure(
        h.legacy_held,
        h.research_paid,
        extra + sum(cost for _, _, cost in paid),
        prior_calls + len(paid),
        len(schedule) - max(len(records), inherited),
    )
