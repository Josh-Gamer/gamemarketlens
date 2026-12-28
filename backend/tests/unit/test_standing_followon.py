"""Synthetic time-only continuation through the real interval and debit models."""

from dataclasses import replace
from datetime import datetime, timedelta

import pytest
from test_standing_extension import _SECOND, _THIRD, _TICK, _charge, _cycle, _plan, _row

from game_market_intel.storage.postgresql.standing_history import Interval
from tools.database_diagnostics import Denied
from tools.database_plan import digest
from tools.standing_followon import Balance, FollowOn, FollowOnRecord

_SPAN = timedelta(days=14)
_HOUR = timedelta(hours=1)


def _decision(*, old_second: bool = False) -> FollowOn:
    old = _plan()
    limit = old.until_at + _SPAN
    # The old review remains intact. This fixture treats its ceiling as
    # specific to SC157. An independent earlier limit is exercised below.
    previous = old.amendment.previous
    if old_second:
        previous = _cycle(old, 2, _charge()).model_copy(update={"stopped": True})
    return FollowOn(
        old,
        _row(old),
        previous,
        old.until_at - _HOUR,
        limit,
        limit,
        digest("new decision"),
        digest("new safety"),
        digest("new compatibility review"),
    )


def _record(plan: FollowOn) -> FollowOnRecord:
    return FollowOnRecord(
        original=plan.amendment.original,
        evidence=plan.evidence,
        approved=plan.approved,
        until_at=plan.until_at,
        recorded=plan.approved + _TICK,
        singleton=True,
        predecessor=plan.renewal.evidence,
        previous_until=plan.renewal.until_at,
        decision=plan.amendment.decision,
        ceiling=plan.ceiling,
        first_cycle=plan.previous.cycle + 1,
        previous_approval=plan.previous.approval,
    )


def _opening(plan: FollowOn, previous: Interval, deadline: datetime) -> Interval:
    return _cycle(plan.extension, previous.cycle + 1).model_copy(
        update={
            "deadline": deadline,
            "ends": plan.until_at,
            "history": previous.history,
        }
    )


def _confirm(
    plan: FollowOn,
    previous: Interval,
    current: Interval,
    starts: datetime,
    now: datetime,
) -> Balance:
    return plan.confirm(
        _record(plan),
        previous,
        current,
        _SECOND if previous.cycle == 1 else _THIRD,
        now,
        cycle=previous.cycle + 1,
        starts=starts,
        deadline=current.deadline,
        previous_approval=previous.approval,
    )


@pytest.mark.parametrize("delta", [-_TICK, timedelta(0), _TICK])
def test_old_cutoff_only_applies_to_the_old_authority(delta: timedelta) -> None:
    plan = _decision()
    row = _record(plan)
    old = plan.extension
    cut = old.until_at + delta
    old.readback(plan.renewal, old.until_at - _TICK)
    with pytest.raises(Denied):
        old.readback(plan.renewal, old.until_at)
    with pytest.raises(Denied):
        old.readback(row, plan.approved)
    with pytest.raises(Denied):
        plan.readback(plan.renewal, cut)
    plan.before_install(plan.evidence, plan.previous, row.recorded)
    opened = _opening(plan, plan.previous, cut + _HOUR)
    assert _confirm(plan, plan.previous, opened, cut, cut) == (
        (83, 42_151_936),
        (21, 5_819_392),
    )
    with pytest.raises(Denied):
        _confirm(plan, plan.previous, opened, row.recorded - _TICK, cut)


@pytest.mark.parametrize("old_second", [True, False])
def test_third_keeps_the_stopped_second_under_its_original_limits(
    old_second: bool,
) -> None:
    plan = _decision(old_second=old_second)
    start = plan.extension.until_at + _HOUR
    second = plan.previous
    if old_second:
        assert second.ends < start and second.deadline < plan.approved
    else:
        live = _opening(plan, plan.previous, start + _HOUR)
        _confirm(plan, plan.previous, live, start, start)
        draw = _charge().model_copy(update={"expires": start + timedelta(minutes=5)})
        second = live.model_copy(
            update={"stopped": True, "history": (*live.history, draw)}
        )
        start += _HOUR
    before = second.commitment
    opening = _opening(plan, second, start + _HOUR)
    # Repeat only the independent readback verification on restart.
    for now in (start, start + _TICK):
        assert _confirm(plan, second, opening, start, now) == (
            (79, 41_610_240),
            (21, 5_819_392),
        )
    assert second.commitment == before
    wrong_end = plan.until_at if old_second else plan.extension.until_at
    for bad in (
        second.model_copy(update={"ends": wrong_end}),
        second.model_copy(update={"withdrawn": True}),
        second.model_copy(update={"stopped": False}),
        second.model_copy(update={"supplement": digest("foreign")}),
        second.model_copy(update={"history": second.history[1:]}),
    ):
        with pytest.raises(Denied):
            _confirm(plan, bad, opening, start, start)
    with pytest.raises(Denied):
        plan.before_enrol(
            _record(plan),
            second,
            _THIRD,
            start,
            cycle=3,
            starts=start,
            deadline=opening.deadline,
            previous_approval=digest("wrong previous approval"),
        )


@pytest.mark.parametrize("early", [False, True])
def test_earliest_deadline_is_exclusive_and_never_restarts(early: bool) -> None:
    plan = _decision()
    limit = plan.until_at - _HOUR if early else plan.until_at
    plan = replace(plan, ceiling=limit)
    first = plan.previous
    start = limit - 3 * _HOUR
    opening = _opening(plan, first, limit)
    _confirm(plan, first, opening, start, limit - _TICK)
    for now in (limit, limit + _TICK):
        with pytest.raises(Denied):
            _confirm(plan, first, opening, start, now)
    with pytest.raises(Denied):
        _confirm(plan, first, opening, start - _TICK, start)
    with pytest.raises(Denied):
        late = _opening(plan, first, limit + _TICK)
        _confirm(plan, first, late, start + _TICK, start + _TICK)


def test_stopped_new_second_cannot_exceed_an_independent_earlier_limit() -> None:
    original = _decision()
    old = original.extension
    plan = replace(original, ceiling=old.ceiling)
    start = old.until_at - timedelta(minutes=20)
    second = _opening(plan, plan.previous, plan.ceiling)
    _confirm(plan, plan.previous, second, start, start)
    stopped = second.model_copy(update={"stopped": True})
    third = _opening(plan, stopped, plan.ceiling)
    now = start + timedelta(minutes=10)
    _confirm(plan, stopped, third, now, now)
    wrong = stopped.model_copy(update={"deadline": plan.ceiling + _TICK})
    assert wrong.deadline < wrong.ends
    with pytest.raises(Denied):
        _confirm(plan, wrong, third, now, now)
    assert plan.renewal == original.renewal and old.evidence == plan.renewal.evidence
    with pytest.raises(Denied):
        plan.readback(_record(plan), plan.ceiling)


def test_approval_must_be_live_and_installation_cannot_shift_the_end() -> None:
    plan = _decision()
    assert plan.extension.evidence == plan.renewal.evidence
    old = plan.extension
    late = old.until_at + _HOUR
    row = replace(_record(plan), recorded=late)
    plan.readback(row, late)
    with pytest.raises(Denied):
        plan.readback(row, late - _TICK)
    for bad in (
        replace(plan, approved=old.until_at),
        replace(plan, approved=plan.renewal.recorded - _TICK),
        replace(plan, until_at=plan.until_at - _TICK),
        replace(plan, until_at=plan.until_at + _TICK),
        replace(plan, approved=plan.approved.replace(tzinfo=None)),
        replace(plan, authority=old.authority),
    ):
        with pytest.raises(Denied):
            bad.check(bad.evidence, late)
    for broken in (
        replace(row, original=digest("different scope")),
        replace(row, evidence=digest("different decision")),
        replace(row, singleton=False),
        replace(row, predecessor=digest("different renewal")),
        replace(row, previous_until=old.until_at + _TICK),
        replace(row, decision=digest("different authority")),
        replace(row, ceiling=plan.ceiling + _TICK),
        replace(row, previous_approval=_SECOND),
        replace(row, first_cycle=3),
        replace(row, approved=plan.approved + _TICK),
        replace(row, until_at=plan.until_at + _TICK),
        replace(row, recorded=plan.approved - _TICK),
    ):
        with pytest.raises(Denied):
            plan.readback(broken, late)


def test_old_second_cannot_be_erased_or_reopened() -> None:
    plan = _decision(old_second=True)
    first = plan.amendment.previous
    at = plan.until_at - _HOUR
    with pytest.raises(Denied):
        plan.readback(replace(_record(plan), previous_approval=None), at)
    with pytest.raises(Denied):
        plan.before_install(plan.evidence, first, at)
    with pytest.raises(Denied):
        _confirm(plan, first, _opening(plan, first, plan.until_at), at, at)
    second = plan.previous
    replaced = second.history[-1].model_copy(update={"delivered": False})
    broken = second.model_copy(update={"history": (*first.history, replaced)})
    bad = replace(plan, previous=broken)
    with pytest.raises(Denied):
        bad.check(bad.evidence, at)
    third = _opening(plan, second, plan.until_at)
    for change in (
        {"withdrawn": True},
        {"stopped": True},
        {"history": first.history},
        {"ends": second.ends},
        {"approval": _SECOND},
        {"supplement": digest("foreign")},
    ):
        with pytest.raises(Denied):
            _confirm(plan, second, third.model_copy(update=change), at, at)
    with pytest.raises(Denied):
        plan.before_enrol(
            _record(plan),
            third.model_copy(update={"stopped": True}),
            digest("fourth"),
            at,
            cycle=4,
            starts=at,
            deadline=plan.until_at,
            previous_approval=_THIRD,
        )
