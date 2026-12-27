"""Synthetic panel accounting only. No votes, production receipts or transport."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import UUID, uuid4, uuid5

import pytest
import test_experiment_frozen_prefix as sc161
from test_experiment_progress import POLICY, Storage
from test_experiment_third_review import Review

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Balances,
    Posting,
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import Order
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_frozen_prefix import (
    FrozenTransfer,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Request,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
    COMBINED,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    BLIND_LIMIT,
    CHOICE_CALLS,
    CHOICE_LIMIT,
    CHOICE_TOTAL,
    CITATION_CALLS,
    CITATION_FEE,
    CITATION_LIMIT,
    CITATION_TOTAL,
    COMBINED_CALLS,
    COMBINED_FEE,
    COMBINED_LIMIT,
    ORDERED_CALLS,
    ORDERED_FEES,
    ORDERED_LIMIT,
    ORDERED_TOTAL,
    PRIOR_FEE,
    R2_LIMIT,
    RENEWED_CALLS,
    RENEWED_LIMIT,
    RENEWED_TOTAL,
    REPLACEMENT_CALLS,
    REPLACEMENT_LIMIT,
    REPLACEMENT_TOTAL,
    SUBMISSION_LIMIT,
    TOTAL_LIMIT,
    UNIT,
    ExcludedReview,
    OrderedEntry,
    OrderedHistory,
    PanelExposure,
    PanelHistory,
    UnresolvedChoice,
    panel_limits,
    reconcile_panel,
    verify_legacy,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Proposal,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import Check
from game_market_intel.services.experiment_panel_gate import PanelGate
from game_market_intel.services.experiment_panel_recovery import Finding, inspect
from game_market_intel.services.experiment_sequence import Slice, Statement
from game_market_intel.services.experiment_snapshot import Snapshot
from tools.verification.experiment_ledger_audit import fixture, invoice

pair = sc161.pair
candidates = sc161.candidates
case = sc161.case
probe = sc161.probe
review = sc161.review
frozen = sc161.frozen

START = datetime(2026, 10, 1, tzinfo=UTC)
OLD = fixture(START, START + timedelta(hours=9))
PROTOCOL = digest("independently approved R2")
NEW = OLD.model_copy(
    update=dict(
        approval=digest("new approval"),
        opens=START + timedelta(days=1),
        closes=START + timedelta(days=1, hours=9),
        rules=OLD.rules.model_copy(
            update=dict(study=uuid4(), review_protocol=PROTOCOL)
        ),
        selections=tuple(
            s.model_copy(update=dict(sample=uuid4())) for s in OLD.selections
        ),
    )
)
PAID = 90_000_000


def ticket(order: Order) -> Ticket:
    return Ticket(
        ticket=uuid4(),
        binding=digest(order.key),
        lane=0,
        opens=order.opens,
        deadline=order.opens + timedelta(hours=3),
        stopped=None,
    )


PRIOR = ticket(OLD)
CURRENT = ticket(NEW)


def books(held: int, paid: int, *, active: int = 0, past: int = 0) -> Balances:
    # Isolating an old task retires its executor, never its financial hold.
    balance = (held, paid, 0, active)
    return balance, balance, (held - past, paid, 0)


def prior_paid(protocol: str) -> int:
    if protocol == CHOICE:
        return prior_paid(CITATION) + 12_513_425
    if protocol == CITATION:
        return PRIOR_FEE + COMBINED_FEE + sum(ORDERED_FEES)
    return {COMBINED: PRIOR_FEE, ORDERED: PRIOR_FEE + COMBINED_FEE}.get(protocol, 0)


def row(
    order: Order, t: Ticket, i: int, *, held: int = UNIT, research: int = PAID
) -> Record:
    sample, slot = t.schedule(order)[i - 1]
    prefix = [order.key, i]
    op = uuid5(t.ticket, f"blind-v1/{i}")
    before = 0 if order == OLD else held
    protocol = order.rules.review_protocol
    previous = max(0, i - (4 if protocol in (CITATION, CHOICE) else 1))
    paid = research + prior_paid(protocol) + previous * 15000
    # The replacement fixture has R1 yesterday and R6 earlier today.
    past = UNIT if before >= 2 * UNIT else 0
    reserve = Posting(
        reason="reserve",
        account_day=t.opens.date(),
        held_change=UNIT,
        spent_change=0,
        prior=books(before, paid, past=past),
        balances=books(before + UNIT, paid, active=1, past=past),
    )
    settle = Posting(
        reason="settle",
        account_day=t.opens.date(),
        held_change=-UNIT,
        spent_change=15000,
        prior=reserve.balances,
        balances=books(before, paid + 15000, past=past),
    )
    return invoice(order, 0, 1, t.opens, t.opens).model_copy(
        update=dict(
            operation=op,
            sample=sample,
            slot=slot,
            pin=digest([prefix, "vote"]),
            request=digest([prefix, "ask"]),
            response=digest([prefix, "reply"]),
            postings=(reserve, settle),
        )
    )


def unknown(r: Record) -> Record:
    return r.model_copy(
        update=dict(
            response=None,
            evidence=None,
            bill=None,
            state=None,
            consumed=None,
            postings=r.postings[:1],
        )
    )


def checks(
    t: Ticket, rows: tuple[Record, ...], earlier: int = PAID, *, held: int = UNIT
) -> tuple[Check, ...]:
    admit = Check(
        ticket=t.ticket,
        operation=None,
        reason="admit",
        checked=t.opens,
        policy_id="synthetic",
        ordinary=TOTAL_LIMIT,
        day_receipt=None,
        effective=TOTAL_LIMIT,
        owner_limit=TOTAL_LIMIT,
        site_limit=TOTAL_LIMIT,
        exposure=R2_LIMIT,
        balances=books(
            0 if t == PRIOR else held, earlier, past=UNIT if held >= 2 * UNIT else 0
        ),
    )
    return (
        admit,
        *(
            admit.model_copy(
                update=dict(
                    reason=stage,
                    operation=r.operation,
                    exposure=UNIT,
                    balances=r.postings[0].balances,
                )
            )
            for r in rows
            if r.postings
            for stage in ("reserve", "dispatch", "confirm")
        ),
    )


HOLD = unknown(row(OLD, PRIOR, 1))
ADMIT, RESERVE, DISPATCH, CONFIRM = checks(PRIOR, (HOLD,))
POSITIONS = tuple(uuid4() for _ in range(46))
HISTORY = PanelHistory(
    version="paired-panel-risk-r2",
    order=OLD,
    budget=Budget.quoted(OLD, daily=None),
    ticket=PRIOR,
    withdrawn=PRIOR.opens + timedelta(minutes=1),
    checks=(ADMIT, RESERVE, DISPATCH, CONFIRM),
    heads=(digest("sealed control"), digest("sealed comparison")),
    positions=POSITIONS,
    submissions=(*POSITIONS[:42], uuid4(), uuid4(), uuid4()),
    research_paid=PAID,
    exposure=PAID + UNIT,
    unresolved=(HOLD.operation,),
    new_evidence=False,
)
BUDGET = Budget.quoted(NEW, daily=None)
PIN = HISTORY.pin(HOLD, NEW, BUDGET, CURRENT.ticket, NEW.closes)


def audit(
    *rows: Record,
    history: PanelHistory = HISTORY,
    old: Record = HOLD,
    order: Order = NEW,
    target: Ticket = CURRENT,
    protocol: str = PROTOCOL,
    binding: str = CURRENT.binding,
    deadline: datetime = NEW.closes,
    pinned: str | None = None,
    gates: tuple[Check, ...] | None = None,
) -> PanelExposure:
    budget = Budget.quoted(order, daily=None)
    return reconcile_panel(
        history,
        old,
        order,
        target,
        rows,
        expected=history.pin(old, order, budget, target.ticket, deadline)
        if pinned is None
        else pinned,
        protocol=protocol,
        binding=binding,
        deadline=deadline,
        budget=budget,
        policy=calibrated_cost_policy(synthetic=True),
        checks=checks(target, rows, PAID + prior_paid(protocol))
        if gates is None
        else gates,
        custody=tuple(r.binding() for r in rows),
    )


def test_full_coverage_has_one_additional_liability_and_no_research_allowance() -> None:
    assert (UNIT, R2_LIMIT, BLIND_LIMIT) == (255076000, 9182736000, 9437812000)
    assert (TOTAL_LIMIT, SUBMISSION_LIMIT) == (14000000000, 82)
    assert audit(pinned=PIN) == PanelExposure(UNIT, PAID, 0, 46, 36)
    assert audit().ceiling == PAID + BLIND_LIMIT
    rows = tuple(row(NEW, CURRENT, i) for i in range(1, 37))
    assert audit(*rows, pinned=PIN) == PanelExposure(UNIT, PAID, 36 * 15000, 82, 0)
    assert audit(*rows).ceiling == PAID + UNIT + 36 * 15000
    for sample in BUDGET.samples:
        for upper in (32, 41):
            cell = [
                r for r in rows if r.sample == sample and upper - 9 < r.slot <= upper
            ]
            assert len(cell) == 9
    # Add the old liability only in its own sample and round.
    first = BUDGET.samples[0]
    game = [r for r in rows if r.sample == first]
    assert UNIT * (1 + sum(r.slot <= 32 for r in game)) == 2550760000
    assert UNIT * (1 + len(game)) == 4846444000
    assert UNIT * (1 + sum(r.slot <= 32 for r in rows)) == 4846444000
    with pytest.raises(ValueError):
        audit(*rows, rows[0])
    with pytest.raises(ValueError):
        audit(*rows[:8], rows[9])


def test_combined_panel_counts_both_exclusions_and_preserves_all_36_slots() -> None:
    order = NEW.model_copy(
        update={"rules": NEW.rules.model_copy(update={"review_protocol": COMBINED})}
    )
    target = ticket(order)
    old = row(NEW, CURRENT, 1)
    assert old.request and old.response
    failed = ExcludedReview(
        study=uuid4(),
        ticket=CURRENT.ticket,
        seal=digest("earlier deployment"),
        operation=old.operation,
        request=old.request,
        response=old.response,
        pin=old.pin,
        paid=PRIOR_FEE,
        decision=digest("earlier closed statement"),
        closed=order.opens - timedelta(seconds=1),
    )
    history = HISTORY.model_copy(update={"excluded": failed})

    def run(
        *rows: Record,
        h: PanelHistory = history,
        gates: tuple[Check, ...] | None = None,
    ) -> PanelExposure:
        return audit(
            *rows,
            order=order,
            protocol=COMBINED,
            history=h,
            target=target,
            gates=gates,
            binding=target.binding,
        )

    assert run() == PanelExposure(UNIT, PAID, PRIOR_FEE, 47, 36)
    assert run().ceiling == PAID + COMBINED_LIMIT
    admit = checks(target, (), PAID + PRIOR_FEE)[0]
    for i in (0, 1, 2):
        balances = list(admit.balances)
        balances[i] = books(UNIT, PAID)[i]
        observations = (admit.model_copy(update=dict(balances=tuple(balances))),)
        if i < 2:
            with pytest.raises(ValueError, match="historical hold or spend"):
                run(gates=observations)
        else:
            assert run(gates=observations) == run()
    assert COMBINED_LIMIT == 9451086675 and COMBINED_CALLS == 83
    assert 2 * UNIT + PRIOR_FEE == 523426675
    assert 10 * UNIT + PRIOR_FEE == 2564034675
    assert 19 * UNIT + PRIOR_FEE == 4859718675
    rows = tuple(row(order, target, i) for i in range(1, 37))
    charged = run(*rows)
    assert charged == PanelExposure(UNIT, PAID, PRIOR_FEE + 36 * 15000, 83, 0)
    with pytest.raises(ValueError):
        run(h=HISTORY)
    with pytest.raises(ValueError):
        audit(history=history)
    for change in (
        {"paid": 0},
        {"paid": PRIOR_FEE + 1},
        {"ticket": uuid4()},
        {"operation": uuid4()},
        {"study": target.ticket},
        {"closed": order.opens + timedelta(microseconds=1)},
        {"pin": HOLD.pin},
        {"request": rows[0].request},
        {"response": rows[0].response},
    ):
        bad = failed.model_copy(update=change)
        with pytest.raises(ValueError):
            run(*rows[:1], h=history.model_copy(update={"excluded": bad}))


def ordered_case() -> tuple[Order, Ticket, PanelHistory]:
    def closed(label: str, amount: int, seconds: int) -> ExcludedReview:
        key = uuid4()
        return ExcludedReview(
            study=uuid4(),
            ticket=key,
            operation=uuid5(key, "blind-v1/1"),
            seal=digest([label, "registration"]),
            pin=digest([label, "position"]),
            request=digest([label, "request"]),
            response=digest([label, "response"]),
            decision=digest([label, "withdrawn"]),
            paid=amount,
            closed=NEW.opens - timedelta(seconds=seconds),
        )

    order = NEW.model_copy(
        update={"rules": NEW.rules.model_copy(update={"review_protocol": ORDERED})}
    )
    history = HISTORY.model_copy(
        update={
            "excluded": closed("r2", 13_274_675, 2),
            "prior_combined": closed("r3", 11_908_300, 1),
        }
    )
    return order, ticket(order), history


def test_ordered_history_counts_three_prior_contacts_once() -> None:
    order, target, history = ordered_case()
    older, latest = history.exclusions
    assert "prior_combined" not in HISTORY.model_dump(mode="json")
    prior = history.model_copy(update={"prior_combined": None})
    assert "prior_combined" not in prior.model_dump(mode="json")

    def run(
        *rows: Record,
        h: PanelHistory = history,
        gates: tuple[Check, ...] | None = None,
        pinned: str | None = None,
    ) -> PanelExposure:
        return audit(
            *rows,
            order=order,
            protocol=ORDERED,
            history=h,
            target=target,
            binding=target.binding,
            gates=gates,
            pinned=pinned,
        )

    fees = 25_182_975
    assert (ORDERED_CALLS, ORDERED_LIMIT, ORDERED_TOTAL) == (
        84,
        9_462_994_975,
        9_600_713_295,
    )
    assert (2 * UNIT + fees, 10 * UNIT + fees, 19 * UNIT + fees) == (
        535_334_975,
        2_575_942_975,
        4_871_626_975,
    )
    assert run() == PanelExposure(UNIT, PAID, fees, 48, 36)
    rows = tuple(row(order, target, i) for i in range(1, 37))
    assert run(*rows) == PanelExposure(UNIT, PAID, fees + 36 * 15000, 84, 0)
    for offset in (0, 1):
        amount = ORDERED_TOTAL - ORDERED_LIMIT + offset
        current = history.model_copy(
            update={"research_paid": amount, "exposure": amount + UNIT}
        )
        gates = checks(target, (), amount + fees)
        if offset:
            with pytest.raises(ValueError, match="risk limits"):
                run(h=current, gates=gates)
        else:
            assert run(h=current, gates=gates).ceiling == ORDERED_TOTAL
    with pytest.raises(ValueError, match="historical hold or spend"):
        run(gates=checks(target, (), PAID + PRIOR_FEE))
    for missing in (prior, history.model_copy(update={"excluded": None})):
        with pytest.raises(ValueError):
            run(h=missing)
    with pytest.raises(ValueError):
        audit(history=history)
    pinned = history.pin(
        HOLD, order, Budget.quoted(order, daily=None), target.ticket, order.closes
    )
    changed = latest.model_copy(update={"decision": digest("changed")})
    with pytest.raises(ValueError):
        run(h=history.model_copy(update={"prior_combined": changed}), pinned=pinned)
    for change in (
        {"paid": COMBINED_FEE + 1},
        {"closed": older.closed},
        {"closed": history.withdrawn},
        {"study": older.operation},
        {"study": order.rules.study},
        {"ticket": older.ticket, "operation": older.operation},
        {"request": older.response},
        {"response": older.request},
        {"seal": older.seal},
        {"decision": older.decision},
        {"pin": HOLD.request},
        {"response": rows[0].response},
        {"request": rows[0].request},
    ):
        foreign = latest.model_copy(update=change)
        with pytest.raises(ValueError):
            run(rows[0], h=history.model_copy(update={"prior_combined": foreign}))


def citation_case() -> tuple[Order, Ticket, PanelHistory]:
    previous, old, history = ordered_case()
    entries = tuple(
        OrderedEntry(
            operation=uuid5(old.ticket, f"blind-v1/{i}"),
            pin=digest(["r4", i, "position"]),
            request=digest(["r4", i, "ask"]),
            response=digest(["r4", i, "answer"]),
            evidence=digest(["r4", i, "receipt"]),
            paid=fee,
            review_seal=digest(["r4", i, "seal"]) if i <= 3 else None,
        )
        for i, fee in enumerate(ORDERED_FEES, 1)
    )
    ordered = OrderedHistory(
        study=previous.rules.study,
        ticket=old.ticket,
        binding=old.binding,
        seal=digest("r4 registration"),
        decision=digest("r4 closure"),
        opened=NEW.opens - timedelta(milliseconds=750),
        closed=NEW.opens - timedelta(milliseconds=250),
        entries=entries,
    )
    rules = NEW.rules.model_copy(update=dict(study=uuid4(), review_protocol=CITATION))
    order = NEW.model_copy(update=dict(rules=rules, approval=digest("r5 approval")))
    return order, ticket(order), history.model_copy(update=dict(prior_ordered=ordered))


def choice_case() -> tuple[Order, Ticket, PanelHistory]:
    previous, old, history = citation_case()
    assert "prior_citation" not in history.model_dump(mode="json")
    paid = ExcludedReview(
        study=previous.rules.study,
        ticket=old.ticket,
        operation=uuid5(old.ticket, "blind-v1/4"),
        seal=digest("r5 registration"),
        pin=digest("r5 fourth"),
        request=digest("r5 request"),
        response=digest("r5 invalid"),
        decision=digest("r5 withdrawal"),
        paid=12_513_425,
        closed=old.opens + timedelta(minutes=1),
    )
    rules = NEW.rules.model_copy(update=dict(study=uuid4(), review_protocol=CHOICE))
    order = NEW.model_copy(
        update=dict(
            rules=rules,
            approval=digest("r6 approval"),
            opens=old.opens + timedelta(minutes=2),
        )
    )
    return order, ticket(order), history.model_copy(update=dict(prior_citation=paid))


def replacement_case() -> tuple[Order, Ticket, PanelHistory]:
    previous, old, history = choice_case()
    assert "prior_choice" not in history.model_dump(mode="json")
    pending = UnresolvedChoice(
        study=previous.rules.study,
        ticket=old.ticket,
        operation=uuid5(old.ticket, "blind-v1/4"),
        seal=digest("r6 registration"),
        pin=digest("r6 fourth"),
        request=digest("r6 request"),
        decision=digest("r6 withdrawal"),
        binding=old.binding,
        held=UNIT,
        checked=old.opens + timedelta(seconds=20),
        closed=old.opens + timedelta(minutes=1),
    )
    order = previous.model_copy(
        update=dict(
            rules=previous.rules.model_copy(update=dict(study=uuid4())),
            approval=digest("independent replacement"),
            opens=old.opens + timedelta(minutes=2),
        )
    )
    assert order.rules.review_protocol == previous.rules.review_protocol == CHOICE
    return order, ticket(order), history.model_copy(update=dict(prior_choice=pending))


def inline_case() -> tuple[Order, Ticket, PanelHistory]:
    previous, old, history = replacement_case()
    assert "prior_launch" not in history.model_dump(mode="json")
    pending = UnresolvedChoice(
        study=previous.rules.study,
        ticket=old.ticket,
        operation=uuid5(old.ticket, "blind-v1/4"),
        seal=digest("launch registration"),
        pin=digest("launch fourth"),
        request=digest("launch request"),
        decision=digest("launch withdrawal"),
        binding=old.binding,
        held=UNIT,
        checked=old.opens + timedelta(seconds=20),
        closed=old.opens + timedelta(minutes=1),
    )
    order = previous.model_copy(
        update=dict(
            rules=previous.rules.model_copy(update=dict(study=uuid4())),
            approval=digest("independent inline draw"),
            opens=old.opens + timedelta(minutes=2),
        )
    )
    return order, ticket(order), history.model_copy(update=dict(prior_launch=pending))


def renewed_case() -> tuple[Order, Ticket, PanelHistory]:
    order, old, h = inline_case()
    for version in ("inline", "blocks"):
        key = f"prior_{version}"
        prior = h.model_dump(mode="json")
        assert key not in prior
        contact = UnresolvedChoice(
            study=order.rules.study,
            ticket=old.ticket,
            operation=uuid5(old.ticket, "blind-v1/4"),
            seal=digest([version, "registration"]),
            pin=digest([version, "fourth"]),
            request=digest([version, "request"]),
            decision=digest([version, "withdrawal"]),
            binding=old.binding,
            held=UNIT,
            checked=old.opens + timedelta(seconds=20),
            closed=old.opens + timedelta(minutes=1),
        )
        h = h.model_copy(update={key: contact})
        assert h.model_dump(mode="json", exclude={key}) == prior
        order = order.model_copy(
            update=dict(
                rules=order.rules.model_copy(update=dict(study=uuid4())),
                approval=digest([version, "successor"]),
                opens=old.opens + timedelta(minutes=2),
            )
        )
        old = ticket(order)
    exposure = dict(research_paid=137_718_320, exposure=137_718_320 + UNIT)
    return order, old, h.model_copy(update=exposure)


def test_renewed_overlapping_caps_include_all_five_unknowns_once() -> None:
    order, target, h = renewed_case()
    assert h.prior_ordered and h.prior_citation
    assert len({HOLD.operation, *(c.operation for c in h.contacts)}) == 5
    assert RENEWED_CALLS == 91 and TOTAL_LIMIT == 14_000_000_000
    assert (RENEWED_LIMIT, RENEWED_TOTAL) == (9_790_161_170, 9_927_879_490)
    assert panel_limits(CHOICE, replacement=True, blocks=True, renewed=True) == (
        RENEWED_CALLS,
        RENEWED_LIMIT,
        RENEWED_TOTAL,
    )
    for method, replace_old, inline, blocks in (
        (CITATION, True, False, True),
        (CHOICE, False, False, True),
        (CHOICE, True, True, True),
        (CHOICE, True, False, False),
    ):
        with pytest.raises(ValueError):
            panel_limits(
                method,
                replacement=replace_old,
                inline=inline,
                blocks=blocks,
                renewed=True,
            )

    prior = [
        (1, UNIT),
        *((1, charge.paid) for charge in h.exclusions[:2]),
        *((i, e.paid) for i, e in enumerate(h.prior_ordered.entries, 1)),
        (4, h.prior_citation.paid),
        *((4, contact.held) for contact in h.contacts),
    ]
    schedule = target.schedule(order)
    all_slots = set(range(1, len(schedule) + 1))
    future = all_slots - {1, 2, 3}
    positions = prior + [(i, UNIT) for i in future]

    def cap(slots: set[int]) -> tuple[int, int]:
        costs = [amount for i, amount in positions if i in slots]
        return len(costs), sum(costs)

    assert (len(prior), sum(v for _, v in prior)) == (13, 1_372_653_170)
    assert len(h.submissions) + len(prior) == 58
    assert h.research_paid + sum(v for _, v in prior) == 1_510_371_490
    assert len(future) == 33 and len(future) * UNIT == 8_417_508_000
    arbitration = {i for i in future if i % 3 == 0}
    assert len(arbitration) == 11 and len(arbitration) * UNIT == 2_805_836_000
    assert len(future - arbitration) * UNIT == 5_611_672_000
    first = {i for i, (s, _) in enumerate(schedule, 1) if s == schedule[0][0]}
    opening = {i for i, (_, slot) in enumerate(schedule, 1) if slot <= 32}
    assert cap(all_slots) == (46, 9_790_161_170)
    assert cap(first) == cap(opening) == (28, 5_198_793_170)
    assert cap(all_slots - first) == cap(all_slots - opening) == (18, 4_591_368_000)
    assert cap(first & opening) == (19, 2_903_109_170)
    assert cap({1, 2, 3}) == (6, 317_186_385)
    assert cap({4, 5, 6}) == (10, 1_820_694_785)
    assert cap({7, 8, 9}) == (3, 765_228_000)
    assert cap({1}) == (4, 292_872_900)
    assert cap({4}) == (7, 1_299_638_855)
    assert cap({5}) == (2, 265_979_930)
    assert [
        cap({i for i, (_, s) in enumerate(schedule, 1) if (s - 24) % 9 // 3 == j})
        for j in range(3)
    ] == [(15, 2_612_870_385), (19, 4_116_378_785), (12, 3_060_912_000)]


@pytest.mark.parametrize("reserved", [False, True])
def test_renewed_assessments_cover_each_original_day(reserved: bool) -> None:
    order, _, h = renewed_case()
    assert h.prior_choice and h.prior_citation
    today = order.opens.date()
    yesterday = h.checks[-1].checked.date()
    # Project two contacts immediately before midnight and three after.
    citation = h.prior_citation.model_copy(
        update=dict(closed=NEW.opens - timedelta(milliseconds=200))
    )
    earlier = h.prior_choice.model_copy(
        update=dict(
            checked=NEW.opens - timedelta(milliseconds=100),
            closed=NEW.opens - timedelta(milliseconds=50),
        )
    )
    h = h.model_copy(update=dict(prior_choice=earlier, prior_citation=citation))
    h.pin(HOLD, order, Budget.quoted(order, daily=None), uuid4(), NEW.closes)
    paid = 234_991_490
    active = int(reserved)
    held = active * UNIT
    book = (held, paid, 5 * UNIT, active)
    tomorrow = today + timedelta(days=1)
    for day, due in ((yesterday, 2 * UNIT), (today, 3 * UNIT), (tomorrow, 0)):
        daily = (held, 0, due)
        assert h.covered((book, book, daily), day, paid, reserved=reserved)
        extra = (held, paid, 5 * UNIT + 1, active)
        assert h.covered((book, extra, daily), day, paid, reserved=reserved)
        for bad in (
            (held, paid, 5 * UNIT - 1, active),
            (held + UNIT, paid, 5 * UNIT, active),
            (held, paid - 1, 5 * UNIT, active),
            (held, paid, 5 * UNIT, active + 1),
        ):
            assert not h.covered((bad, book, daily), day, paid, reserved=reserved)
            assert not h.covered((book, bad, daily), day, paid, reserved=reserved)
        assert not h.covered(
            (book, book, (held + 1, 0, due)), day, paid, reserved=reserved
        )
        if due:
            assert not h.covered(
                (book, book, (held, 0, due - 1)), day, paid, reserved=reserved
            )


def test_renewed_fifth_operation_and_settlement() -> None:
    order, target, h = renewed_case()
    fifth = h.prior_blocks
    assert fifth and h.prior_ordered and h.prior_inline
    prefix = inherited_rows(order, target, h.prior_ordered)
    paid = 234_991_490
    budget = Budget.quoted(order, daily=None)
    pin = h.pin(HOLD, order, budget, target.ticket, NEW.closes)

    def transferred(before: Balances) -> Balances:
        # This fixture has one R1 hold yesterday and four later contacts today.
        account, site, day = before
        assert account == site and account[2] == day[2] == 0
        book = (account[0], account[1], 5 * UNIT, account[3])
        return book, book, (day[0], day[1], 4 * UNIT)

    def settled(i: int) -> Record:
        raw = row(order, target, i, held=0, research=h.research_paid)
        postings = tuple(
            p.model_copy(
                update=dict(
                    prior=transferred(p.prior), balances=transferred(p.balances)
                )
            )
            for p in raw.postings
        )
        return raw.model_copy(update=dict(postings=postings))

    def run(
        rows: tuple[Record, ...],
        history: PanelHistory = h,
        *,
        retained: bool = False,
    ) -> PanelExposure:
        admit, *rest = checks(target, rows, paid, held=5 * UNIT if retained else 0)
        if not retained:
            admit = admit.model_copy(update=dict(balances=transferred(admit.balances)))
        return audit(
            *rows,
            history=history,
            order=order,
            target=target,
            protocol=CHOICE,
            binding=target.binding,
            gates=(admit, *rest),
            pinned=pin,
        )

    base = PanelExposure(1_275_380_000, 137_718_320, 97_273_170, 58, 33)
    assert run(()) == run(prefix) == base and base.ceiling == 9_927_879_490
    new = tuple(settled(i) for i in range(4, 37))
    assert run(prefix + new) == PanelExposure(
        5 * UNIT, h.research_paid, base.review_paid + 33 * 15_000, 91, 0
    )
    with pytest.raises(ValueError):
        run(prefix, retained=True)
    for field in ("prior_inline", "prior_blocks"):
        with pytest.raises(ValueError):
            run(prefix, h.model_copy(update={field: None}))
    for change in (
        dict(held=UNIT - 1),
        dict(checked=h.prior_inline.closed),
        dict(closed=order.opens + timedelta(microseconds=1)),
        dict(operation=h.prior_inline.operation),
        dict(pin=h.prior_inline.pin),
        dict(request=h.prior_inline.request),
    ):
        invalid = fifth.model_copy(update=change)
        with pytest.raises(ValueError):
            h.model_copy(update=dict(prior_blocks=invalid)).pin(
                HOLD, order, budget, target.ticket, NEW.closes
            )
    for field in ("seal", "request", "pin", "binding", "decision"):
        changed = fifth.model_copy(update={field: digest(["foreign", field])})
        with pytest.raises(ValueError):
            run(prefix, h.model_copy(update=dict(prior_blocks=changed)))
    for bad_row in (
        unknown(new[0]),
        new[0].model_copy(update=dict(operation=fifth.operation)),
        new[0].model_copy(update=dict(request=fifth.request)),
    ):
        with pytest.raises(ValueError):
            run((*prefix, bad_row))


def inherited_rows(
    order: Order, target: Ticket, ordered: OrderedHistory
) -> tuple[Record, ...]:
    result = []
    for i in (1, 2, 3):
        proof = ordered.reference(target.binding, i)
        result.append(
            invoice(order, 0, 3, target.opens, target.opens).model_copy(
                update=dict(
                    operation=uuid5(target.ticket, f"blind-v1/{i}"),
                    slot=23 + i,
                    pin=proof,
                    evidence=proof,
                )
            )
        )
    return tuple(result)


@pytest.mark.parametrize("protocol", (CITATION, CHOICE))
def test_first_cell_never_reserves_spends_or_expands_capacity(protocol: str) -> None:
    choice = protocol == CHOICE
    order, target, history = choice_case() if choice else citation_case()
    fees = 97_273_170 if choice else 84_759_745
    prior = 54 if choice else 53
    cap = CHOICE_TOTAL if choice else CITATION_TOTAL
    ordered = history.prior_ordered
    assert ordered and "prior_ordered" not in HISTORY.model_dump(mode="json")
    prefix = inherited_rows(order, target, ordered)

    def run(
        *rows: Record,
        h: PanelHistory = history,
        gates: tuple[Check, ...] | None = None,
    ) -> PanelExposure:
        return audit(
            *rows,
            order=order,
            protocol=protocol,
            history=h,
            target=target,
            binding=target.binding,
            gates=gates,
        )

    initial = PanelExposure(UNIT, PAID, fees, prior, 33)
    assert initial.ceiling == PAID + (8_769_857_170 if choice else 8_757_343_745)
    assert run() == initial
    for i in (1, 2, 3):
        assert run(*prefix[:i]) == initial
        with pytest.raises(ValueError):
            run(*prefix[: i - 1], row(order, target, i))
        for changes in (
            dict(request=digest("hidden request")),
            dict(pin=ordered.reference(ordered.binding, i)),
            dict(evidence=ordered.entries[i - 1].evidence),
            dict(pin=ordered.entries[3].pin),
            dict(pin=prefix[i % 3].pin),
        ):
            with pytest.raises(ValueError):
                run(*prefix[: i - 1], prefix[i - 1].model_copy(update=changes))

    rows = (*prefix, *(row(order, target, i) for i in range(4, 37)))
    assert run(*rows) == PanelExposure(UNIT, PAID, fees + 33 * 15000, prior + 33, 0)
    with pytest.raises(ValueError):
        run(*rows, rows[-1])
    with pytest.raises(ValueError):
        run(*prefix, unknown(rows[3]))
    with pytest.raises(ValueError, match="historical hold or spend"):
        run(gates=checks(target, (), PAID + fees - 1))
    for change in (
        dict(request=ordered.entries[3].request),
        dict(response=ordered.entries[4].response),
        dict(evidence=ordered.entries[2].evidence),
        dict(pin=ordered.entries[2].review_seal),
        dict(operation=ordered.entries[4].operation),
    ):
        with pytest.raises(ValueError):
            run(*prefix, rows[3].model_copy(update=change))
    for amount in (137_718_320, 137_718_321):
        observed = history.model_copy(
            update=dict(research_paid=amount, exposure=amount + UNIT)
        )
        gates = checks(target, (), amount + fees)
        if amount == 137_718_320:
            if choice:
                assert amount + fees + UNIT == 490_067_490
            assert run(h=observed, gates=gates).ceiling == cap
        else:
            with pytest.raises(ValueError, match="risk limits"):
                run(h=observed, gates=gates)


def test_inherited_accounting_and_journal_require_the_citation_panel() -> None:
    order, target, history = citation_case()
    assert history.prior_ordered
    prefix = inherited_rows(order, target, history.prior_ordered)
    for r in prefix:
        assert r.reconcile(POLICY, inherited=True) == (0, 0)
        if r.slot in (24, 25):
            with pytest.raises(ValueError):
                r.reconcile(POLICY)
    for invalid in (
        row(order, target, 1),
        prefix[0].model_copy(update=dict(slot=29)),
        prefix[1].model_copy(update=dict(slot=17)),
        prefix[2].model_copy(update=dict(dispatched=target.opens)),
    ):
        with pytest.raises(ValueError):
            invalid.reconcile(POLICY, inherited=True)

    store = Storage(order, 0, target.binding)
    store.ticket = target
    store.append("panel", 0, b"synthetic panel", target.binding)
    for i, r in enumerate(prefix, 1):
        store.append("skip", i, r.pin.encode("ascii"), r.pin)
        store.rows.append(r)
    journal = store.recover()
    assert journal.position == 3 and journal.review_protocol == CITATION
    lane = Slice(target, tuple(store.entries), prefix, store.tip, ())
    snap = Snapshot((lane,), (), {})
    for r in prefix:
        finding = inspect(
            snap, journal, r.operation, POLICY, at=store.now, withdrawn=False
        )
        assert finding == Finding("skipped", False, 0, 0, "none")
    store.order = order.model_copy(
        update={"rules": order.rules.model_copy(update={"review_protocol": ORDERED})}
    )
    with pytest.raises(ValueError, match="charged skip"):
        store.recover()


def test_choice_uses_exactly_one_invalid_r5_fourth_contact() -> None:
    order, target, history = choice_case()
    ordered, failed = history.prior_ordered, history.prior_citation
    assert ordered and failed and failed.paid == CITATION_FEE
    assert history.exclusions[-1] == failed
    prefix = inherited_rows(order, target, ordered)

    def run(
        *rows: Record,
        h: PanelHistory = history,
        pinned: str | None = None,
    ) -> PanelExposure:
        return audit(
            *rows,
            order=order,
            protocol=CHOICE,
            history=h,
            target=target,
            binding=target.binding,
            pinned=pinned,
        )

    fourth = row(order, target, 4)
    for field in ("excluded", "prior_combined", "prior_ordered", "prior_citation"):
        with pytest.raises(ValueError):
            run(h=history.model_copy(update={field: None}))
    pinned = history.pin(
        HOLD, order, Budget.quoted(order, daily=None), target.ticket, order.closes
    )
    changed = failed.model_copy(update=dict(decision=digest("changed r5 receipt")))
    with pytest.raises(ValueError, match="risk limits"):
        run(h=history.model_copy(update=dict(prior_citation=changed)), pinned=pinned)
    for change in (
        dict(operation=uuid5(failed.ticket, "blind-v1/1")),
        dict(study=ordered.study),
        dict(study=order.rules.study),
        dict(paid=failed.paid - 1),
        dict(paid=failed.paid + 1),
        dict(closed=ordered.closed),
        dict(closed=order.opens + timedelta(microseconds=1)),
        dict(response=ordered.entries[3].response),
        dict(request=history.exclusions[0].request),
        dict(pin=HOLD.request),
    ):
        wrong = failed.model_copy(update=change)
        with pytest.raises(ValueError):
            run(h=history.model_copy(update=dict(prior_citation=wrong)))
    for change in (
        dict(operation=failed.operation),
        dict(request=failed.request),
        dict(response=failed.response),
        dict(pin=failed.pin),
        dict(evidence=failed.decision),
    ):
        with pytest.raises(ValueError):
            run(*prefix, fourth.model_copy(update=change))


@pytest.mark.parametrize(
    ("protocol", "replacement"), ((CITATION, False), (CHOICE, False), (CHOICE, True))
)
def test_gate_verifies_each_inherited_proof_before_the_first_live_reserve(
    protocol: str, replacement: bool
) -> None:
    if replacement:
        order, target, raw = replacement_case()
    else:
        order, target, raw = choice_case() if protocol == CHOICE else citation_case()
    held = 2 * UNIT if replacement else UNIT
    history = raw.model_copy(
        update=dict(ticket=raw.ticket.model_copy(update=dict(stopped=raw.withdrawn)))
    )
    ordered = history.prior_ordered
    assert ordered
    prefix = inherited_rows(order, target, ordered)
    budget = Budget.quoted(order, daily=None)
    version = "independent-panel-v6" if protocol == CHOICE else "independent-panel-v5"
    grant = Mock(
        version="independent-panel-v6b" if replacement else version,
        allocated=replacement,
        inline=False,
        blocks=False,
        renewed=False,
        history=history.pin(HOLD, order, budget, target.ticket, target.deadline),
        ticket=target.ticket,
        protocol=protocol,
        deadline=target.deadline,
    )
    reg = Mock(
        order=order,
        budget=budget,
        seal=digest("synthetic registration"),
        continuation=None,
        frozen=None,
        second_execution=(),
    )
    panel = Mock(registration=reg, key=target.binding, inline=False, blocks=False)

    def verify(rows: tuple[Record, ...], action: Action) -> None:
        gates = checks(target, rows, PAID + prior_paid(protocol), held=held)
        ordinary = {}
        if action.kind == "reserved":
            gates = gates[:2]
            ordinary[rows[-1].operation] = TOTAL_LIMIT
        lane = Slice(target, (), rows, action.head, gates)
        snap = Snapshot((lane,), (), ordinary)
        statement = Statement(
            reg.seal, budget.key, None, ordinary, tuple(r.binding() for r in rows)
        )
        gate = PanelGate(
            grant, panel, history, HOLD, snap, target.opens, target.deadline, reg.seal
        )
        gate._books(snap, statement, action, POLICY, target.opens)

    ask = Request(nonce=digest("synthetic nonce"), envelope={})
    for i, r in enumerate(prefix):
        p = Proposal(r.operation, r.sample, i + 1, r.slot, r.pin, None)
        step = Action("skip", digest(["head", i]), p)
        verify(prefix[:i], step)
        for wrong in (
            replace(p, request=ask),
            replace(p, position=i + 2),
            replace(p, operation=ordered.entries[i].operation),
            replace(p, proof=ordered.reference(ordered.binding, i + 1)),
        ):
            with pytest.raises(PermissionError):
                verify(prefix[:i], replace(step, proposal=wrong))
        with pytest.raises(PermissionError):
            verify(prefix[:i], replace(step, kind="prepare"))

    fourth = row(order, target, 4, held=held)
    p = Proposal(fourth.operation, fourth.sample, 4, fourth.slot, fourth.pin, ask)
    step = Action("prepare", digest("ready"), p)
    verify(prefix, step)
    hold = unknown(fourth).model_copy(update=dict(dispatched=None, request=p.checksum))
    verify((*prefix, hold), replace(step, kind="reserved"))
    if history.prior_choice:
        assert fourth.slot == 27
        missing = row(order, target, 4).postings[:1]
        changed = hold.model_copy(update=dict(postings=missing))
        with pytest.raises(PermissionError, match="legacy reserve"):
            verify((*prefix, changed), replace(step, kind="reserved"))
        prior = history.prior_choice
        for old in (prior.operation, uuid5(prior.ticket, "blind-v1/2")):
            with pytest.raises(PermissionError, match="Excluded R6 operation"):
                verify(prefix, replace(step, proposal=replace(p, operation=old)))
        for pin in prior.pins:
            with pytest.raises(PermissionError, match="Repeated"):
                verify(prefix, replace(step, proposal=replace(p, proof=pin)))
    for proof in (
        prefix[2].pin,
        ordered.entries[3].pin,
        ordered.entries[4].request,
        *(pin for failed in history.exclusions for pin in failed.pins),
    ):
        with pytest.raises(PermissionError, match="Repeated"):
            verify(prefix, replace(step, proposal=replace(p, proof=proof)))

    panel.blocks = True
    with pytest.raises(PermissionError, match="historical liability"):
        verify(prefix, step)
    panel.blocks = False
    grant.renewed = True
    with pytest.raises(PermissionError, match="historical liability"):
        verify(prefix, step)
    grant.renewed = False
    grant.version = version if replacement else "independent-panel-v6b"
    grant.allocated = not replacement
    with pytest.raises(PermissionError, match="historical liability"):
        verify(prefix, step)


@pytest.mark.parametrize(
    ("protocol", "replacement", "inline"),
    (
        (CITATION, False, False),
        (CHOICE, False, False),
        (CHOICE, True, False),
        (CHOICE, True, True),
    ),
)
def test_mixed_caps_preserve_each_physical_charge_position(
    protocol: str, replacement: bool, inline: bool
) -> None:
    choice = protocol == CHOICE
    if inline:
        order, target, history = inline_case()
    elif replacement:
        order, target, history = replacement_case()
    else:
        order, target, history = choice_case() if choice else citation_case()
    ordered = history.prior_ordered
    assert ordered
    assert ORDERED_FEES == (12613925, 11690180, 12623305, 11745430, 10903930)
    assert (CITATION_CALLS, CITATION_LIMIT, CITATION_TOTAL) == (
        86,
        8_757_343_745,
        8_895_062_065,
    )
    assert (CHOICE_CALLS, CHOICE_LIMIT, CHOICE_TOTAL) == (
        87,
        8_769_857_170,
        8_907_575_490,
    )
    schedule = target.schedule(order)
    earlier = (UNIT, PRIOR_FEE, COMBINED_FEE)
    # R5's one settled invalid occupies position four in R6's historical book.
    costs = [
        *((1, cost) for cost in earlier),
        *((i, e.paid) for i, e in enumerate(ordered.entries, 1)),
        *([(4, history.prior_citation.paid)] if history.prior_citation else []),
        *((4, contact.held) for contact in history.contacts),
        *((i, UNIT) for i in range(4, 37)),
    ]

    def cap(positions: set[int]) -> tuple[int, int]:
        amounts = [cost for i, cost in costs if i in positions]
        return len(amounts), sum(amounts)

    first = {i for i, (s, _) in enumerate(schedule, 1) if s == schedule[0][0]}
    opening = {i for i, (_, slot) in enumerate(schedule, 1) if slot <= 32}
    all_slots = set(range(1, 37))
    if inline:
        assert cap(all_slots) == (44, 9_280_009_170)
        assert cap(first) == cap(opening) == (26, 4_688_641_170)
        assert cap(first & opening) == (17, 2_392_957_170)
        assert cap({4}) == (5, 789_486_855)
        assert cap({4, 5, 6}) == (8, 1_310_542_785)
        simplified = (17, 3_606_226_785)
    elif replacement:
        assert cap(all_slots) == (43, REPLACEMENT_LIMIT)
        assert cap(first) == cap(opening) == (25, 4_433_565_170)
        assert cap(first & opening) == (16, 2_137_881_170)
        assert cap({4}) == (4, 534_410_855)
        assert cap({4, 5, 6}) == (7, 1_055_466_785)
        simplified = (16, 3_351_150_785)
    else:
        earlier_cap = (42, CHOICE_LIMIT) if choice else (41, CITATION_LIMIT)
        assert cap(all_slots) == earlier_cap
        game = (24, 4_178_489_170) if choice else (23, 4_165_975_745)
        assert cap(first) == cap(opening) == game
        assert cap(first & opening) == (
            (15, 1_882_805_170) if choice else (14, 1_870_291_745)
        )
        assert cap({4}) == ((3, 279_334_855) if choice else (2, 266_821_430))
        assert cap({4, 5, 6}) == ((6, 800_390_785) if choice else (5, 787_877_360))
        simplified = (15, 3_096_074_785) if choice else (14, 3_083_561_360)
    assert cap(all_slots - first) == cap(all_slots - opening) == (18, 4_591_368_000)
    assert cap({1}) == (4, 292_872_900)
    assert cap({5}) == (2, 265_979_930)
    assert cap({1, 2, 3}) == (6, 317_186_385)
    assert cap({7, 8, 9}) == (3, 765_228_000)
    assert [
        cap({i for i, (_, s) in enumerate(schedule, 1) if (s - 24) % 9 // 3 == j})
        for j in range(3)
    ] == [(15, 2_612_870_385), simplified, (12, 3_060_912_000)]


def test_inline_three_holds_no_duplicate_consumption() -> None:
    order, target, raw = inline_case()
    research = 137_718_320
    h = raw.model_copy(update=dict(research_paid=research, exposure=research + UNIT))
    assert h.prior_ordered and h.prior_launch and h.prior_choice
    prefix = inherited_rows(order, target, h.prior_ordered)
    paid = tuple(
        row(order, target, i, held=3 * UNIT, research=research) for i in range(4, 37)
    )

    def run(
        history: PanelHistory, rows: tuple[Record, ...], held: int = 3 * UNIT
    ) -> PanelExposure:
        return audit(
            *rows,
            order=order,
            target=target,
            binding=target.binding,
            history=history,
            protocol=CHOICE,
            gates=checks(target, rows, 234_991_490, held=held),
        )

    assert panel_limits(CHOICE, replacement=True, inline=True) == (
        89,
        9_280_009_170,
        9_417_727_490,
    )
    base = PanelExposure(765_228_000, research, 97_273_170, 56, 33)
    assert run(h, ()) == run(h, prefix) == base
    assert base.ceiling == 9_417_727_490
    assert run(h, prefix + paid) == PanelExposure(
        3 * UNIT, research, base.review_paid + 33 * 15000, 89, 0
    )
    with pytest.raises(ValueError):
        panel_limits(CHOICE, inline=True)
    for held in (2 * UNIT, 4 * UNIT):
        with pytest.raises(ValueError):
            run(h, prefix, held)
    with pytest.raises(ValueError):
        run(h, prefix + (unknown(paid[0]),))
    with pytest.raises(ValueError):
        run(h.model_copy(update=dict(prior_choice=None)), prefix)
    for field in ("binding", "operation", "pin", "request", "decision", "study"):
        conflict = h.prior_launch.model_copy(
            update={field: getattr(h.prior_choice, field)}
        )
        with pytest.raises(ValueError):
            run(h.model_copy(update=dict(prior_launch=conflict)), prefix)


def test_replacement_preserves_two_unknowns_through_all_33_new_positions() -> None:
    order, target, raw = replacement_case()
    settled, research = 234_991_490, 137_718_320
    history = raw.model_copy(
        update=dict(research_paid=research, exposure=research + UNIT)
    )
    assert history.prior_ordered and history.prior_choice
    prefix = inherited_rows(order, target, history.prior_ordered)
    paid = (
        row(order, target, i, held=2 * UNIT, research=research) for i in range(4, 37)
    )
    rows = (*prefix, *paid)

    def run(
        *items: Record,
        gates: tuple[Check, ...] | None = None,
    ) -> PanelExposure:
        return audit(
            *items,
            order=order,
            target=target,
            binding=target.binding,
            history=history,
            protocol=CHOICE,
            gates=checks(target, items, settled, held=2 * UNIT)
            if gates is None
            else gates,
        )

    assert panel_limits(CHOICE) == (CHOICE_CALLS, CHOICE_LIMIT, CHOICE_TOTAL)
    with pytest.raises(ValueError):
        panel_limits(CITATION, replacement=True)
    assert (
        panel_limits(CHOICE, replacement=True)
        == (
            REPLACEMENT_CALLS,
            REPLACEMENT_LIMIT,
            REPLACEMENT_TOTAL,
        )
        == (88, 9_024_933_170, 9_162_651_490)
    )
    base = PanelExposure(510_152_000, research, 97_273_170, 55, 33)
    assert run() == run(*prefix) == base
    assert base.ceiling == REPLACEMENT_TOTAL < TOTAL_LIMIT
    assert base.research_paid + base.review_paid == settled
    assert base.remaining_positions * UNIT == 8_417_508_000
    assert len([r for r in rows[3:] if (r.slot - 24) % 3 == 2]) == 11
    assert run(*rows) == PanelExposure(
        2 * UNIT, research, base.review_paid + 33 * 15000, 88, 0
    )
    with pytest.raises(ValueError):
        run(*rows, rows[3])
    with pytest.raises(ValueError):
        run(*prefix, unknown(rows[3]))
    # Preserve both historical holds even after a new payment settles.
    reserve, settlement = rows[3].postings
    short = settlement.model_copy(
        update=dict(
            prior=books(2 * UNIT, settled, active=1),
            balances=books(UNIT, settled + 15000),
        )
    )
    with pytest.raises(ValueError, match="after settlement"):
        run(*prefix, rows[3].model_copy(update=dict(postings=(reserve, short))))

    (admit,) = checks(target, (), settled, held=2 * UNIT)
    for index in range(3):
        balances = list(admit.balances)
        # The R1 reservation belongs to the previous UTC day. R6 is same-day.
        minimum = UNIT if index == 2 else 2 * UNIT
        balances[index] = books(minimum - 1, settled)[index]
        with pytest.raises(ValueError, match="historical hold or spend"):
            run(gates=(admit.model_copy(update=dict(balances=tuple(balances))),))
        balances[index] = books(minimum, settled)[index]
        exact = admit.model_copy(update=dict(balances=tuple(balances)))
        assert run(gates=(exact,)) == base
    with pytest.raises(ValueError, match="Uncovered exposure"):
        # Logical admission still requires all 36 slots, not only 33.
        low = dict(site_limit=settled + 2 * UNIT + R2_LIMIT - 1)
        run(gates=(admit.model_copy(update=low),))


@pytest.mark.parametrize("reserved", [False, True])
def test_joint_books_bind_each_utc_day_and_only_one_executor(reserved: bool) -> None:
    order, _, h = replacement_case()
    assert h.prior_choice
    today = order.opens.date()
    tomorrow = today + timedelta(days=1)
    yesterday = h.checks[-1].checked.date()
    assert yesterday < today == h.prior_choice.checked.date()
    active = int(reserved)
    held = (2 + active) * UNIT
    spent = 234_991_490
    # Daily attribution is independent of the execution slot and aggregate limits.
    for day, past in ((yesterday, UNIT), (today, UNIT), (tomorrow, 2 * UNIT)):
        matched = books(held, spent, active=active, past=past)
        assert h.covered(matched, day, spent, reserved=reserved)
        for wrong in (
            books(held + UNIT, spent, active=active, past=past + UNIT),
            books(held, spent, active=active, past=past - 1),
            books(held, spent, active=active + 1, past=past),
            books(held, spent - 1, active=active, past=past),
        ):
            assert not h.covered(wrong, day, spent, reserved=reserved)

    same = h.prior_choice.model_copy(update=dict(checked=h.checks[-1].checked))
    both = h.model_copy(update=dict(prior_choice=same))
    together = books(held, spent, active=active)
    assert both.covered(together, yesterday, spent, reserved=reserved)
    assert not both.covered(together, today, spent, reserved=reserved)


def test_citation_requires_complete_distinct_ordered_accounts() -> None:
    order, target, history = citation_case()
    ordered = history.prior_ordered
    assert ordered and history.prior_combined
    budget = Budget.quoted(order, daily=None)

    def pin(h: PanelHistory) -> str:
        return h.pin(HOLD, order, budget, target.ticket, order.closes)

    for field in ("excluded", "prior_combined", "prior_ordered"):
        with pytest.raises(ValueError):
            pin(history.model_copy(update={field: None}))
    with pytest.raises(ValueError):
        audit(history=history)
    for index in (0, 4, 5):
        with pytest.raises(ValueError):
            ordered.reference(target.binding, index)
    first, second, third, fourth, last = ordered.entries
    for changes in (
        dict(study=order.rules.study),
        dict(study=history.positions[17]),
        dict(binding=history.prior_combined.pin),
        dict(seal=HOLD.request),
        dict(decision=first.evidence),
        dict(opened=history.withdrawn),
        dict(closed=ordered.opened),
        dict(closed=order.opens + timedelta(microseconds=1)),
        dict(entries=(*ordered.entries[:4], first)),
        dict(entries=(second, first, third, fourth, last)),
        dict(entries=(*ordered.entries[:4], last.model_copy(update=dict(paid=1)))),
    ):
        wrong = ordered.model_copy(update=changes)
        with pytest.raises(ValueError):
            pin(history.model_copy(update=dict(prior_ordered=wrong)))
    for i, e in enumerate(ordered.entries):
        altered = e.model_copy(
            update=dict(review_seal=digest("unexpected seal") if i >= 3 else None)
        )
        entries = (*ordered.entries[:i], altered, *ordered.entries[i + 1 :])
        bad = ordered.model_copy(update=dict(entries=entries))
        with pytest.raises(ValueError):
            pin(history.model_copy(update=dict(prior_ordered=bad)))
    swapped = (
        first.model_copy(update=dict(paid=second.paid)),
        second.model_copy(update=dict(paid=first.paid)),
        third,
        fourth,
        last,
    )
    with pytest.raises(ValueError):
        bad = ordered.model_copy(update=dict(entries=swapped))
        pin(history.model_copy(update=dict(prior_ordered=bad)))
    different = ordered.model_copy(update=dict(decision=digest("other decision")))
    assert pin(history.model_copy(update=dict(prior_ordered=different))) != pin(history)


def test_replacement_refuses_wrong_history_and_replayed_fourth_contact() -> None:
    order, target, history = replacement_case()
    pending, failed = history.prior_choice, history.prior_citation
    assert pending and failed and history.prior_ordered
    budget = Budget.quoted(order, daily=None)

    def pin(h: PanelHistory) -> str:
        return h.pin(HOLD, order, budget, target.ticket, order.closes)

    expected = pin(history)
    assert pin(history.model_copy(update=dict(prior_choice=None))) != expected
    with pytest.raises(ValueError):
        pin(history.model_copy(update=dict(prior_citation=None)))
    for changes in (
        dict(study=target.ticket),
        dict(study=HOLD.operation),
        dict(study=history.positions[7]),
        dict(study=failed.ticket),
        dict(study=history.prior_ordered.entries[1].operation),
        dict(operation=uuid5(pending.ticket, "blind-v1/1")),
        dict(operation=uuid5(target.ticket, "blind-v1/4")),
        dict(pin=failed.response),
        dict(request=HOLD.request),
        dict(binding=pending.request),
        dict(held=UNIT - 1),
        dict(held=UNIT + 1),
        dict(checked=failed.closed),
        dict(checked=pending.closed + timedelta(microseconds=1)),
        dict(closed=order.opens + timedelta(microseconds=1)),
    ):
        changed = pending.model_copy(update=changes)
        with pytest.raises(ValueError):
            pin(history.model_copy(update=dict(prior_choice=changed)))
    prefix = inherited_rows(order, target, history.prior_ordered)
    fourth = row(order, target, 4, held=2 * UNIT)

    def run(item: Record, h: PanelHistory = history) -> PanelExposure:
        return audit(
            *prefix,
            item,
            order=order,
            target=target,
            binding=target.binding,
            history=h,
            protocol=CHOICE,
            pinned=expected,
            gates=checks(target, (item,), PAID + 97_273_170, held=2 * UNIT),
        )

    assert run(fourth).submissions == 56
    for field in ("seal", "binding", "request", "pin", "decision"):
        changed = pending.model_copy(update={field: digest(["wrong", field])})
        with pytest.raises(ValueError, match="risk limits"):
            run(fourth, history.model_copy(update=dict(prior_choice=changed)))
    for changes in (
        dict(operation=pending.operation),
        dict(pin=pending.pin),
        dict(evidence=pending.decision),
        dict(request=pending.request),
        dict(response=pending.request),
    ):
        with pytest.raises(ValueError):
            run(fourth.model_copy(update=changes))


def test_enrollment_precedes_opening_and_needs_the_independent_panel_key() -> None:
    opened = NEW.opens + timedelta(minutes=15)
    end = opened + timedelta(hours=3)
    key = digest([NEW.key, HISTORY.heads, opened.isoformat()])
    actual = CURRENT.model_copy(update=dict(opens=opened, binding=key, deadline=end))
    assert audit(target=actual, pinned=PIN, binding=key) == audit(pinned=PIN)
    with pytest.raises(ValueError):
        audit(target=actual, pinned=PIN)
    with pytest.raises(ValueError):
        other = actual.model_copy(update=dict(ticket=uuid4()))
        audit(target=other, binding=key, pinned=PIN)
    with pytest.raises(ValueError):
        audit(target=actual, binding=key, deadline=end, pinned=PIN)
    tick = timedelta(microseconds=1)
    with pytest.raises(ValueError):
        audit(target=actual, binding=key, deadline=end - tick)
    with pytest.raises(ValueError):
        audit(
            target=actual.model_copy(update=dict(deadline=end + tick)),
            binding=key,
            pinned=PIN,
        )


def test_skipped_arbitration_does_not_expand_other_allowances() -> None:
    skip = invoice(NEW, 0, 3, CURRENT.opens, CURRENT.opens).model_copy(
        update={"operation": uuid5(CURRENT.ticket, "blind-v1/3")}
    )
    result = audit(row(NEW, CURRENT, 1), row(NEW, CURRENT, 2), skip)
    assert result == PanelExposure(UNIT, PAID, 30000, 48, 33)


def test_late_evidence_new_unknown_or_missing_hold_stops_even_with_new_pin() -> None:
    for changes in (
        dict(new_evidence=True),
        dict(unresolved=()),
        dict(unresolved=(HOLD.operation, uuid4())),
        dict(heads=(HISTORY.heads[0],) * 2),
        dict(positions=POSITIONS[:45]),
        dict(submissions=HISTORY.submissions + (uuid4(),)),
        dict(submissions=POSITIONS[:43]),
        dict(exposure=PAID),
        dict(exposure=PAID + UNIT * 2),
        dict(
            research_paid=TOTAL_LIMIT - BLIND_LIMIT + 1,
            exposure=TOTAL_LIMIT - R2_LIMIT + 1,
        ),
        dict(withdrawn=NEW.opens + timedelta(seconds=1)),
        dict(checks=(*HISTORY.checks[:3], HISTORY.checks[2])),
    ):
        with pytest.raises(ValueError):
            audit(history=HISTORY.model_copy(update=changes))
    for mutation in (
        dict(owner=uuid4()),
        dict(sample=OLD.selections[1].sample),
        dict(slot=25),
        dict(operation=uuid4()),
        dict(response=digest("late")),
        dict(dispatched=None),
        dict(postings=()),
    ):
        with pytest.raises(ValueError):
            audit(old=HOLD.model_copy(update=mutation))
    admission = checks(CURRENT, ())[0]
    with pytest.raises(ValueError):
        audit(gates=(admission.model_copy(update=dict(balances=books(0, PAID))),))
    with pytest.raises(ValueError):
        audit(
            history=HISTORY.model_copy(update=dict(heads=HISTORY.heads[::-1])),
            pinned=PIN,
        )


def test_no_old_request_protocol_or_new_unsettled_dispatch() -> None:
    first, second = row(NEW, CURRENT, 1), row(NEW, CURRENT, 2)
    with pytest.raises(ValueError):
        audit(unknown(first))
    settlement = first.postings[-1].model_copy(
        update=dict(prior=books(UNIT, PAID, active=1), balances=books(0, PAID + 15000))
    )
    with pytest.raises(ValueError, match="after settlement"):
        audit(first.model_copy(update=dict(postings=(first.postings[0], settlement))))
    for changes in (
        dict(operation=HOLD.operation),
        dict(request=HOLD.request),
        dict(pin=HOLD.pin),
        dict(state="invalid"),
        dict(consumed=1),
    ):
        with pytest.raises(ValueError):
            audit(first.model_copy(update=changes))
    with pytest.raises(ValueError):
        audit(first, second.model_copy(update=dict(response=first.response)))
    with pytest.raises(ValueError):
        audit(protocol=digest("different authorization"))
    previous = OLD.rules.review_protocol
    changed = NEW.rules.model_copy(update=dict(review_protocol=previous))
    with pytest.raises(ValueError):
        audit(order=NEW.model_copy(update=dict(rules=changed)), protocol=previous)
    with pytest.raises(ValueError):
        audit(target=CURRENT.model_copy(update=dict(ticket=PRIOR.ticket)))
    reversed_order = NEW.model_copy(update=dict(selections=NEW.selections[::-1]))
    with pytest.raises(ValueError):
        audit(order=reversed_order)


type Legacy = tuple[Registration, PanelHistory, tuple[UUID, ...]]


@pytest.fixture(scope="module")
def legacy(review: Review, frozen: FrozenTransfer) -> Legacy:
    reg = review[0].model_copy(update={"frozen": frozen})
    link = reg.continuation
    assert link and link.review and link.recheck
    t = ticket(reg.order)
    end = t.opens + timedelta(seconds=15)
    pending = uuid5(t.ticket, "blind-v1/1")
    day = reg.budget.daily
    checks = tuple(
        check.model_copy(
            update=dict(
                ticket=t.ticket,
                operation=pending if check.operation else None,
                checked=t.opens,
                day_receipt=day.receipt if day else None,
                effective=day.nano if day else check.ordinary,
            )
        )
        for check in HISTORY.checks
    )
    # Sixteen final operations come from the second closed candidate journal.
    positions = (
        *link.execution_positions,
        *reg.second_execution,
        *(uuid4() for _ in range(16)),
    )
    paid = tuple(
        op
        for position, op in enumerate(positions, 1)
        if position not in (9, 10, 17, 23 + 17)
    )
    failures = link.review.failed, link.recheck.failed, frozen.failed
    h = HISTORY.model_copy(
        update=dict(
            order=reg.order,
            budget=reg.budget,
            ticket=t.model_copy(update={"stopped": end}),
            withdrawn=end,
            positions=positions,
            submissions=(*paid, *failures),
            checks=checks,
            unresolved=(pending,),
        )
    )
    return reg, h, paid


def _verify(
    legacy: Legacy,
    *,
    history: PanelHistory | None = None,
    registration: Registration | None = None,
) -> None:
    reg, h, paid = legacy
    verify_legacy(
        registration or reg,
        history or h,
        paid=paid,
        positions=h.positions,
        panel=h.ticket.binding,
        heads=h.heads,
    )


def test_sc161_requires_each_real_submission_and_only_one_hold(legacy: Legacy) -> None:
    reg, h, paid = legacy
    _verify(legacy)
    assert len(paid) == 42 and len(h.submissions) == 45
    assert len(h.submissions) + 1 + 36 == SUBMISSION_LIMIT
    # Physical order need not match logical slot order.
    _verify(legacy, history=h.model_copy(update={"submissions": h.submissions[::-1]}))
    for i in (0, 41, 42, 43, 44):
        for invalid in (uuid4(), paid[1], h.positions[8], h.unresolved[0]):
            rows = (*h.submissions[:i], invalid, *h.submissions[i + 1 :])
            with pytest.raises(ValueError):
                _verify(legacy, history=h.model_copy(update={"submissions": rows}))
    with pytest.raises(ValueError):
        _verify(legacy, registration=reg.model_copy(update={"frozen": None}))


def test_sealed_positions_cannot_be_replaced_by_skips(legacy: Legacy) -> None:
    reg, h, paid = legacy
    # Mutate both reads together. Counts alone still match.
    for missing in (1, 12, 19, 23 + 3, 23 + 8, 23 + 9, 23 + 23):
        substitute = h.positions[8 if missing <= 23 else 23 + 16]
        invalid = (set(paid) - {h.positions[missing - 1]}) | {substitute}
        changed = tuple(op for op in h.positions if op in invalid)
        assert len(changed) == len(paid)
        altered = h.model_copy(update={"submissions": (*changed, *h.submissions[42:])})
        with pytest.raises(ValueError):
            _verify((reg, altered, changed))
    with pytest.raises(ValueError):
        _verify((reg, h, paid[::-1]))


def test_panel_and_operation_identities_cannot_cross(legacy: Legacy) -> None:
    reg, h, paid = legacy
    assert reg.frozen and reg.continuation
    for invalid in (
        h.order.rules.study,
        reg.trial,
        reg.continuation.ticket,
        h.ticket.ticket,
        reg.frozen.ticket,
        reg.frozen.failed,
        h.unresolved[0],
    ):
        changed = (*paid[:-1], invalid)
        altered = h.model_copy(
            update=dict(
                positions=(*h.positions[:-1], invalid),
                submissions=(*changed, *h.submissions[42:]),
            )
        )
        with pytest.raises(ValueError):
            _verify((reg, altered, changed))
    for change in (
        dict(heads=h.heads[::-1]),
        dict(positions=h.positions[::-1]),
        dict(positions=(*h.positions[:30], *h.positions[30:][::-1])),
        dict(ticket=h.ticket.model_copy(update={"binding": digest("other")})),
        dict(ticket=h.ticket.model_copy(update={"stopped": None})),
        dict(new_evidence=True),
        dict(exposure=h.research_paid),
        dict(research_paid=0, exposure=UNIT),
        dict(unresolved=()),
        dict(order=NEW),
        dict(budget=BUDGET),
        dict(checks=(*h.checks[:3], h.checks[2])),
    ):
        with pytest.raises(ValueError):
            _verify(legacy, history=h.model_copy(update=change))
