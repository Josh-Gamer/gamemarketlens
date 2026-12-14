"""Capacity inference has no power to approve, dispatch or resolve an incident."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import experiment_slot_evidence as slots
from game_market_intel.services.experiment_authentication import Journal

if TYPE_CHECKING:
    from test_experiment_authentication import empty, mandate, simulate
    from test_experiment_availability import END, NOW, register
else:
    from tests.unit.test_experiment_authentication import empty, mandate, simulate
    from tests.unit.test_experiment_availability import END, NOW, register


def incident() -> Journal:
    review = register()
    return simulate(
        empty(), mandate(1, review), review, "reserved", "issuing", "unknown"
    )


def proof() -> slots.Interval:
    book = incident()
    return slots.Interval(
        application=book.application,
        journal=book.key,
        deployment_set=digest("current and prior versions"),
        coverage=(
            "lookup",
            "identity",
            "profile",
            "image",
            "ordinary",
            "discovery",
            "reference",
            "study",
        ),
        fence=digest("exclusive fence"),
        audit=digest("independent global coverage"),
        executor=digest("operator"),
        reviewer=digest("reviewer"),
        since=NOW + timedelta(seconds=1),
        through=NOW + timedelta(seconds=5),
        until=END,
        upper_at_cut=None,
        later_issues=0,
        in_flight=0,
        reservations=0,
        dependents=0,
        release=slots.Release(
            application=book.application,
            operation=digest("separate observed operation"),
            issued=NOW,
            verified_active=NOW + timedelta(seconds=2),
            cleared=NOW + timedelta(seconds=3),
            validated=digest("actual activation"),
            confirmed=digest("completed revocation"),
            independently_matched=digest("same grant"),
        ),
    )


def measure(
    record: slots.Interval,
    *,
    pin: str | None = None,
    journal: Journal | None = None,
) -> slots.Estimate:
    return slots.estimate(
        record,
        journal or incident(),
        current=pin or record.key,
        deployments=digest("current and prior versions"),
        exclusive=digest("exclusive fence"),
        at=NOW + timedelta(seconds=6),
        ceiling=25,
    )


def test_a_single_verified_release_is_sufficient_for_headroom_only() -> None:
    book = incident()
    row = proof()
    result = measure(row, journal=book)
    assert result.maximum_occupied == 24
    assert result.minimum_free == 1 and result.blockers == ()
    assert book.events[-1].phase == "unknown"
    # Even correct headroom cannot authorize a shared application by itself.
    review = register()
    with pytest.raises(PermissionError):
        simulate(book, mandate(2, review), review, "reserved")
    full = row.model_copy(update={"upper_at_cut": 24, "release": None})
    assert measure(full) == result
    assert measure(full.model_copy(update={"upper_at_cut": 25})).minimum_free == 0
    unresolved = measure(full.model_copy(update={"upper_at_cut": None}))
    assert unresolved.minimum_free is None and unresolved.blockers
    with pytest.raises(ValueError):
        measure(full.model_copy(update={"upper_at_cut": 0}))


@pytest.mark.parametrize(
    "field", ("later_issues", "reservations", "in_flight", "dependents")
)
def test_omitted_or_competing_interest_cannot_clear_a_fence(field: str) -> None:
    row = proof()
    missing = measure(row.model_copy(update={field: None}))
    assert missing.minimum_free is None and missing.blockers == ("coverage",)
    updated = row.model_copy(update={field: 1})
    assert measure(updated).blockers
    with pytest.raises(ValueError):
        measure(updated, pin=row.key)


def test_early_wrong_or_implicit_release_is_not_usable() -> None:
    row = proof()
    release = row.release
    assert release
    assert measure(row.model_copy(update={"coverage": row.coverage[1:]})).blockers
    for edit in (
        {"verified_active": NOW},
        {"issued": row.through},
        {"cleared": END},
        {"confirmed": release.validated},
        {"independently_matched": "0" * 64},
        {"application": digest("foreign")},
        {"operation": incident().events[-1].operation},
    ):
        with pytest.raises(ValueError):
            measure(row.model_copy(update={"release": release.model_copy(update=edit)}))
    for changed in (
        {"audit": "0" * 64},
        {"fence": digest("other operation")},
        {"deployment_set": digest("prior versions missing")},
        {"reviewer": row.executor},
        {"until": row.through},
    ):
        with pytest.raises(ValueError):
            measure(row.model_copy(update=changed))
    with pytest.raises(ValueError):
        measure(row, journal=empty())
