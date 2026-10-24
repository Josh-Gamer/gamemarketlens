"""Final C validation uses saved projections without recollection or evidence loss."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Literal

import pytest

from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
    NewsProjectionOutcome,
    verify_news_absence,
)
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.research_reports.saved_news import AbsentSavedNews
from game_market_intel.sources.steam_news import SteamNewsSnapshot
from game_market_intel.storage.news_snapshot import StoredNewsSnapshot

if TYPE_CHECKING:
    from test_automatic_news_planning import usage
    from test_news_collection_completion import FINISHED, observed, pending, snapshot
    from test_saved_news import Fixture, fixture
else:
    from tests.unit.test_automatic_news_planning import usage
    from tests.unit.test_news_collection_completion import (
        FINISHED,
        observed,
        pending,
        snapshot,
    )
    from tests.unit.test_saved_news import Fixture, fixture


def retained(case: Fixture) -> tuple[RetainedNewsProjection, ...]:
    plan = case.value.binding.plan
    assert plan is not None
    source_by_subject = {source.request.subject_id: source for source in plan.sources}
    return tuple(
        RetainedNewsProjection.capture(
            source_by_subject[value.request.subject_id], value, now=FINISHED
        )
        for value in case.evidence.projections
        if isinstance(value, SteamNewsSnapshot)
    )


@pytest.mark.parametrize("kind", ["reviewed", "empty"])
@pytest.mark.parametrize("source_failure", [False, True])
@pytest.mark.parametrize("ongoing", [False, True])
def test_final_result_survives_one_failure_and_discarded_transient_responses(
    kind: Literal["reviewed", "empty"], source_failure: bool, ongoing: bool
) -> None:
    case = fixture(kind, source_failure=source_failure, ongoing=ongoing)
    captured = retained(case)
    evidence = replace(case.evidence, projections=captured)
    seal = case.value.validate_creation(case.canonical, evidence)
    assert seal == case.seal()
    if source_failure:
        assert len(case.value.collection) == 2
        assert case.value.collection[0].outcome is not None
        assert case.value.collection[0].outcome.kind == "ordinary_failure"
        assert len(captured) == 1
    saved = StoredNewsSnapshot.capture(
        case.value.to_bytes(),
        owner=case.value.owner_user_id,
        report_id=case.value.original.report_id,
        context=case.value.context,
        seal=seal,
        attempt=evidence.after,
        model_completion=evidence.model_completion,
    )
    # Execution expiry does not expire permission-valid saved reports.
    assert (
        saved.validate(
            case.canonical, now=evidence.execution.deadline_at + timedelta(seconds=1)
        )
        == case.value
    )
    assert evidence.before.original == evidence.after.original
    assert usage(evidence.after).paid_attempts == 1
    assert usage(evidence.after).successful_reports == 0
    if kind == "reviewed":
        assert evidence.after.news_absence is None
        assert evidence.model_completion is not None
        assert all(row.state == "settled" for row in evidence.after.stages[2:4])
    else:
        assert evidence.model_completion is None
        assert all(row.actual_units is None for row in evidence.after.stages[2:4])
        assert evidence.after.stages[4:] == evidence.before.stages[4:]


def absence_case(
    case: Fixture,
    rows: tuple[NewsCollectionReceipt, ...],
    projections: tuple[SteamNewsSnapshot | RetainedNewsProjection, ...],
) -> Fixture:
    plan = case.value.binding.plan
    assert plan is not None
    proof = verify_news_absence(
        case.evidence.execution,
        plan,
        case.evidence.before,
        rows,
        now=case.value.completed_at,
    )
    value = case.value.model_copy(
        update={"collection": rows, "outcome": AbsentSavedNews(proof=proof)}
    )
    evidence = replace(
        case.evidence,
        after=case.evidence.before.accept_news_absence(proof),
        collection=rows,
        projections=projections,
    )
    return Fixture(case.canonical, value, evidence)


@pytest.mark.parametrize("reason", ["timeout", "queue", "upstream", "unpermitted"])
def test_known_unusable_news_closes_only_unused_news_reservations(reason: str) -> None:
    case = fixture("empty", source_failure=True)
    plan = case.value.binding.plan
    assert plan is not None
    rows = []
    captures = []
    for source in plan.sources:
        if reason == "queue":
            row = pending(source).release("source_wait_expired", FINISHED)
        elif reason == "unpermitted":
            response = snapshot(source, feed="unpermitted")
            capture = RetainedNewsProjection.capture(source, response, now=FINISHED)
            assert not capture.items and len(capture.withheld) == 1
            assert response.items[0].excerpt not in capture.model_dump_json()
            captures.append(capture)
            row = capture.classify(
                observed(source, size=response.response_bytes).advance(
                    "settled", FINISHED
                ),
                source,
                now=FINISHED,
            )
        else:
            row = (
                observed(
                    source, status=200 if reason == "timeout" else 503, complete=False
                )
                .advance("settled", FINISHED)
                .fail(
                    "news_timeout" if reason == "timeout" else "news_upstream", FINISHED
                )
            )
        rows.append(row)
    final = absence_case(case, tuple(rows), tuple(captures))
    assert final.seal().outcome_sha256 == final.value.sha256
    before, after = final.evidence.before, final.evidence.after
    assert after.original == before.original
    assert after.stages[:2] == before.stages[:2]
    assert after.stages[4:] == before.stages[4:]
    assert after.spent_units == before.spent_units
    assert before.held_units - after.held_units == plan.reservation_usd_nano
    assert usage(after).successful_reports == 0


@pytest.mark.parametrize(
    "change", ["missing", "snapshot", "source", "bytes", "item", "omission"]
)
def test_missing_or_changed_saved_evidence_is_not_silently_treated_as_empty(
    change: str,
) -> None:
    case = fixture(source_failure=True)
    capture = retained(case)[0]
    changes: dict[str, object]
    if change == "snapshot":
        changes = {"snapshot_sha256": "0" * 64}
    elif change == "source":
        changes = {"source_sha256": "0" * 64}
    elif change == "bytes":
        changes = {"response_bytes": capture.response_bytes + 1}
    elif change == "item":
        changes = {
            "items": (capture.items[0].model_copy(update={"excerpt": "altered"}),)
        }
    else:
        changes = {"items": ()}
    wrong = () if change == "missing" else (capture.model_copy(update=changes),)
    with pytest.raises(ValueError):
        case.value.validate_creation(
            case.canonical, replace(case.evidence, projections=wrong)
        )


def test_zeroed_receipt_cannot_hide_the_one_remaining_valid_source() -> None:
    reviewed = fixture(source_failure=True)
    case = fixture("empty", source_failure=True)
    valid = retained(reviewed)
    # Even a syntactically valid zero count and absence proof cannot replace the
    # source publication's actual digest and complete permitted-item inventory.
    rows = list(case.value.collection)
    outcome = reviewed.value.collection[1].outcome
    assert isinstance(outcome, NewsProjectionOutcome)
    rows[1] = reviewed.value.collection[1].model_copy(
        update={"outcome": outcome.model_copy(update={"permitted_items": 0})}
    )
    forged = absence_case(case, tuple(rows), valid)
    with pytest.raises(ValueError, match="independently reproduced"):
        forged.seal()
