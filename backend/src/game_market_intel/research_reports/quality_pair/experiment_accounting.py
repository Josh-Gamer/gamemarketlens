"""Reconcile a serial comparison with independently pinned operation receipts.

Read only. No balances can be added together. Background product activity may
change a balance between transactions, never within a single posting.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc

from ..cost_policy import ResearchCostPolicy
from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .content import Row
from .experiment_batch import Order, charges, output_caps
from .experiment_budget import Budget

type Amount = Annotated[int, Field(ge=0, strict=True)]
type Balance = tuple[Amount, Amount, Amount, Amount]
type Balances = tuple[Balance, Balance, tuple[Amount, Amount, Amount]]
type Final = Literal["answered", "invalid", "released", "skipped"]


class Posting(Frozen):
    reason: Literal["reserve", "settle", "release"]
    account_day: date
    held_change: int = Field(strict=True)
    spent_change: Amount
    prior: Balances
    balances: Balances

    def check(self, day: date, reason: str, held: int, spent: int) -> None:
        if (self.reason, self.account_day, self.held_change, self.spent_change) != (
            reason,
            day,
            held,
            spent,
        ):
            raise ValueError("Posting differs from the operation.")
        for prev, after in zip(self.prior, self.balances, strict=True):
            movement = tuple(b - a for a, b in zip(prev, after, strict=True))
            if movement != (held, spent, 0, 1 if held > 0 else -1)[: len(prev)]:
                raise ValueError(
                    "A balance, prior assessment or activity count changed."
                )


class Record(Frozen):
    """Private ledger projection. No authorization nonce, login or report content."""

    study: UUID
    owner: UUID
    approval: Hash
    sample: UUID
    operation: UUID
    slot: int = Field(strict=True, ge=1, le=41)
    pin: Hash
    request: Hash | None
    issued: datetime | None
    dispatched: datetime | None
    response: Hash | None
    state: Final | None
    consumed: Amount | None
    evidence: Hash | None
    bill: Row | None
    postings: tuple[Posting, ...] = Field(max_length=2)

    def binding(self) -> Hash:
        """Also produced independently by the execution custody reader."""
        return digest(self.model_dump(mode="json", exclude={"postings"}))

    def reconcile(
        self, policy: ResearchCostPolicy, *, inherited: bool = False
    ) -> tuple[int, int]:
        """Only a separately verified R5 first cell can use inherited no-calls."""
        if type(inherited) is not bool or (
            inherited and (self.state != "skipped" or self.slot not in (24, 25, 26))
        ):
            raise ValueError("Invalid inherited review position.")
        for stamp in (self.issued, self.dispatched):
            if stamp is not None:
                require_utc(stamp)
        expected = charges()[self.slot - 1]
        if self.state == "skipped":
            if (
                (
                    not inherited
                    and self.slot not in (9, 10, 17, 18, 19, 20, 21, 22, 23, 26, 29, 32)
                    and self.slot < 33
                )
                or self.consumed != 0
                or self.evidence != self.pin
                or self.postings
                or any(
                    x is not None
                    for x in (
                        self.issued,
                        self.request,
                        self.response,
                        self.dispatched,
                        self.bill,
                    )
                )
            ):
                raise ValueError("Unproved or charged skip.")
            return 0, 0
        if self.issued is None or not self.postings or self.request is None:
            raise ValueError("Missing reservation or request.")
        day = self.issued.date()
        self.postings[0].check(day, "reserve", expected, 0)
        if (
            self.dispatched is not None
            and (self.dispatched < self.issued or self.dispatched.date() != day)
        ) or (self.response is not None and self.dispatched is None):
            raise ValueError("Invalid dispatch.")
        if self.state is None:
            if (
                len(self.postings) != 1
                or self.evidence is not None
                or self.consumed is not None
                or self.bill is not None
            ):
                raise ValueError("Unresolved exposure changed.")
            return expected, 0
        if len(self.postings) != 2:
            raise ValueError("Missing release or settlement.")
        if self.state == "released":
            if (
                self.dispatched is not None
                or self.bill is not None
                or self.consumed != 0
                or self.evidence != self.pin
            ):
                raise ValueError("Cannot release this hold.")
            self.postings[1].check(day, "release", -expected, 0)
            return 0, 0
        cost = ResearchCostPolicy.model_validate(
            {**policy.model_dump(), "synthesis_output": output_caps()[self.slot - 1]}
        )
        actual = cost.usage_cost("synthesis", self.bill)
        if (
            self.response is None
            or self.evidence is None
            or self.bill is None
            or self.bill.keys() != {"model", "service_tier", "usage"}
            or actual is None
            or cost.reserve("synthesis") != expected
            or actual > expected
            or self.consumed != actual
        ):
            raise ValueError("Missing response or incorrect usage.")
        self.postings[1].check(day, "settle", -expected, actual)
        return 0, actual


@dataclass(frozen=True)
class Totals:
    reserved: int
    held: int
    spent: int
    dispatched: int
    settled: int
    invalid: int
    released: int
    skipped: int
    unknown: int
    complete: bool
    receipt: Hash


def audit_budget(
    order: Order,
    records: tuple[Record, ...],
    *,
    expected: Hash,
    custody: tuple[Hash, ...],
    policy: ResearchCostPolicy,
    budget: Budget,
    seal: Hash,
    day_receipt: Hash | None,
    ordinary: dict[UUID, int],
) -> Totals:
    """Recheck the origin-day posting and the remaining cross-day ceilings.

    Supply each effective ordinary policy read from separate custody, even
    for a designated study. A day receipt cannot be inferred from the packet.
    """
    budget.bind(order, expected=seal)
    if (budget.daily.receipt if budget.daily else None) != day_receipt:
        raise ValueError("Day authorization differs.")
    result = audit(order, records, expected=expected, custody=custody, policy=policy)
    prior: list[tuple[UUID, int, int]] = []
    for row in records:
        if row.issued is None:
            continue
        budget.check(
            tuple(prior),
            sample=row.sample,
            slot=row.slot,
            day_used=sum(row.postings[0].prior[2]),
            ordinary=ordinary.get(row.operation, -1),
            authorized_day=day_receipt,
        )
        if row.consumed is not None:
            prior.append((row.sample, row.slot, row.consumed))
    return result


def checked_position(
    order: Order, position: tuple[UUID, int], raw: Record, key: Hash, latest: datetime
) -> Record:
    """One operation bound to a known position, custody pin and order."""
    record = Record.model_validate_json(raw.model_dump_json())
    if (
        (record.issued is not None and record.issued < latest)
        or (record.sample, record.slot) != position
        or record.binding() != key
        or not record.operation.int
        or record.owner != order.owner
        or record.study != order.rules.study
        or record.approval != order.approval
        or any(
            t is not None and not order.opens <= t < order.closes
            for t in (record.issued, record.dispatched)
        )
    ):
        raise ValueError("Out of sequence, expired or unbound operation.")
    return record


def positions(order: Order) -> tuple[tuple[UUID, int], ...]:
    """Canonical study order, including conditional research and panel positions."""
    return tuple(
        (s.sample, i)
        for first, stop in ((1, 24), (24, 33), (33, 42))
        for s in order.selections
        for i in range(first, stop)
    )


def audit(
    order: Order,
    records: tuple[Record, ...],
    *,
    expected: Hash,
    custody: tuple[Hash, ...],
    policy: ResearchCostPolicy,
) -> Totals:
    """Reconcile any actual prefix, including stoppage with an unknown liability."""
    order.validate_caps()
    policy.check_execution()
    schedule = positions(order)
    if (
        order.key != expected
        or len(records) > len(schedule)
        or len(custody) != len(records)
        or len({r.operation for r in records}) != len(records)
    ):
        raise ValueError("Wrong scope or duplicate charge.")
    contexts: set[str] = set()
    spent = held = reserved = 0
    dispatched = settled = invalid = released = skipped = unknown = 0
    stopped = False
    latest = order.opens
    for idx, (raw, key) in enumerate(zip(records, custody, strict=True)):
        if stopped:
            raise ValueError("Operation follows an unsettled position.")
        record = checked_position(order, schedule[idx], raw, key, latest)
        outstanding, charged = record.reconcile(policy)
        latest = record.dispatched or record.issued or latest
        held += outstanding
        spent += charged
        if record.response:
            if record.response in contexts:
                raise ValueError("Reused response.")
            contexts.add(record.response)
        if record.issued:
            reserved += charges()[record.slot - 1]
        dispatched += int(record.dispatched is not None)
        settled += int(record.state in ("answered", "invalid"))
        invalid += int(record.state == "invalid")
        released += int(record.state == "released")
        skipped += int(record.state == "skipped")
        unknown += int(record.state is None and record.dispatched is not None)
        stopped = record.state not in ("answered", "skipped")
    if reserved > order.total_nano or held + spent > reserved:
        raise ValueError("Out of budget.")
    return Totals(
        reserved,
        held,
        spent,
        dispatched,
        settled,
        invalid,
        released,
        skipped,
        unknown,
        len(records) == len(schedule) and not stopped,
        digest([expected, [r.model_dump(mode="json") for r in records]]),
    )
