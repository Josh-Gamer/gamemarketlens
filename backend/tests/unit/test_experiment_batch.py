"""Offline checks of separate ceilings, source calls and remaining balances."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    Availability,
    Batch,
    Provider,
    Selection,
    charges,
    quote_key,
    source_limits,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    Rules,
    pricing,
)
from game_market_intel.research_reports.quality_pair.experiment_protocol import MAXIMUM

NOW = datetime(2026, 9, 24, 6, tzinfo=UTC)


def pair() -> Batch:
    rules = Rules(
        version="paired-assessment-v1",
        study=uuid4(),
        control="a" * 40,
        candidate="b" * 40,
        control_config=digest("control"),
        candidate_config=digest("candidate"),
        review_protocol=digest("blind"),
        quote=pricing(),
        max_seconds=10800,
        max_per_sample=MAXIMUM,
    )
    selections = tuple(
        Selection(
            sample=uuid4(),
            scope=digest([i, "scope"]),
            igdb=i,
            steam=10 + i,
            evidence_rights=digest([i, "license"]),
            unseen=digest([i, "preflight"]),
        )
        for i in (1, 2)
    )
    n = len(selections)
    return Batch(
        version="new-control-v1",
        owner=uuid4(),
        approval=digest("approved"),
        rules=rules,
        quote=quote_key(),
        selections=selections,
        opens=NOW,
        closes=NOW + timedelta(hours=9),
        research_nano=n * sum(charges()[:23]),
        review_nano=n * sum(charges()[23:]),
        total_nano=n * sum(charges()),
    )


def capacity() -> dict[Provider, Availability]:
    return {
        name: Availability(
            requests=2 * len(calls),
            response_bytes=2 * sum(calls),
            no_overage=True,
            unresolved=False,
        )
        for name, calls in source_limits().items()
    }


def test_shared_upstream_once_and_fixed_optional_slots() -> None:
    plan = pair()
    assert Batch.model_validate_json(plan.model_dump_json()).key == plan.key
    slots = charges()
    assert (
        len(slots) == 41
        and sum(slots[:3]) == 711468000
        and sum(slots[3:7]) == 1001872000
    )
    assert sum(slots[7:23]) == MAXIMUM
    assert sum(slots[23:]) == 18 * 255076000
    assert sum(slots) == 10249220000
    assert {k: (v.requests, v.response_bytes) for k, v in capacity().items()} == {
        "igdb": (64, 8667136),
        "steam": (10, 6291456),
        "itad": (8, 3014656),
    }
    # An unused repair cannot fund a different category.
    with pytest.raises(ValueError, match="coverage"):
        plan.model_copy(
            update={
                "research_nano": plan.research_nano - 1,
                "review_nano": plan.review_nano + 1,
            }
        ).validate_caps()
    one, two = plan.selections
    for field in ("sample", "igdb", "steam", "scope"):
        same = two.model_copy(update={field: getattr(one, field)})
        with pytest.raises(ValueError, match="Repeated"):
            plan.model_copy(update={"selections": (one, same)}).validate_caps()


def test_three_balances_are_never_added_or_rounded() -> None:
    plan = pair()
    n = plan.total_nano
    plan.preflight(
        expected=plan.key,
        owner=plan.owner,
        at=NOW,
        sources=capacity(),
        account_nano=n,
        site_nano=n,
        day_nano=n,
    )
    for account, site, day in (
        (n - 1, n, n),
        (n, n - 1, n),
        (n, n, n - 1),
        (True, n, n),
    ):
        with pytest.raises(ValueError, match="coverage"):
            plan.preflight(
                expected=plan.key,
                owner=plan.owner,
                at=NOW,
                sources=capacity(),
                account_nano=account,
                site_nano=site,
                day_nano=day,
            )
    for stamp, who, key in (
        (NOW, uuid4(), plan.key),
        (plan.closes, plan.owner, plan.key),
        (NOW - timedelta(seconds=1), plan.owner, plan.key),
        (NOW, plan.owner, digest("other")),
    ):
        with pytest.raises(ValueError, match="coverage"):
            plan.preflight(
                expected=key,
                owner=who,
                at=stamp,
                sources=capacity(),
                account_nano=n,
                site_nano=n,
                day_nano=n,
            )


def test_every_requested_source_must_be_covered() -> None:
    plan = pair()
    n = plan.total_nano
    for provider, limit in capacity().items():
        for change in (
            {"requests": limit.requests - 1},
            {"response_bytes": limit.response_bytes - 1},
            {"unresolved": True},
            {"no_overage": False},
            {},
        ):
            left = capacity()
            if change:
                left[provider] = limit.model_copy(update=change)
            else:
                del left[provider]
            with pytest.raises(ValueError, match="capacity|coverage"):
                plan.preflight(
                    expected=plan.key,
                    owner=plan.owner,
                    at=NOW,
                    sources=left,
                    account_nano=n,
                    site_nano=n,
                    day_nano=n,
                )
