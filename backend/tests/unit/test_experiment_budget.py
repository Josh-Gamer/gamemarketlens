"""Synthetic serial budgets, unrelated use and authorization boundaries."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_budget import (
    Budget,
    DailyCeiling,
)
from tools.verification.experiment_admission_probe import registration

NOW = datetime(2026, 11, 25, 23, 59, tzinfo=UTC)


def test_scoped_daily_limit_is_not_a_batch_allowance_or_an_entitlement() -> None:
    reg = registration(NOW)
    item = reg.budget
    assert item.daily
    sample = reg.targets[0].sample
    due = charges()[0]
    item.bind(reg.order, expected=item.key)
    standard = Budget.quoted(reg.order, daily=None)
    assert standard.key != item.key
    with pytest.raises(ValueError):
        standard.check(
            (), sample=sample, slot=1, ordinary=due - 1, day_used=0, authorized_day=None
        )
    standard.check(
        (), sample=sample, slot=1, ordinary=due, day_used=0, authorized_day=None
    )
    for missing in (None, "e" * 64):
        with pytest.raises(ValueError):
            item.check(
                (),
                sample=sample,
                slot=1,
                ordinary=due * 2,
                day_used=0,
                authorized_day=missing,
            )
    for cap in (due + 109, due + 709):
        revised = item.model_copy(
            update={
                "daily": DailyCeiling(
                    version="controlled-day-v1", nano=cap, receipt="c" * 64
                )
            }
        )
        assert revised.key != item.key
        revised.bind(reg.order, expected=revised.key)
        with pytest.raises(ValueError):
            revised.bind(reg.order, expected=item.key)
        revised.check(
            (),
            sample=sample,
            slot=1,
            day_used=cap - due,
            ordinary=1,
            authorized_day="c" * 64,
        )
        with pytest.raises(ValueError):
            revised.check(
                (),
                sample=sample,
                slot=1,
                day_used=cap - due + 1,
                ordinary=cap * 2,
                authorized_day="c" * 64,
            )


@pytest.mark.parametrize(
    "field",
    [
        "owner",
        "study",
        "scope",
        "approval",
        "research",
        "review",
        "items",
        "phases",
        "total",
    ],
)
def test_no_account_transfer_or_quote_increase(field: str) -> None:
    reg = registration(NOW)
    budget = reg.budget
    value = getattr(budget, field)
    changed = (
        uuid4()
        if field in ("owner", "study")
        else "e" * 64
        if isinstance(value, str)
        else (value[0] + 1, *value[1:])
        if isinstance(value, tuple)
        else value + 1
    )
    altered = budget.model_copy(update={field: changed})
    with pytest.raises(ValueError):
        altered.bind(reg.order, expected=altered.key)


@pytest.mark.parametrize(
    ("field", "slot"),
    [
        ("total", 2),
        ("research", 2),
        ("review", 25),
        ("phases", 2),
        ("phases", 25),
        ("items", 2),
    ],
)
def test_new_day_does_not_restore_any_spent_ceiling(field: str, slot: int) -> None:
    reg = registration(NOW)
    sample = reg.targets[0].sample
    earlier = 1234
    now = charges()[slot - 1]
    cap = now + earlier - 1
    amounts = list(getattr(reg.budget, field)) if field in ("phases", "items") else []
    if field == "items":
        amounts[slot - 1] = now - 1
    elif field == "phases":
        amounts[0 if slot <= 23 else 5] = cap
    change = {field: tuple(amounts) if amounts else cap}
    if field in ("research", "review"):
        change["total"] = reg.budget.total - getattr(reg.budget, field) + cap
    tight = reg.budget.model_copy(update=change)
    tight.bind(reg.order, expected=tight.key)
    # The previous receipt stays in the study even when the UTC day starts empty.
    assert tight.daily
    prior = ((sample, slot - 1, earlier),)
    with pytest.raises(ValueError, match="ceiling exceeded"):
        tight.check(
            prior,
            sample=sample,
            slot=slot,
            day_used=0,
            ordinary=1,
            authorized_day=tight.daily.receipt,
        )
    if field != "items":
        tight.check(
            ((sample, slot - 1, earlier - 1),),
            sample=sample,
            slot=slot,
            day_used=0,
            ordinary=1,
            authorized_day=tight.daily.receipt,
        )


def test_unused_sibling_phase_cannot_raise_limit_or_reissue_position() -> None:
    reg = registration(NOW)
    first, second = (t.sample for t in reg.targets)
    ceiling = charges()[1]
    budget = reg.budget.model_copy(update={"phases": (ceiling, *reg.budget.phases[1:])})
    budget.bind(reg.order, expected=budget.key)
    assert budget.daily
    prior = ((first, 1, 1),)
    budget.check(
        prior,
        sample=second,
        slot=2,
        day_used=1,
        ordinary=1,
        authorized_day=budget.daily.receipt,
    )
    for subject, index in ((first, 1), (first, 2), (uuid4(), 2)):
        with pytest.raises(ValueError):
            budget.check(
                prior,
                sample=subject,
                slot=index,
                day_used=1,
                ordinary=1,
                authorized_day=budget.daily.receipt,
            )
