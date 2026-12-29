"""Synthetic review books. No provider, credentials or live operation records."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4, uuid5

import pytest

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    TOTAL_LIMIT,
    UNIT,
)
from game_market_intel.research_reports.quality_pair.experiment_review_budget import (
    ReviewBudget,
    ReviewHistory,
    Slots,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import CitedPanel
from tools.verification.experiment_ledger_audit import invoice

if TYPE_CHECKING:
    import test_experiment_panel_risk as risk
else:
    from tests.unit import test_experiment_panel_risk as risk

POLICY = calibrated_cost_policy(synthetic=True)
BASE = 1_765_447_490


@dataclass(frozen=True)
class Case:
    panel: CitedPanel
    ticket: Ticket
    records: tuple[Record, ...]
    slots: Slots
    history: ReviewHistory
    pin: str

    def read(self, *, legacy: bool = False, ceiling: int = TOTAL_LIMIT) -> ReviewBudget:
        return ReviewBudget.capture(
            self.panel,
            self.ticket,
            self.records,
            self.slots,
            history=self.history,
            expected_history=self.pin,
            policy=POLICY,
            legacy=legacy,
            ceiling_nano=ceiling,
        )

    def verify(self, book: ReviewBudget) -> None:
        book.verify(
            self.panel,
            self.ticket,
            self.records,
            self.slots,
            history=self.history,
            expected_history=self.pin,
            policy=POLICY,
        )


@pytest.fixture
def case() -> Case:
    order, t, past = risk.renewed_case()
    assert past.excluded and past.prior_combined and past.prior_citation
    assert past.prior_ordered
    history = ReviewHistory(
        past.submissions,
        (
            past.excluded.operation,
            past.prior_combined.operation,
            *(e.operation for e in past.prior_ordered.entries),
            past.prior_citation.operation,
        ),
        (
            risk.HOLD.operation,
            *(c.operation for c in past.contacts),
            uuid5(uuid4(), "blind-v1/4"),
        ),
    )
    # Only the roster and inherited panel are stubs. The rows, usage and
    # three posting deltas go through the independent accounting reader.
    rows = list(risk.inherited_rows(order, t, past.prior_ordered))
    panel = Mock(
        spec=CitedPanel,
        batch=order,
        key=t.binding,
        synthetic=True,
        inherited=Mock(references=tuple(r.pin for r in rows)),
    )
    slots = []
    for n in range(4, 37):
        if n % 3 or n == 18:
            rows.append(risk.row(order, t, n))
            slots.append(divmod(n - 1, 3))
        else:
            proof = digest(["skip", n])
            rows.append(
                invoice(order, 0, n, t.opens, t.opens).model_copy(
                    update=dict(
                        operation=uuid5(t.ticket, f"blind-v1/{n}"),
                        pin=proof,
                        evidence=proof,
                    )
                )
            )
    closed = t.model_copy(update={"stopped": t.opens + timedelta(seconds=1)})
    return Case(panel, closed, tuple(rows), tuple(slots), history, history.commitment)


def test_only_the_eight_intersecting_limits_change(case: Case) -> None:
    def quote(legacy: bool) -> ReviewBudget:
        return ReviewBudget.worst_case(
            history=case.history, expected_history=case.pin, legacy=legacy
        )

    old = quote(True)
    new = quote(False)
    changed = {
        "batch": (92, 10_182_955_490),
        "panel": (47, 10_045_237_170),
        "game1": (29, 5_453_869_170),
        "round1": (29, 5_453_869_170),
        "g1r1": (20, 3_158_185_170),
        "g1r1.zh": (11, 2_075_770_785),
        "all.zh": (20, 4_371_454_785),
        "zh.first": (8, 1_554_714_855),
    }
    assert set(old.over) == changed.keys()
    expected = {
        **changed,
        "game2": (18, 4_591_368_000),
        "round2": (18, 4_591_368_000),
        "g1r1.en": (6, 317_186_385),
        "g1r1.tw": (3, 765_228_000),
        "all.en": (15, 2_612_870_385),
        "all.tw": (12, 3_060_912_000),
        "zh.second": (2, 265_979_930),
        "en.peak": (4, 292_872_900),
    }
    assert new.totals == old.totals == expected
    assert new.quoted_nano == 33 * UNIT and not new.over
    assert new.net_nano == 3_817_044_510
    assert not new.eligible and not new.spent_nano and not new.held_nano


def test_one_pending_contact_survives_readback_and_settles_once(case: Case) -> None:
    sent = risk.unknown(case.records[16])
    reserved = sent.model_copy(update={"dispatched": None})
    stopped = replace(
        case,
        ticket=case.ticket.model_copy(update={"stopped": None}),
        records=(*case.records[:16], reserved),
        slots=case.slots[:10],
    )
    assert stopped.slots[-1] == (5, 1) and len(stopped.records) == 17
    before = stopped.read()
    stopped.verify(before)
    assert not before.eligible and before.held_nano == UNIT
    assert before.quoted_nano == 0 and before.spent_nano == 135_000
    assert before.totals["batch"] == (69, BASE + UNIT + 135_000)
    with pytest.raises(ValueError, match="Different operation"):
        replace(stopped, records=(*stopped.records, case.records[17])).read()
    stopped = replace(stopped, records=(*stopped.records[:-1], sent))
    prefix = stopped.read()
    assert before.totals == prefix.totals and before.commitment != prefix.commitment
    with pytest.raises(ValueError, match="Different review ledger snapshot"):
        stopped.verify(before)
    with pytest.raises(ValueError, match="Different operation"):
        replace(stopped, records=(*stopped.records, sent)).read()
    paid = replace(stopped, records=case.records[:17])
    once = paid.read()
    paid.verify(once)
    assert not once.eligible and once.held_nano == 0 and once.spent_nano == 150_000
    assert once.totals["batch"] == (69, BASE + 150_000)
    with pytest.raises(ValueError, match="Different review ledger snapshot"):
        paid.verify(prefix)
    duplicate = case.records[17].model_copy(update={"operation": sent.operation})
    with pytest.raises(ValueError, match="Different operation"):
        replace(paid, records=(*paid.records, duplicate), slots=case.slots[:11]).read()
    assert not prefix.eligible and not prefix.over
    assert prefix.held_nano == UNIT and prefix.spent_nano == 9 * 15_000
    assert prefix.totals["batch"] == (69, BASE + UNIT + 135_000)
    assert prefix.net_nano == 11_979_341_510
    stopped.verify(prefix)
    settled = case.read()
    case.verify(settled)
    assert settled.eligible and settled.held_nano == settled.quoted_nano == 0
    assert settled.spent_nano == 23 * 15_000
    assert settled.paid_history_nano == 234_991_490
    assert settled.prior_unresolved_nano == 6 * UNIT
    assert settled.totals["batch"] == (82, BASE + 345_000)
    assert settled.net_nano == 12_234_207_510
    with pytest.raises(ValueError, match="Different review ledger snapshot"):
        case.verify(prefix)
    with pytest.raises(ValueError, match="Incomplete or expired"):
        replace(case, records=stopped.records).read()
    with pytest.raises(ValueError, match="Different operation"):
        replace(case, records=stopped.records + case.records[17:]).read()


def test_purpose_is_independent_of_batch_amount(case: Case) -> None:
    old = case.read(legacy=True)
    assert old.net_nano > 0 and not old.eligible and old.over == ("zh.first",)
    assert old.commitment != replace(old, over=()).commitment
    total = BASE + 345_000
    exact = case.read(ceiling=total)
    assert exact.eligible and exact.net_nano == 0
    short = case.read(ceiling=total - 1)
    assert short.over == ("hard",) and short.net_nano == -1 and not short.eligible
    for ceiling in (0, -1, TOTAL_LIMIT + 1, True):
        with pytest.raises(ValueError, match="Invalid review ceiling"):
            case.read(ceiling=ceiling)


def test_equal_amounts_cannot_hide_wrong_history_or_receipts(case: Case) -> None:
    h = case.history
    for invalid in (
        replace(h, unresolved=h.unresolved[:-1]),
        replace(h, research=h.research[:-1]),
        replace(h, paid=(h.unresolved[-1], *h.paid[1:])),
    ):
        with pytest.raises(ValueError, match="historical operation"):
            replace(case, history=invalid).read()
    swapped = replace(h, unresolved=h.unresolved[::-1])
    with pytest.raises(ValueError, match="Changed historical operation"):
        replace(case, history=swapped).read()
    collision = replace(h, paid=(case.records[3].operation, *h.paid[1:]))
    with pytest.raises(ValueError, match="Different operation"):
        replace(case, history=collision, pin=collision.commitment).read()
    rows = case.records
    with pytest.raises(ValueError, match="Different operation"):
        wrong = rows[3].model_copy(update={"operation": rows[4].operation})
        replace(case, records=(*rows[:3], wrong, *rows[4:])).read()
    left = rows[3].model_copy(update={"request": rows[4].request})
    right = rows[4].model_copy(update={"request": rows[3].request})
    with pytest.raises(ValueError, match="Repeated review binding"):
        replace(case, records=(*rows[:3], left, *rows[4:])).read()
    with pytest.raises(ValueError, match="Different review ledger snapshot"):
        replace(case, records=(*rows[:3], left, right, *rows[5:])).verify(case.read())


def test_slots_and_accounting_are_not_self_certified(case: Case) -> None:
    for slots in (case.slots[1:], case.slots[::-1], case.slots * 2):
        with pytest.raises(ValueError, match="Missing, duplicate or reordered"):
            replace(case, slots=slots).read()
    with pytest.raises(ValueError, match="Unexpected billable slot"):
        replace(case, slots=((0, 1), *case.slots)).read()
    with pytest.raises(ValueError, match="Different operation"):
        replace(case, slots=tuple(s for s in case.slots if s != (5, 2))).read()
    fourth = case.records[3]
    reserve, settle = fourth.postings
    bad = settle.model_copy(update={"spent_change": 15_001})
    changed = fourth.model_copy(update={"postings": (reserve, bad)})
    with pytest.raises(ValueError, match="Posting differs"):
        replace(case, records=(*case.records[:3], changed, *case.records[4:])).read()
    with pytest.raises(ValueError, match="Different synthetic panel or pricing"):
        ReviewBudget.capture(
            case.panel,
            case.ticket,
            case.records,
            case.slots,
            history=case.history,
            expected_history=case.pin,
            policy=calibrated_cost_policy(),
        )
