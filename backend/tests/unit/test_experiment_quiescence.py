"""Consequence estimates cannot turn an application incident into a permit."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import experiment_quiescence as cuts
from game_market_intel.services.experiment_authentication import Journal

if TYPE_CHECKING:
    from test_experiment_authentication import empty, mandate, simulate
    from test_experiment_availability import END, NOW, register
    from test_experiment_slot_evidence import incident
else:
    from tests.unit.test_experiment_authentication import empty, mandate, simulate
    from tests.unit.test_experiment_availability import END, NOW, register
    from tests.unit.test_experiment_slot_evidence import incident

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


def test_verified_fence_does_not_settle_the_incident_or_permit_issue() -> None:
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
