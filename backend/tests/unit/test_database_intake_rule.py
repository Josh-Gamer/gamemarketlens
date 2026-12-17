"""Reconcile the prior four draws with the amendment and first new read."""

from dataclasses import replace
from uuid import uuid4

import pytest
from test_standing_intake import NOW, original, read

from tools.database_diagnostics import Denied
from tools.database_intake_rule import Amendment
from tools.database_plan import digest


def decision() -> Amendment:
    old = read(1, False, *original()).model_copy(update={"stopped": True})
    return Amendment(
        uuid4(),
        uuid4(),
        digest("app"),
        digest("first"),
        digest("same chain"),
        digest("prior risk"),
        digest("other risk"),
        digest("authorization"),
        digest("safety"),
        digest("compatibility"),
        old,
    )


def test_separate_unused_recovery_and_earlier_draws() -> None:
    plan = decision()
    plan.check(plan.pin, NOW)
    assert plan.previous.reserved == (22, 5836800)
    assert plan.remainder() == ((83, 42151936), (21, 5819392))
    changed = digest("changed")
    for broken in (
        replace(plan, application=changed),
        replace(plan, original=changed),
        replace(plan, decision=changed),
        replace(plan, study=changed),
        replace(plan, gap=changed),
        replace(plan, authority=changed),
        replace(plan, registration=uuid4()),
        replace(plan, owner=uuid4()),
        replace(plan, previous=plan.previous.model_copy(update={"history": ()})),
    ):
        with pytest.raises(Denied):
            broken.check(plan.pin, NOW)


def test_reject_even_if_resigned() -> None:
    plan = decision()
    with pytest.raises(Denied):
        plan.check(plan.pin, plan.previous.ends)
    for invalid in (
        replace(plan, security=plan.compatibility),
        replace(plan, study=plan.gap),
        replace(plan, previous=read(1, False).model_copy(update={"stopped": True})),
        replace(plan, owner=plan.registration),
        replace(
            plan,
            previous=read(1, False, *original()[:3]).model_copy(
                update={"stopped": True}
            ),
        ),
    ):
        with pytest.raises(Denied):
            invalid.check(invalid.pin, NOW)
    rows = original()
    for key, state in (
        ("withdrawn", True),
        ("stopped", False),
        ("cycle", 2),
        ("history", (*rows[:-1], rows[-1].model_copy(update={"closed_stage": False}))),
    ):
        changed = replace(plan, previous=plan.previous.model_copy(update={key: state}))
        with pytest.raises(Denied):
            changed.check(changed.pin, NOW)


def test_independent_read_before_first_new_task() -> None:
    plan = decision()
    approval = digest("current")
    second = read(2, True, *original()).model_copy(
        update={"approval": approval, "supplement": plan.pin}
    )
    plan.confirm(second, approval, NOW)
    with pytest.raises(Denied):
        plan.confirm(second, approval, second.deadline)
    for key, state in (
        ("withdrawn", True),
        ("stopped", True),
        ("cycle", 3),
        ("history", ()),
        ("supplement", digest("unrelated")),
        ("approval", digest("unreviewed")),
    ):
        with pytest.raises(Denied):
            plan.confirm(second.model_copy(update={key: state}), approval, NOW)
