"""Independent ceilings inside a fixed model quote.

All amounts are integer USD nanos. An approved ceiling never raises the
quote. A tighter limit can prevent a future step even when a prior step
was affordable. Cost is shared across UTC days, not reset by a new ticket.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_batch import Order, charges

type Amount = Annotated[int, Field(strict=True, gt=0, le=9_000_000_000_000_000)]
# Common upstream, control, candidate review, languages, resolution,
# first-delivery panel, diagnostic panel. Bounds are one-based and inclusive.
PHASES = ((1, 3), (4, 7), (8, 10), (11, 16), (17, 23), (24, 32), (33, 41))


class DailyCeiling(Frozen):
    version: Literal["controlled-day-v1"]
    receipt: Hash
    nano: Amount


class Budget(Frozen):
    version: Literal["paired-budget-v1"]
    owner: UUID
    study: UUID
    scope: Hash
    samples: tuple[UUID, ...] = Field(min_length=1, max_length=64)
    approval: Hash
    daily: DailyCeiling | None
    total: Amount
    research: Amount
    review: Amount
    phases: tuple[Amount, ...] = Field(min_length=7, max_length=7)
    items: tuple[Amount, ...] = Field(min_length=41, max_length=41)

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))

    @model_validator(mode="after")
    def caps(self) -> Self:
        quoted = charges()
        if (
            not self.owner.int
            or not self.study.int
            or self.owner == self.study
            or len(set(self.samples)) != len(self.samples)
            or self.total > self.research + self.review
            or self.daily is not None
            and self.daily.receipt in {self.approval, self.scope}
            or any(a > b for a, b in zip(self.items, quoted, strict=True))
            or any(
                ceiling > sum(quoted[start - 1 : end])
                for ceiling, (start, end) in zip(self.phases, PHASES, strict=True)
            )
        ):
            raise ValueError("Unverified experiment ceiling.")
        return self

    @classmethod
    def quoted(cls, order: Order, *, daily: DailyCeiling | None) -> Self:
        """Build a proposal, never an approval."""
        order.validate_caps()
        amounts = charges()
        return cls(
            version="paired-budget-v1",
            owner=order.owner,
            study=order.rules.study,
            scope=order.key,
            samples=tuple(x.sample for x in order.selections),
            approval=order.approval,
            daily=daily,
            total=order.total_nano,
            research=order.research_nano,
            review=order.review_nano,
            phases=tuple(sum(amounts[i - 1 : j]) for i, j in PHASES),
            items=amounts,
        )

    def bind(self, order: Order, *, expected: Hash) -> None:
        order.validate_caps()
        cls = type(self)
        if (
            cls.model_validate_json(self.model_dump_json()) != self
            or self.key != expected
            or self.samples != tuple(x.sample for x in order.selections)
            or (self.owner, self.study, self.scope, self.approval)
            != (order.owner, order.rules.study, order.key, order.approval)
            or self.research > order.research_nano
            or self.review > order.review_nano
            or self.total > order.total_nano
        ):
            raise ValueError("Foreign or unapproved budget.")

    def after_research(self, settled: int) -> Self:
        """Quote a suffix against an already verified research debit.

        Never apply this to the books or UTC day. A phase limit is per sample,
        so its check still needs the original positions in the combined view.
        """
        if type(settled) is not int or settled < 0:
            raise ValueError("Invalid historical charge.")
        return type(self).model_validate(
            {
                **self.model_dump(),
                "total": self.total - settled,
                "research": self.research - settled,
            }
        )

    def check(
        self,
        # Include settled positions from all earlier UTC days.
        prior: tuple[tuple[UUID, int, int], ...],
        *,
        sample: UUID,
        slot: int,
        day_used: int,
        ordinary: int,
        authorized_day: str | None,
    ) -> None:
        """Caller checks the ordered prefix. Include every earlier day here.

        Only settled positions precede a new one. Deduct all prior UTC-day
        usage including assessments, unrelated work and unresolved holds.
        """
        if (
            type(slot) is not int
            or sample not in self.samples
            or not 1 <= slot <= 41
            or type(day_used) is not int
            or day_used < 0
            or type(ordinary) is not int
            or ordinary < 0
            or (self.daily.receipt if self.daily else None) != authorized_day
            or any(
                key not in self.samples
                or type(i) is not int
                or not 1 <= i <= 41
                or type(n) is not int
                or n < 0
                or n > self.items[i - 1]
                for key, i, n in prior
            )
            or len({(key, i) for key, i, _ in prior} | {(sample, slot)})
            != len(prior) + 1
        ):
            raise ValueError("Invalid cost evidence.")
        due = charges()[slot - 1]
        phase = next(j for j, (low, high) in enumerate(PHASES) if low <= slot <= high)
        low, high = PHASES[phase]
        if (
            due > self.items[slot - 1]
            or day_used + due > (self.daily.nano if self.daily else ordinary)
            or sum(n for _, _, n in prior) + due > self.total
            or sum(n for _, i, n in prior if (i <= 23) == (slot <= 23)) + due
            > (self.research if slot <= 23 else self.review)
            or sum(n for key, i, n in prior if key == sample and low <= i <= high) + due
            > self.phases[phase]
        ):
            raise ValueError("Experiment ceiling exceeded.")
