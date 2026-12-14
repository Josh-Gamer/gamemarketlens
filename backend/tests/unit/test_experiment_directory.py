"""Directory sources may change only before approval, never during execution."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import experiment_directory as index
from game_market_intel.services.experiment_capabilities import Plan

if TYPE_CHECKING:
    from test_experiment_capabilities import START, declare
else:
    from tests.unit.test_experiment_capabilities import START, declare

NOW = START + timedelta(seconds=3)


def sample(
    route: index.Origin = "project",
) -> tuple[Plan, index.Rules, index.Directory, index.Screening]:
    plan = declare("steam-originals-v1")
    common = (digest("loop"), digest("audience"), digest("economics"))
    rules = index.Rules(
        version="comparison-index-v1",
        plan=plan.key,
        origin=route,
        method=digest(["authorized method", route]),
        permission=digest(["restricted discovery", route]),
        criteria=digest("reviewed dimensions and evidence version"),
        cutoff=START - timedelta(days=1),
        target_features=common,
        opens=START,
        until=plan.closes,
    )
    entries = tuple(
        index.Entry(steam=i, name=f"Island {i}", provenance=digest([route, i]))
        for i in range(71, 80)
    )
    directory = index.Directory(rules=rules.key, captured=START, entries=entries[::-1])
    review = index.Screening(
        directory=directory.key,
        cutoff=rules.cutoff,
        reviewed=START + timedelta(seconds=1),
        assessments=tuple(
            index.Assessment(
                steam=row.steam,
                evidence=digest(["fact review", row.steam]),
                permitted=row.steam != 76,
                windows_main=row.steam != 77,
                conflict=row.steam == 78,
                features=common[:count],
                as_of=rules.cutoff if row.steam != 79 else START,
                expires=plan.closes,
            )
            for row, count in zip(entries, (1, 2, 3, 2, 0, 3, 3, 3, 3), strict=True)
        ),
    )
    return plan, rules, directory, review


def choose(
    plan: Plan, rules: index.Rules, row: index.Directory, review: index.Screening
) -> tuple[index.Decision, ...]:
    return index.screen(
        plan,
        rules,
        row,
        review,
        approved=rules.key,
        current=rules.key,
        reviewed=review.key,
        at=NOW,
    )


@pytest.mark.parametrize(
    "route", ("project", "approved-index", "offline", "store-related")
)
def test_same_predeclared_screen_and_no_implicit_fallback(route: index.Origin) -> None:
    plan, rules, row, review = sample(route)
    data = index.Directory.model_validate_json(row.model_dump_json())
    assert "Island" not in repr(data)
    picks = choose(plan, rules, data, review)
    assert [(x.steam, x.reason) for x in picks] == [
        (73, "keep"),
        (72, "keep"),
        (74, "keep"),
        (71, "limit"),
        (75, "unrelated"),
        (76, "permission"),
        (77, "identity"),
        (78, "identity"),
        (79, "timing"),
    ]
    other = sample("offline" if route == "project" else "project")[1]
    with pytest.raises(PermissionError):
        choose(plan, other, data, review)
    with pytest.raises(PermissionError):
        data.check(plan, rules, approved=rules.key, current=other.key, at=NOW)
    with pytest.raises(PermissionError):
        data.check(plan, rules, approved=rules.key, current=rules.key, at=rules.until)
    with pytest.raises(ValueError):
        choose(declare("steam-originals-v1", steam=5555), rules, data, review)


def test_reject_title_conflicts_extra_fields_and_mixed_reviews() -> None:
    plan, rules, row, review = sample()
    first, second, *tail = row.entries
    for change in (
        {"steam": plan.target.steam},
        {"steam": second.steam},
        {"name": second.name.upper()},
        {"name": plan.target.title},
        {"name": "row\nheading"},
        {"provenance": "0" * 64},
    ):
        entries = (first.model_copy(update=change), second, *tail)
        with pytest.raises(ValueError):
            row.model_copy(update={"entries": entries}).check(
                plan, rules, approved=rules.key, current=rules.key, at=NOW
            )
    with pytest.raises(ValueError):
        index.Entry.model_validate(dict(first.model_dump(), extra="unexpected"))
    with pytest.raises(ValueError):
        index.Directory(rules=rules.key, captured=START, entries=(*row.entries, *tail))
    items = review.assessments
    for delta in (
        {"assessments": items[:-1]},
        {"assessments": (items[1], *items[1:])},
        {"directory": digest("other receipt")},
        {"cutoff": START},
        {"assessments": tuple(a.model_copy(update={"features": ()}) for a in items)},
    ):
        with pytest.raises(ValueError):
            choose(plan, rules, row, review.model_copy(update=delta))
    with pytest.raises(ValueError):
        changed = row.model_copy(update={"entries": row.entries[::-1]})
        choose(plan, rules, changed, review)


def test_expiry_does_not_promote_another_candidate() -> None:
    plan, rules, row, review = sample()
    items = list(review.assessments)
    items[2] = items[2].model_copy(update={"expires": NOW})
    review = review.model_copy(update={"assessments": tuple(items)})
    with pytest.raises(PermissionError):
        choose(plan, rules, row, review)
