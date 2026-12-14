"""Consequence estimates cannot turn an application incident into a permit."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import experiment_quiescence as cuts
from game_market_intel.services.experiment_authentication import Journal
from game_market_intel.services.experiment_slot_evidence import Interval

if TYPE_CHECKING:
    from test_experiment_authentication import PATH, empty, mandate, simulate
    from test_experiment_availability import END, NOW, register
    from test_experiment_slot_evidence import incident, proof
else:
    from tests.unit.test_experiment_authentication import PATH, empty, mandate, simulate
    from tests.unit.test_experiment_availability import END, NOW, register
    from tests.unit.test_experiment_slot_evidence import incident, proof

AFTER = NOW + timedelta(seconds=3)


def fleet() -> cuts.Population:
    return cuts.Population(
        application=empty().application,
        inventory=digest("independent discovery including retiring instances"),
        members=(
            cuts.Consumer(
                environment=digest("isolated"),
                deployment=digest("prior"),
                worker=digest("web"),
                features=("lookup", "identity", "profile", "image"),
            ),
            cuts.Consumer(
                environment=digest("isolated"),
                deployment=digest("new"),
                worker=digest("background"),
                features=("ordinary", "discovery", "reference", "study"),
            ),
        ),
    )


def observe(members: cuts.Population, journal: Journal) -> cuts.Observation:
    return cuts.Observation(
        population=members.key,
        journal=journal.key,
        starts=NOW + timedelta(seconds=1),
        through=AFTER,
        until=END,
        reviewer=digest("independent reviewer"),
        executor=digest("reader"),
        monitoring=digest("watch"),
        anomaly=False,
        fence=digest("one interval"),
        acknowledgements=tuple(
            cuts.Acknowledgement(
                consumer=m.key,
                population=members.key,
                observed=AFTER,
                state="retired" if i == 0 else "fenced",
                fence=digest("one interval"),
                in_flight=0,
                reserved=0,
                cleanup=0,
                late=0,
                dependent=0,
                receipt=digest(["drain", m.key]),
            )
            for i, m in enumerate(members.members)
        ),
    )


def evaluate(
    row: cuts.Observation,
    *,
    workers: cuts.Population | None = None,
    journal: Journal | None = None,
) -> cuts.Impact:
    workers = workers or fleet()
    journal = journal or incident()
    return cuts.review(
        workers,
        journal,
        row,
        pinned=row.key,
        deployments=workers.key,
        exclusive=digest("one interval"),
        head=journal.key,
        at=AFTER,
    )


def interval(row: cuts.Observation) -> Interval:
    return proof().model_copy(
        update={
            "deployment_set": row.population,
            "journal": row.journal,
            "fence": row.fence,
            "through": row.through,
            "release": None,
            "upper_at_cut": 24,
        }
    )


def summary(
    book: Journal, row: cuts.Observation, capacity: Interval
) -> cuts.ApplicationReadback:
    return cuts.readback(
        fleet(),
        book,
        row,
        capacity,
        pinned=row.key,
        capacity_pin=capacity.key,
        deployments=fleet().key,
        exclusive=digest("one interval"),
        head=book.key,
        at=AFTER,
        ceiling=25,
    )


@pytest.mark.parametrize("length", (2, 3, 5, 8, 9))
def test_one_canonical_journal_across_workers_and_restarts(length: int) -> None:
    authority = register()
    first = mandate(1, authority)
    book = simulate(empty(), first, authority, *PATH[:length])
    if length < 9:
        book = simulate(book, first, authority, "unknown")
    row = observe(fleet(), book)
    capacity = interval(row)
    result = summary(book, row, capacity)
    restarted = Journal.model_validate_json(book.model_dump_json())
    assert summary(restarted, row, capacity) == result
    assert result.impact.workers == 2 and result.impact.features == 8
    assert result.issue_markers == 1
    assert result.grants == int(length >= 3)
    assert result.validations == int(length >= 5)
    assert result.business_results == int(length >= 7)
    assert result.revocation_markers == int(length >= 8)
    assert result.closed == int(length == 9)
    assert result.issue_unknown == int(length == 2)
    assert result.revocation_unknown == int(length == 8)
    assert result.other_unknown == int(length in (3, 5))
    assert result.impact.unknown_operations == int(length < 9)
    assert result.capacity and result.capacity.minimum_free == 1
    assert book.application not in result.model_dump_json()
    assert all(e.receipt not in result.model_dump_json() for e in book.events)


def test_joint_readback_keeps_gaps_and_refuses_mixed_evidence() -> None:
    book = incident()
    row = observe(fleet(), book)
    current = interval(row)
    unknown = summary(book, row, current.model_copy(update={"upper_at_cut": None}))
    assert unknown.capacity and unknown.capacity.minimum_free is None
    assert unknown.issue_unknown == 1
    missing = row.model_copy(update={"acknowledgements": row.acknowledgements[:1]})
    partial = summary(book, missing, current)
    assert partial.capacity is None and partial.impact.constraints == ("incomplete",)
    assert partial.issue_unknown == 1
    for delta in (
        {"journal": empty().key},
        {"through": row.through - timedelta(seconds=1)},
        {"since": NOW},
        {"audit": row.monitoring},
        {"reviewer": row.executor},
        {"executor": row.reviewer},
        {"deployment_set": digest("mixed epochs")},
        {"fence": digest("another fence")},
    ):
        with pytest.raises(ValueError):
            summary(book, row, current.model_copy(update=delta))


def test_verified_fence_does_not_settle_the_incident_or_permit_issue() -> None:
    """A clear fleet and an unresolved incident can coexist."""
    journal = incident()
    row = observe(fleet(), journal)
    result = evaluate(row)
    assert result.workers == 2 and result.features == 8
    assert result.dependent_operations == 0 and not result.constraints
    assert result.unknown_operations == 1
    assert journal.key == row.journal
    book = register()
    with pytest.raises(PermissionError):
        simulate(journal, mandate(2, book), book, "reserved", at=AFTER)


@pytest.mark.parametrize(
    "field", ("in_flight", "reserved", "cleanup", "dependent", "late")
)
@pytest.mark.parametrize("value", (1, None))
def test_no_observed_zero_without_all_dependencies(
    field: str, value: int | None
) -> None:
    row = observe(fleet(), incident())
    first, second = row.acknowledgements
    change = (first, second.model_copy(update={field: value}))
    result = evaluate(row.model_copy(update={"acknowledgements": change}))
    assert result.constraints and result.dependent_operations is None


def test_missing_reports_deployments_and_in_flight_turns_are_not_quiescent() -> None:
    workers = fleet()
    row = observe(workers, incident())
    one, two = row.acknowledgements
    for delta in (
        {"acknowledgements": (one,)},
        {"acknowledgements": (one, two.model_copy(update={"state": "running"}))},
        {"anomaly": None},
        {"anomaly": True},
    ):
        assert evaluate(row.model_copy(update=delta)).constraints
    smaller = workers.model_copy(update={"members": workers.members[:1]})
    assert (
        "routes" in evaluate(observe(smaller, incident()), workers=smaller).constraints
    )
    book = register()
    ticket = mandate(1, book)
    for time in (NOW, AFTER):
        active = simulate(empty(), ticket, book, "reserved", at=time)
        result = evaluate(observe(workers, active), journal=active)
        assert "journal-pending" in result.constraints
        assert ("fence-violation" in result.constraints) == (time == AFTER)


def test_duplicate_or_foreign_receipts_and_stale_cuts_are_refused() -> None:
    row = observe(fleet(), incident())
    one, two = row.acknowledgements
    for delta in (
        {"reviewer": row.executor},
        {"monitoring": "0" * 64},
        {"until": AFTER},
        {"until": AFTER + timedelta(minutes=11)},
        {"population": digest("new instance")},
        {"journal": empty().key},
        {"acknowledgements": (one, one)},
    ):
        with pytest.raises(ValueError):
            evaluate(row.model_copy(update=delta))
    for change in (
        {"observed": NOW},
        {"fence": digest("wrong interval")},
        {"receipt": one.receipt},
        {"population": digest("other application")},
    ):
        with pytest.raises(ValueError):
            evaluate(
                row.model_copy(
                    update={"acknowledgements": (one, two.model_copy(update=change))}
                )
            )
