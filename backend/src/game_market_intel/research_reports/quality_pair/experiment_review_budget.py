"""Read-only synthetic review accounting. Never reserves, settles or grants access.

Caller pins the ordered historical operations independently and reconstructs
the required slots (including arbitrations) from the sealed panel. Verify the
snapshot against those inputs again at comparison, not just its totals.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid5

from ..controlled_research import calibrated_cost_policy
from ..cost_policy import ResearchCostPolicy
from ..model_recovery import canonical_sha256 as digest
from .experiment_accounting import Record, checked_position
from .experiment_journal import Ticket
from .experiment_panel_compact import CHOICE
from .experiment_panel_risk import (
    CITATION_FEE,
    CITATION_LIMIT,
    CITATION_TOTAL,
    COMBINED_FEE,
    ORDERED_FEES,
    PRIOR_FEE,
    RENEWED_CALLS,
    RENEWED_LIMIT,
    RENEWED_TOTAL,
    TOTAL_LIMIT,
    UNIT,
)
from .experiment_rounds import CitedPanel, require_dispatch

type Slots = tuple[tuple[int, int], ...]
type Charges = tuple[tuple[int, int], ...]

# Scope, unchanged incremental count, SC172 cumulative count and exposure.
_LIMITS = (
    ("batch", 33, RENEWED_CALLS, RENEWED_TOTAL),
    ("panel", 33, 46, RENEWED_LIMIT),
    ("game1", 15, 28, 5_198_793_170),
    ("round1", 15, 28, 5_198_793_170),
    ("game2", 18, 18, 4_591_368_000),
    ("round2", 18, 18, 4_591_368_000),
    ("g1r1", 6, 19, 2_903_109_170),
    ("g1r1.en", 0, 6, 317_186_385),
    ("g1r1.zh", 3, 10, 1_820_694_785),
    ("g1r1.tw", 3, 3, 765_228_000),
    ("all.en", 9, 15, 2_612_870_385),
    ("all.zh", 12, 19, 4_116_378_785),
    ("all.tw", 12, 12, 3_060_912_000),
    ("zh.first", 1, 7, 1_299_638_855),
    ("zh.second", 1, 2, 265_979_930),
    ("en.peak", 0, 4, 292_872_900),
)
_RESEARCH = CITATION_TOTAL - CITATION_LIMIT
_PAID = (
    (1, PRIOR_FEE),
    (1, COMBINED_FEE),
    *enumerate(ORDERED_FEES, 1),
    (4, CITATION_FEE),
)
_RISK = ((1, UNIT),) + ((4, UNIT),) * 5


def _scopes(position: int) -> tuple[str, ...]:
    stage, unit = divmod(position - 1, 18)
    game, index = divmod(unit, 9)
    lang = ("en", "zh", "tw")[index // 3]
    names: tuple[str, ...] = (
        "batch",
        "panel",
        f"game{game + 1}",
        f"round{stage + 1}",
        f"all.{lang}",
    )
    if position <= 9:
        names += ("g1r1", f"g1r1.{lang}")
    purpose = {1: "en.peak", 4: "zh.first", 5: "zh.second"}.get(position)
    return names + ((purpose,) if purpose else ())


@dataclass(frozen=True, slots=True, repr=False)
class ReviewHistory:
    """Research custody supplies one sealed aggregate, not invented per-call fees."""

    research: tuple[UUID, ...]
    paid: tuple[UUID, ...]
    unresolved: tuple[UUID, ...]

    @property
    def operations(self) -> tuple[UUID, ...]:
        return self.research + self.paid + self.unresolved

    @property
    def commitment(self) -> str:
        groups = self.research, self.paid, self.unresolved
        if (
            any(type(group) is not tuple for group in groups)
            or tuple(map(len, groups)) != (45, 8, 6)
            or any(type(op) is not UUID or not op.int for op in self.operations)
            or len(set(self.operations)) != 59
        ):
            raise ValueError("Missing or duplicate historical operation.")
        return digest(
            [
                "review-history-v1",
                (tuple(map(str, self.research)), _RESEARCH),
                tuple(zip(map(str, self.paid), _PAID, strict=True)),
                tuple(zip(map(str, self.unresolved), _RISK, strict=True)),
            ]
        )


def _ledger(
    panel: CitedPanel,
    ticket: Ticket,
    records: tuple[Record, ...],
    slots: Slots,
    history: ReviewHistory,
    policy: ResearchCostPolicy,
) -> tuple[Charges, int, str]:
    if not isinstance(panel, CitedPanel) or type(ticket) is not Ticket:
        raise ValueError("Missing review inputs.")
    require_dispatch(panel, synthetic=True)
    order = panel.batch
    schedule = ticket.schedule(order)
    cell = panel.inherited
    if (
        cell is None
        or len(set(cell.references)) != 3
        or order.rules.review_protocol != CHOICE
        or ticket.binding != panel.key
        or ticket.lane
        or len(schedule) != 36
        or len(set(schedule)) != 36
        or ticket.ticket in history.operations
        or type(policy) is not ResearchCostPolicy
        or policy.synthetic is not True
        or policy != calibrated_cost_policy(synthetic=True)
    ):
        raise ValueError("Different synthetic panel or pricing.")
    if type(records) is not tuple or not 1 <= len(records) <= 36:
        raise ValueError("Incomplete panel record sequence.")
    stopped = ticket.stopped
    if stopped is not None and (len(records) != 36 or stopped >= ticket.deadline):
        raise ValueError("Incomplete or expired final ledger.")
    if type(slots) is not tuple or any(
        type(slot) is not tuple
        or len(slot) != 2
        or any(type(n) is not int for n in slot)
        or not 1 <= slot[0] <= 11
        or not 0 <= slot[1] <= 2
        for slot in slots
    ):
        raise ValueError("Unexpected billable slot.")
    expected = tuple(k * 3 + j + 1 for k, j in slots)
    if expected != tuple(sorted(set(expected))) or any(
        n % 3 and n not in expected for n in range(4, len(records) + 1)
    ):
        raise ValueError("Missing, duplicate or reordered slot.")
    latest = ticket.opens
    blocked = set(history.operations)
    seen = {"0" * 64}
    charges: list[tuple[int, int]] = []
    pins = []
    held = 0
    for n, raw in enumerate(records, 1):
        row = checked_position(order, schedule[n - 1], raw, raw.binding(), latest)
        latest = row.dispatched or row.issued or latest
        if (
            row.operation in blocked
            or row.operation != uuid5(ticket.ticket, f"blind-v1/{n}")
            or latest >= ticket.deadline
            or (stopped is not None and latest > stopped)
            or (n <= 3 and row.pin != cell.references[n - 1])
            or (n in expected) != bool(row.postings)
            or row.state not in ("answered", "skipped", None)
            or (row.state is None and (stopped is not None or n != len(records)))
        ):
            raise ValueError("Different operation, exposure or disposition.")
        blocked.add(row.operation)
        for key in (row.pin, row.request, row.response):
            if key is not None:
                if key in seen:
                    raise ValueError("Repeated review binding.")
                seen.add(key)
        held, paid = row.reconcile(policy, inherited=n <= 3)
        if row.postings:
            charges.append((n, paid + held))
        pins.append(digest(row.model_dump(mode="json")))
    epoch = digest(
        [ticket.model_dump(mode="json"), policy.model_dump(mode="json"), pins, slots]
    )
    return tuple(charges), held, epoch


@dataclass(frozen=True, slots=True, repr=False)
class ReviewBudget:
    """One point in time. Only a complete, reconciled panel can qualify."""

    ceiling_nano: int
    spent_nano: int
    held_nano: int
    quoted_nano: int
    over: tuple[str, ...]
    _ledger_pin: str
    _complete: bool
    _usage: tuple[tuple[str, int, int], ...]

    @property
    def commitment(self) -> str:
        return digest(
            [
                self._ledger_pin,
                self.ceiling_nano,
                self.paid_history_nano,
                self.prior_unresolved_nano,
                self.spent_nano,
                self.held_nano,
                self.quoted_nano,
                self.over,
                self._complete,
                self._usage,
            ]
        )

    @property
    def paid_history_nano(self) -> int:
        return _RESEARCH + sum(fee for _, fee in _PAID)

    @property
    def prior_unresolved_nano(self) -> int:
        return sum(fee for _, fee in _RISK)

    @property
    def net_nano(self) -> int:
        return (
            self.ceiling_nano
            - self.paid_history_nano
            - self.prior_unresolved_nano
            - self.spent_nano
            - self.held_nano
            - self.quoted_nano
        )

    @property
    def totals(self) -> dict[str, tuple[int, int]]:
        return {key: (n, amount) for key, n, amount in self._usage}

    @property
    def eligible(self) -> bool:
        return self._complete and not self.over and not self.held_nano

    @classmethod
    def capture(
        cls,
        panel: CitedPanel,
        ticket: Ticket,
        records: tuple[Record, ...],
        slots: Slots,
        *,
        history: ReviewHistory,
        expected_history: str,
        policy: ResearchCostPolicy,
        ceiling_nano: int = TOTAL_LIMIT,
        legacy: bool = False,
    ) -> ReviewBudget:
        if history.commitment != expected_history:
            raise ValueError("Changed historical operation binding.")
        charges, held, epoch = _ledger(panel, ticket, records, slots, history, policy)
        return cls._account(
            expected_history,
            ceiling_nano,
            legacy,
            charges,
            held,
            epoch,
            ticket.stopped is not None,
        )

    def verify(
        self,
        panel: CitedPanel,
        ticket: Ticket,
        records: tuple[Record, ...],
        slots: Slots,
        *,
        history: ReviewHistory,
        expected_history: str,
        policy: ResearchCostPolicy,
        ceiling_nano: int = TOTAL_LIMIT,
        legacy: bool = False,
    ) -> None:
        if self != self.capture(
            panel,
            ticket,
            records,
            slots,
            history=history,
            expected_history=expected_history,
            policy=policy,
            ceiling_nano=ceiling_nano,
            legacy=legacy,
        ):
            raise ValueError("Different review ledger snapshot.")

    @classmethod
    def worst_case(
        cls,
        *,
        history: ReviewHistory,
        expected_history: str,
        ceiling_nano: int = TOTAL_LIMIT,
        legacy: bool = False,
    ) -> ReviewBudget:
        if history.commitment != expected_history:
            raise ValueError("Changed historical operation binding.")
        quote = tuple((n, UNIT) for n in range(4, 37))
        return cls._account(
            expected_history, ceiling_nano, legacy, quote, 0, None, False
        )

    @classmethod
    def _account(
        cls,
        prior: str,
        ceiling: int,
        legacy: bool,
        charges: Charges,
        held: int,
        epoch: str | None,
        complete: bool,
    ) -> ReviewBudget:
        if (
            type(legacy) is not bool
            or type(ceiling) is not int
            or not 0 < ceiling <= TOTAL_LIMIT
        ):
            raise ValueError("Invalid review ceiling.")
        new = [(_scopes(n), fee) for n, fee in charges]
        past = [(_scopes(n), fee) for n, fee in (*_PAID, *_RISK)]
        usage = []
        over = []
        for key, extra, count, cap in _LIMITS:
            # Only the eight buckets containing SC172's fourth position change.
            if not legacy and key in _scopes(4):
                count += 1
                cap += UNIT
            current = [fee for scopes, fee in new if key in scopes]
            previous = [fee for scopes, fee in past if key in scopes]
            n = len(previous) + len(current) + (45 if key == "batch" else 0)
            amount = sum(previous) + sum(current) + (_RESEARCH if key == "batch" else 0)
            if len(current) > extra or n > count or amount > cap:
                over.append(key)
            usage.append((key, n, amount))
        if usage[0][2] > ceiling:
            over.append("hard")
        total = sum(fee for _, fee in charges)
        quoted = total if epoch is None else 0
        pin = digest(
            ["review-budget-v1", prior, ceiling, legacy, _LIMITS, epoch, usage, over]
        )
        return cls(
            ceiling,
            total - held - quoted,
            held,
            quoted,
            tuple(over),
            pin,
            complete,
            tuple(usage),
        )
