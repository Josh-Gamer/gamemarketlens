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


@pytest.mark.parametrize("separate_release", (False, True))
def test_later_issues_cannot_mask_omitted_pre_cut_risk(
    separate_release: bool,
) -> None:
    row = proof()
    # One historical unknown, an optional distinct live grant, and 24
    # subsequent issues. Neither the later issues nor the distinct release
    # may pay for the omitted historical risk.
    incomplete = row.model_copy(
        update={
            "upper_at_cut": int(separate_release),
            "later_issues": 24,
            "release": row.release if separate_release else None,
        }
    )
    with pytest.raises(ValueError):
        measure(incomplete)
    complete = incomplete.model_copy(update={"upper_at_cut": 1 + int(separate_release)})
    assert measure(complete).blockers == ("no-spare-slot",)
    one_less = complete.model_copy(update={"later_issues": 23})
    assert measure(one_less).minimum_free == 1


def test_original_issue_time_owns_a_late_unknown_at_the_cut() -> None:
    row = proof()
    prior = incident()
    sent = prior.events[1].model_copy(update={"at": row.since})
    tail = prior.events[-1].model_copy(update={"at": row.through})
    book = Journal(application=prior.application, events=(prior.events[0], sent, tail))
    missing = row.model_copy(
        update={
            "journal": book.key,
            "upper_at_cut": 0,
            "later_issues": 24,
            "release": None,
        }
    )
    with pytest.raises(ValueError):
        measure(missing, journal=book)
    later = sent.model_copy(update={"at": row.since + timedelta(seconds=1)})
    following = Journal(
        application=prior.application, events=(prior.events[0], later, tail)
    )
    fresh = missing.model_copy(update={"journal": following.key})
    assert measure(fresh, journal=following).minimum_free == 1


def test_one_matched_operation_is_counted_and_released_once() -> None:
    row = proof()
    assert row.release
    review = register()
    ticket = mandate(3, review)
    progress = simulate(
        empty(), ticket, review, "reserved", "issuing", "granted", "cleanup"
    )
    sent = simulate(progress, ticket, review, "revoking", at=row.release.cleared)
    book = simulate(sent, ticket, review, "closed", at=row.through)
    release = row.release.model_copy(update={"operation": ticket.binding.operation})
    matched = row.model_copy(
        update={"journal": book.key, "release": release, "upper_at_cut": 1}
    )
    result = measure(matched, journal=book)
    assert result.maximum_occupied == 0 and result.minimum_free == 25
    pending = matched.model_copy(update={"journal": progress.key})
    with pytest.raises(ValueError):
        measure(pending, journal=progress)
    too_early = release.model_copy(update={"issued": NOW - timedelta(seconds=1)})
    with pytest.raises(ValueError):
        measure(matched.model_copy(update={"release": too_early}), journal=book)
    late = simulate(progress, ticket, review, "revoking", "closed", at=row.through)
    with pytest.raises(ValueError):
        measure(matched.model_copy(update={"journal": late.key}), journal=late)
    wrong = release.model_copy(update={"confirmed": progress.events[1].receipt})
    with pytest.raises(ValueError):
        measure(matched.model_copy(update={"release": wrong}), journal=book)
    early = simulate(progress, ticket, review, "revoking", "closed")
    with pytest.raises(ValueError):
        measure(matched.model_copy(update={"journal": early.key}), journal=early)


def test_supplied_ceiling_and_foreign_receipt_cannot_create_capacity() -> None:
    row = proof()
    assert row.release
    borrowed = row.release.model_copy(
        update={"confirmed": incident().events[-1].receipt}
    )
    with pytest.raises(ValueError):
        measure(row.model_copy(update={"release": borrowed}))
    with pytest.raises(ValueError):
        slots.estimate(
            row,
            incident(),
            current=row.key,
            deployments=row.deployment_set,
            exclusive=row.fence,
            at=row.through,
            ceiling=26,
        )


def test_a_cancelled_reservation_cannot_be_a_released_grant() -> None:
    """Confirm that the candidate had an actual grant."""
    row = proof()
    review = register()
    book = simulate(empty(), mandate(2, review), review, "reserved", "cancelled")
    assert row.release
    invalid = row.release.model_copy(update={"operation": book.events[0].operation})
    conflict = row.model_copy(update={"journal": book.key, "release": invalid})
    with pytest.raises(ValueError):
        measure(conflict, journal=book)


def test_early_wrong_or_implicit_release_is_not_usable() -> None:
    """Old receipts and receipts borrowed from the incident cannot free a slot."""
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
