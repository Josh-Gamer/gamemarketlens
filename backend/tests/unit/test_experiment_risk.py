"""Residual acceptance does not change the fact or authorize a dispatch."""

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from test_experiment_incident import example

from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from game_market_intel.research_reports.quality_pair.experiment_capacity import (
    combine,
    cost,
)
from game_market_intel.services.experiment_incident import check, check_history
from game_market_intel.services.experiment_risk import Evidence, assess


def test_derived_scope_never_supplies_finding_or_dispatch() -> None:
    event, finding, archive = example()
    view = replace(archive.view, approved=pin("separate risk procedure"))
    check_history(event, view)
    with pytest.raises(PermissionError):
        check(event, finding, view)
    earlier = cost((1, 5), 2)
    facts = Evidence(
        incident=event.key,
        application=event.application,
        authority=pin("authorized reference"),
        coverage=pin("monitor"),
        accounts=pin("three ledgers"),
        isolation=pin("isolated audit"),
        protocol=pin("unchanged"),
        revision=1,
        credential="contained",
        integrity="verified",
        fees="settled",
        replay="fenced",
        comparison="preserved",
        previous=earlier,
        maximum=combine(earlier, event.closure.usage),
        allowed_until=view.until,
    )
    assert assess(event, facts, "audit-receipts").grade == "independent"
    assert assess(event, facts, "associate-paid").grade == "review"
    for attempt in (
        assess(event, facts, "repeat"),
        assess(event, facts, "generate"),
        assess(event, facts, "publish"),
    ):
        assert attempt.grade == "hold"
    primary = assess(event, facts, "source", "igdb")
    assert primary.grade == "hold" and primary.direct_supplier and primary.trial_fence
    for next_step in (
        assess(event, facts, "source", "itad"),
        assess(event, facts, "source", "steam"),
    ):
        assert (
            not next_step.direct_supplier
            and next_step.trial_fence
            and next_step.grade == "hold"
        )
    with pytest.raises(ValueError):
        assess(event, facts, "source")
    with pytest.raises(ValueError):
        assess(event, facts, "audit-receipts", "steam")
    for data in (
        dict(incident=pin("wrong")),
        dict(application=pin("other")),
        dict(coverage="0" * 64),
    ):
        with pytest.raises(ValueError):
            assess(event, facts.model_copy(update=data), "associate-paid")
    for change in (
        dict(credential="exposure"),
        dict(credential="unbounded"),
        dict(integrity="conflict"),
        dict(integrity="incomplete"),
        dict(fees="unknown"),
        dict(replay="uncertain"),
        dict(comparison="changed"),
        dict(comparison="unknown"),
        dict(maximum=event.closure.usage),
    ):
        adverse = facts.model_copy(update=change)
        assert assess(event, adverse, "associate-paid").grade == "hold"
    assert view.trace.receipts[-1].observed is None and event.closure.unknown == 1
    assert not archive.writes


def test_history_rechecks_both_original_postings_and_full_cycle() -> None:
    event, _, store = example()
    view = store.view
    one, two = view.records
    for bad in (
        replace(view, now=view.until),
        replace(view, incident=pin("other")),
        replace(view, day=None),
        replace(view, custody=view.custody[::-1]),
        replace(view, records=(one, one)),
        replace(view, records=(one, two.model_copy(update={"postings": one.postings}))),
        replace(view, records=(one, two.model_copy(update={"sample": uuid4()}))),
    ):
        with pytest.raises((ValueError, PermissionError)):
            check_history(event, bad)
    for wrong in (
        event.model_copy(update={"issued": event.failed + timedelta(seconds=1)}),
        event.model_copy(update={"ledger": pin("wrong day")}),
        event.model_copy(
            update={
                "closure": event.closure.model_copy(
                    update={"usage": cost((1, 5, 9, 10, 14))}
                )
            }
        ),
    ):
        with pytest.raises((ValueError, PermissionError)):
            check_history(wrong, replace(view, incident=wrong.key))
    assert store.view == view and not store.writes
