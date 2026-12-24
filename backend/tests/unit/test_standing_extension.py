"""Synthetic, independent clock and ledger cuts. No grants, SQL or transport."""

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from test_database_intake_rule import decision
from test_standing_intake import NOW, debit

from game_market_intel.storage.postgresql.standing_history import Entry, Interval
from tools.database_diagnostics import Denied
from tools.database_plan import digest
from tools.standing_extension import Extension, Renewal

_TICK = timedelta(microseconds=1)
_LATER = NOW + timedelta(days=3)
_SECOND = digest("second admission")
_THIRD = digest("third admission")


def _plan() -> Extension:
    first = decision()
    end = first.previous.ends + timedelta(days=7)
    return Extension(
        first,
        first.pin,
        end - timedelta(days=14),
        NOW - timedelta(hours=1),
        first.previous.ends - _TICK,
        end,
        end + timedelta(minutes=1),
        digest("time only"),
        digest("new security"),
        digest("new compatibility"),
        uuid4(),
        uuid4(),
    )


def _row(plan: Extension) -> Renewal:
    return Renewal(
        plan.amendment.original,
        plan.evidence,
        plan.approved,
        plan.until_at,
        _LATER - timedelta(minutes=1),
    )


def _cycle(plan: Extension, number: int, *extra: Entry) -> Interval:
    return Interval(
        cycle=number,
        approval=_SECOND if number == 2 else _THIRD,
        supplement=plan.supplement,
        history=(*plan.amendment.previous.history, *extra),
        deadline=_LATER + timedelta(minutes=10 * number),
        ends=plan.until_at,
        stopped=False,
        withdrawn=False,
    )


def _charge() -> Entry:
    return debit(2, 1, True).model_copy(
        update={"expires": _LATER + timedelta(minutes=4)}
    )


def test_approval_precedes_expiry_but_installation_and_readback_can_follow() -> None:
    plan = _plan()
    old = plan.amendment
    row = _row(plan)
    with pytest.raises(Denied):
        old.check(old.pin, _LATER)
    plan.before_install(plan.evidence, old.previous, plan.approved)
    plan.before_install(plan.evidence, old.previous, row.recorded)
    plan.readback(row, _LATER)
    second = _cycle(plan, 2)
    balance = plan.before_enrol(
        row,
        old.previous,
        _SECOND,
        _LATER,
        cycle=2,
        starts=_LATER,
        deadline=second.deadline,
    )
    assert balance == old.remainder()
    assert _second(plan, row, second) == balance
    assert old.previous.ends < row.recorded
    assert old.pin == plan.supplement
    assert second.history == old.previous.history


def test_time_bounds_apply_even_with_a_recomputed_evidence_pin() -> None:
    plan = _plan()
    first_end = plan.amendment.previous.ends
    for invalid in (
        replace(plan, approved=first_end),
        replace(plan, approved=_row(plan).recorded),
        replace(plan, approved=plan.sealed - _TICK),
        replace(plan, accepted=plan.sealed + _TICK),
        replace(plan, sealed=NOW),
        replace(plan, until_at=first_end),
        replace(plan, accepted=plan.accepted - _TICK),
        replace(plan, ceiling=plan.until_at - _TICK),
        replace(plan, accepted=plan.accepted + _TICK, until_at=plan.until_at + _TICK),
        replace(plan, approved=plan.approved.replace(tzinfo=None)),
    ):
        with pytest.raises(Denied):
            invalid.check(invalid.evidence, _LATER)
    cut = replace(plan, ceiling=plan.until_at)
    cut.readback(_row(cut), cut.until_at - _TICK)
    for now in (plan.approved - _TICK, plan.until_at, _LATER.replace(tzinfo=None)):
        with pytest.raises(Denied):
            plan.before_install(plan.evidence, plan.amendment.previous, now)
        with pytest.raises(Denied):
            plan.readback(_row(plan), now)


def test_no_rebinding_the_amendment_or_the_review() -> None:
    plan = _plan()
    old = plan.amendment
    for broken in (
        replace(plan, amendment=replace(old, registration=uuid4())),
        replace(plan, amendment=replace(old, owner=uuid4())),
        replace(plan, trial=plan.origin),
        replace(plan, origin=old.owner),
        replace(plan, amendment=replace(old, gap=digest("replacement"))),
        replace(plan, supplement=digest("different proof")),
        replace(plan, compatibility=plan.security),
        replace(plan, authority=old.authority),
    ):
        with pytest.raises(Denied):
            broken.check(broken.evidence, _LATER)
    # A new source pair needs both the original review pin and database check.
    for changed in (
        replace(plan, trial=uuid4()),
        replace(plan, origin=uuid4()),
        replace(plan, accepted=plan.accepted + _TICK),
        replace(plan, sealed=plan.sealed + _TICK),
        replace(plan, approved=plan.approved - _TICK),
        replace(plan, ceiling=plan.ceiling + _TICK),
        replace(plan, until_at=plan.until_at - _TICK),
        replace(plan, authority=digest("different review")),
    ):
        changed.check(changed.evidence, _LATER)
        with pytest.raises(Denied):
            changed.check(plan.evidence, _LATER)
    for change in (
        {"stopped": False},
        {"withdrawn": True},
        {"history": old.previous.history[:-1]},
    ):
        with pytest.raises(Denied):
            plan.before_install(
                plan.evidence, old.previous.model_copy(update=change), _LATER
            )


def test_before_enrol_and_confirm_check_the_same_scope_and_latest_clock() -> None:
    plan = _plan()
    before = plan.amendment.previous
    early = replace(_row(plan), recorded=plan.approved)
    row = _row(plan)
    first_end = before.ends
    limit = first_end + timedelta(hours=3)
    balance = plan.before_enrol(
        early,
        before,
        _SECOND,
        first_end,
        cycle=2,
        starts=first_end,
        deadline=limit,
    )
    installed = _cycle(plan, 2).model_copy(update={"deadline": limit})
    live = plan.confirm(
        early,
        before,
        installed,
        _SECOND,
        limit - _TICK,
        cycle=2,
        starts=first_end,
        deadline=limit,
    )
    assert live == balance
    later = _LATER + _TICK
    for record, now, cycle, starts, end in (
        (early, plan.approved, 2, plan.approved, limit - _TICK),
        (early, first_end, 2, first_end - _TICK, limit - _TICK),
        (early, first_end, 2, first_end, limit + _TICK),
        (early, limit, 2, first_end, limit),
        (row, _LATER, 2, row.recorded - _TICK, later),
        (row, _LATER, 2, later, later + _TICK),
        (row, _LATER, 3, _LATER, later),
        (row, _LATER, 2, _LATER.replace(tzinfo=None), later),
        (row, _LATER, 2, _LATER, later.replace(tzinfo=None)),
        (row, plan.until_at - _TICK, 2, plan.until_at - _TICK, plan.until_at + _TICK),
    ):
        with pytest.raises(Denied):
            plan.before_enrol(
                record, before, _SECOND, now, cycle=cycle, starts=starts, deadline=end
            )
        with pytest.raises(Denied):
            plan.confirm(
                record,
                before,
                installed.model_copy(update={"deadline": end}),
                _SECOND,
                now,
                cycle=cycle,
                starts=starts,
                deadline=end,
            )


def _second(
    plan: Extension, row: Renewal, installed: Interval
) -> tuple[tuple[int, int], tuple[int, int]]:
    return plan.confirm(
        row,
        plan.amendment.previous,
        installed,
        _SECOND,
        _LATER,
        cycle=2,
        starts=_LATER,
        deadline=_cycle(plan, 2).deadline,
    )


def test_independent_row_and_active_cycle_must_match_before_work() -> None:
    plan = _plan()
    before = plan.amendment.previous
    row = _row(plan)
    second = _cycle(plan, 2)
    for bad in (
        replace(row, evidence=digest("other extension")),
        replace(row, original=digest("other scope")),
        replace(row, recorded=plan.approved - _TICK),
        replace(row, recorded=_LATER + _TICK),
        replace(row, approved=row.recorded),
        replace(row, until_at=row.until_at - _TICK),
    ):
        with pytest.raises(Denied):
            _second(plan, bad, second)
    for change in (
        {"cycle": 3},
        {"withdrawn": True},
        {"stopped": True},
        {"supplement": digest("unrelated")},
        {"approval": digest("unreviewed")},
        {"ends": before.ends},
        {"deadline": _LATER},
        {"deadline": second.deadline - _TICK},
        {"deadline": second.deadline + _TICK},
        {"history": before.history[:-1]},
        {"history": (*before.history, _charge())},
    ):
        with pytest.raises(Denied):
            _second(plan, row, second.model_copy(update=change))


def _third(
    plan: Extension, previous: Interval, current: Interval
) -> tuple[tuple[int, int], tuple[int, int]]:
    return plan.confirm(
        _row(plan),
        previous,
        current,
        _THIRD,
        _LATER,
        cycle=3,
        starts=_LATER,
        deadline=_cycle(plan, 3).deadline,
        previous_approval=_SECOND,
    )


def test_cycle_three_inherits_all_debits_and_preserves_recovery() -> None:
    plan = _plan()
    draw = _charge()
    second = _cycle(plan, 2, draw).model_copy(update={"stopped": True})
    third = _cycle(plan, 3, draw)
    row = _row(plan)
    (http, size), recovery = plan.amendment.remainder()
    expected = ((http - draw.http, size - draw.bytes), recovery)
    proposed = plan.before_enrol(
        row,
        second,
        _THIRD,
        _LATER,
        cycle=3,
        starts=_LATER,
        deadline=third.deadline,
        previous_approval=_SECOND,
    )
    assert proposed == expected
    for _ in range(2):
        assert _third(plan, second, third) == expected
    with pytest.raises(Denied):
        plan.confirm(
            row,
            second,
            third,
            _THIRD,
            _LATER,
            cycle=3,
            starts=_LATER,
            deadline=third.deadline,
        )
    with pytest.raises(Denied):
        _third(plan, second, _cycle(plan, 3))
    for change in (
        {"approval": _THIRD},
        {"supplement": digest("replaced")},
        {"withdrawn": True},
        {"stopped": False},
        {"ends": plan.until_at - _TICK},
        {"deadline": row.recorded},
    ):
        with pytest.raises(Denied):
            _third(plan, second.model_copy(update=change), third)
    wrong = plan.amendment.previous.history[0].model_copy(
        update={"observation": digest("different prior observation")}
    )
    history = (wrong, *second.history[1:])
    with pytest.raises(Denied):
        _third(
            plan,
            second.model_copy(update={"history": history}),
            third.model_copy(update={"history": history}),
        )


def test_no_live_or_unreconciled_predecessor_even_with_equal_histories() -> None:
    plan = _plan()
    draw = _charge()
    unused = draw.model_copy(
        update={
            "claimed": False,
            "registered": False,
            "delivered": False,
            "http": 0,
            "bytes": 0,
            "closed_stage": False,
            "igdb_reconciled": False,
        }
    )
    for broken in (
        draw.model_copy(update={"delivered": False}),
        draw.model_copy(update={"igdb_reconciled": False}),
        draw.model_copy(update={"expires": _row(plan).recorded}),
        draw.model_copy(update={"bytes": 0}),
        unused,
    ):
        history = (*plan.amendment.previous.history, broken)
        prior = _cycle(plan, 2).model_copy(update={"stopped": True, "history": history})
        current = _cycle(plan, 3).model_copy(update={"history": history})
        with pytest.raises(Denied):
            _third(plan, prior, current)
    expired = unused.model_copy(update={"expires": _LATER})
    stopped = _cycle(plan, 2, expired).model_copy(update={"stopped": True})
    assert _third(plan, stopped, _cycle(plan, 3, expired)) == plan.amendment.remainder()
    # The scope cannot claim an earlier start merely because time passed
    # between the proposed start and the independent preflight.
    with pytest.raises(Denied):
        plan.before_enrol(
            _row(plan),
            stopped,
            _THIRD,
            _LATER + _TICK,
            cycle=3,
            starts=_LATER - _TICK,
            deadline=_LATER + timedelta(minutes=1),
            previous_approval=_SECOND,
        )


def test_history_must_fit_in_the_proposed_deadline_before_submitting() -> None:
    plan = _plan()
    draw = _charge()
    previous = _cycle(plan, 2, draw).model_copy(update={"stopped": True})
    row = _row(plan)
    for broken in (
        previous.model_copy(update={"withdrawn": True}),
        previous.model_copy(update={"stopped": False}),
        previous.model_copy(update={"approval": _THIRD}),
        previous.model_copy(update={"supplement": digest("unrelated")}),
    ):
        with pytest.raises(Denied):
            plan.before_enrol(
                row,
                broken,
                _THIRD,
                _LATER,
                cycle=3,
                starts=_LATER,
                deadline=draw.expires,
                previous_approval=_SECOND,
            )
    with pytest.raises(Denied):
        plan.before_enrol(
            row,
            previous,
            _THIRD,
            _LATER,
            cycle=3,
            starts=_LATER,
            deadline=draw.expires - _TICK,
            previous_approval=_SECOND,
        )
    balance = plan.before_enrol(
        row,
        previous,
        _THIRD,
        _LATER,
        cycle=3,
        starts=_LATER,
        deadline=draw.expires,
        previous_approval=_SECOND,
    )
    assert balance == _third(plan, previous, _cycle(plan, 3, draw))
