"""Saved C inputs retain usable sources without granting queue/provider authority."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pydantic import BaseModel

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_news_phase import prepare_news_phase
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
    NewsFailureOutcome,
    NewsProjectionOutcome,
    NewsQueueOmission,
    NewsQueueOutcome,
    OrdinaryNewsFailure,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_model_input import (
    known_news_records,
    prepare_news_model_input,
)
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.research_reports.saved_news import ReviewedSavedNews
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.steam_news import project_steam_news

if TYPE_CHECKING:
    from test_automatic_research_planning import context
    from test_news_phase_preparation import prepared
    from test_news_projection_capture import known
    from test_saved_news import fixture
    from test_saved_news_projection import retained
else:
    from tests.unit.test_automatic_research_planning import context
    from tests.unit.test_news_phase_preparation import prepared
    from tests.unit.test_news_projection_capture import known
    from tests.unit.test_saved_news import fixture
    from tests.unit.test_saved_news_projection import retained


def changed[T: BaseModel](value: T, **fields: object) -> T:
    return type(value).model_validate({**value.model_dump(), **fields})


def fresh(
    *, original_only: bool = False, empty: bool = False
) -> tuple[
    AutomaticNewsInput,
    ProductJobQuote,
    ProductJobCheckpoint,
    NewsCollectionRun,
    tuple[RetainedNewsProjection, ...],
    datetime,
]:
    captured, quote, checkpoint = prepared(original_only=original_only)
    assert checkpoint.current is not None
    start = checkpoint.current.started_at
    now = start + timedelta(seconds=2)
    binding = prepare_news_phase(
        captured, context(), captured.execution.policy, quote, checkpoint, now=now
    )
    assert binding.plan is not None
    rows, projections = [], []
    for source in binding.plan.sources:
        body = json.dumps(
            dict(
                appnews=dict(
                    appid=source.request.steam_app_id,
                    newsitems=[]
                    if empty
                    else [
                        dict(
                            appid=source.request.steam_app_id,
                            gid="123",
                            title="Synthetic update",
                            url="https://example.test/news",
                            contents="A substantive synthetic update.",
                            date=int((start - timedelta(days=1)).timestamp()),
                            feedname=source.feed_names[0],
                            feedlabel="Synthetic feed",
                            is_external_url=True,
                        )
                    ],
                )
            )
        ).encode()
        snapshot = project_steam_news(body, source.request, now)
        prior = NewsCollectionReceipt(
            source_sha256=fingerprint(source.model_dump(mode="json")),
            updated_at=start,
        )
        row = (
            prior.advance("dispatched", now)
            .advance(
                "returned",
                now,
                observation=CollectionObservation(
                    status_code=200,
                    received_bytes=len(body),
                    body_complete=True,
                    elapsed_ms=1,
                ),
            )
            .advance("settled", now)
            .project(source, snapshot, now)
        )
        rows.append(row)
        projections.append(RetainedNewsProjection.capture(source, snapshot, now=now))
    journal = NewsCollectionRun(
        run_id=UUID(int=907),
        owner_user_id=context().owner_user_id,
        attempt_id=context().attempt_id,
        request_sha256=context().request_sha256,
        report_id=binding.original.report_id,
        original_sha256=binding.original.content_sha256,
        execution_sha256=captured.execution.sha256,
        binding_sha256=binding.sha256,
        binding=binding,
        collection_receipts=tuple(rows),
        state="known",
        revision=10,
        created_at=start,
        updated_at=now,
        source_deadline_at=start + timedelta(seconds=binding.plan.collection_seconds),
        closed_at=now,
    )
    return captured, quote, checkpoint, journal, tuple(projections), now


@pytest.mark.parametrize("source_failure", [False, True])
@pytest.mark.parametrize("ongoing", [False, True])
def test_rebuilt_records_equal_the_validated_saved_model_input(
    source_failure: bool, ongoing: bool
) -> None:
    case = fixture(source_failure=source_failure, ongoing=ongoing)
    assert isinstance(case.value.outcome, ReviewedSavedNews)
    journal, projections = known(case), retained(case)
    before = journal.model_dump_json(), tuple(p.model_dump_json() for p in projections)
    actual = known_news_records(journal, projections, now=case.value.completed_at)
    assert actual == case.value.outcome.artifact.records
    assert all(row.use.model_text for row in actual)
    if source_failure:
        assert len(actual) == 1 and actual[0].request.subject_id != "target"
    assert before == (
        journal.model_dump_json(),
        tuple(p.model_dump_json() for p in projections),
    )


@pytest.mark.parametrize("original_only", [False, True])
@pytest.mark.parametrize("empty", [False, True])
def test_current_fixed_phase_prepares_inputs_or_explicit_absence(
    original_only: bool, empty: bool
) -> None:
    captured, quote, checkpoint, journal, projections, now = fresh(
        original_only=original_only, empty=empty
    )
    before = captured.attempt.model_dump_json(), checkpoint.model_dump_json()
    result = prepare_news_model_input(
        captured,
        context(),
        captured.execution.policy,
        quote,
        checkpoint,
        journal,
        projections,
        now=now,
    )
    assert bool(result.records) is not empty
    assert (result.absence is not None) is empty
    if empty:
        assert result.absence is not None
        assert result.absence.original == captured.attempt.original
        with pytest.raises(ValueError, match="absent"):
            result.model_binding(UUID(int=44), now=now)
        with pytest.raises(ValueError, match="absent"):
            result.require_model_wait(now)
    else:
        assert journal.binding.plan is not None
        result.require_model_wait(now)
        delayed = now + timedelta(seconds=30)
        model = result.model_binding(UUID(int=44), now=delayed)
        assert model.context == context()
        assert model.execution_sha256 == journal.binding.plan.sha256
        assert model.records_sha256 == fingerprint(
            [row.model_dump(mode="json") for row in result.records]
        )
        assert model.created_at == delayed
        assert model.deadline_at <= journal.binding.plan.deadline_at
        assert result.journal == journal
        # Computing a binding after queue time does not move the saved C phase.
        with pytest.raises(ValueError, match="budget"):
            result.model_binding(UUID(int=44), now=journal.binding.plan.deadline_at)
        with pytest.raises(ValueError, match="budget"):
            result.require_model_wait(journal.binding.plan.deadline_at)
        with pytest.raises(ValueError, match="absent"):
            replace(result, records=()).model_binding(UUID(int=44), now=now)
    assert before == (captured.attempt.model_dump_json(), checkpoint.model_dump_json())


@pytest.mark.parametrize(
    "fault",
    ["missing", "duplicate", "bytes", "digest", "future", "collecting", "failed"],
)
def test_incomplete_changed_or_unfinished_custody_is_not_silently_omitted(
    fault: str,
) -> None:
    case = fixture(source_failure=True)
    journal, projections = known(case), retained(case)
    if fault == "missing":
        projections = ()
    elif fault == "duplicate":
        projections *= 2
    elif fault in {"bytes", "digest"}:
        row = projections[0]
        row = changed(
            row,
            **(
                dict(response_bytes=row.response_bytes + 1)
                if fault == "bytes"
                else dict(snapshot_sha256="0" * 64)
            ),
        )
        projections = (row,)
    elif fault == "future":
        journal = changed(journal, updated_at=journal.updated_at + timedelta(seconds=1))
    else:
        journal = changed(
            journal,
            state=fault,
            closed_at=None if fault == "collecting" else journal.closed_at,
        )
    with pytest.raises(ValueError):
        known_news_records(journal, projections, now=case.value.completed_at)


@pytest.mark.parametrize("fault", ["owner", "request", "policy", "phase", "original"])
def test_current_product_binding_is_required_before_model_preparation(
    fault: str,
) -> None:
    captured, quote, checkpoint, journal, projections, now = fresh()
    ctx, policy = context(), captured.execution.policy
    if fault == "owner":
        ctx = replace(ctx, owner_user_id=UUID(int=99))
    elif fault == "request":
        ctx = replace(ctx, request_sha256="0" * 64)
    elif fault == "policy":
        policy = changed(policy, authorization_reference="changed-current-policy")
    elif fault == "phase":
        checkpoint = changed(checkpoint, current=None)
    else:
        journal = journal.model_copy(update={"original_sha256": "0" * 64})
    with pytest.raises(ValueError):
        prepare_news_model_input(
            captured, ctx, policy, quote, checkpoint, journal, projections, now=now
        )


def test_external_retention_expiry_is_not_renewed_for_new_model_use() -> None:
    case = fixture(ongoing=False)
    journal, projections = known(case), retained(case)
    assert journal.binding.plan is not None
    end = journal.binding.plan.sources[0].permission.retention_until
    assert end is not None
    with pytest.raises(ValueError, match="custody"):
        known_news_records(journal, projections, now=end)


@pytest.mark.parametrize(
    ("reason", "status"),
    [
        ("news_timeout", 200),
        ("news_rate_limited", 429),
        ("news_unavailable", 404),
        ("news_upstream", 503),
        ("news_response_invalid", 200),
    ],
)
def test_classified_source_failures_keep_the_independent_valid_input(
    reason: OrdinaryNewsFailure, status: int
) -> None:
    case = fixture(source_failure=True)
    journal, projections = known(case), retained(case)
    first = journal.collection_receipts[0]
    assert first.observation is not None
    first = changed(
        first,
        # A timeout after HTTP headers is known; no-response dispatch stays unknown.
        observation=changed(first.observation, status_code=status, body_complete=False),
        outcome=NewsFailureOutcome(reason=reason),
    )
    journal = changed(
        journal, collection_receipts=(first, *journal.collection_receipts[1:])
    )
    records = known_news_records(journal, projections, now=case.value.completed_at)
    assert isinstance(case.value.outcome, ReviewedSavedNews)
    assert records == case.value.outcome.artifact.records


@pytest.mark.parametrize("reason", ["source_queue_busy", "source_wait_expired"])
def test_unstarted_source_wait_omission_does_not_drop_other_evidence(
    reason: NewsQueueOmission,
) -> None:
    case = fixture(source_failure=True)
    journal, projections = known(case), retained(case)
    first = changed(
        journal.collection_receipts[0],
        state="released",
        observation=None,
        spent_usd_nano=None,
        outcome=NewsQueueOutcome(reason=reason),
    )
    journal = changed(
        journal, collection_receipts=(first, *journal.collection_receipts[1:])
    )
    assert (
        len(known_news_records(journal, projections, now=case.value.completed_at)) == 1
    )


@pytest.mark.parametrize("purpose", ["model_text", "display", "export"])
def test_exact_purpose_flags_are_not_promoted_by_projection_access(
    purpose: str,
) -> None:
    case = fixture()
    journal, projections = known(case), retained(case)
    plan = journal.binding.plan
    assert plan is not None and len(plan.sources) == 1
    old_source = plan.sources[0]
    source = changed(
        old_source, permission=changed(old_source.permission, **{purpose: False})
    )
    plan = changed(plan, sources=(source,))
    binding = changed(journal.binding, plan=plan)
    source_sha = fingerprint(source.model_dump(mode="json"))
    projection = changed(projections[0], source_sha256=source_sha)
    row = journal.collection_receipts[0]
    assert isinstance(row.outcome, NewsProjectionOutcome)
    row = changed(
        row,
        source_sha256=source_sha,
        outcome=changed(
            row.outcome, permitted_items=0 if purpose == "model_text" else 1
        ),
    )
    journal = changed(
        journal,
        binding=binding,
        binding_sha256=binding.sha256,
        collection_receipts=(row,),
    )
    records = known_news_records(journal, (projection,), now=case.value.completed_at)
    if purpose == "model_text":
        assert records == ()
    else:
        assert len(records) == 1
        assert getattr(records[0].use, purpose) is False
        assert records[0].use.model_text is True
