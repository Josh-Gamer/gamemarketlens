"""Offline complete-journal proof; no provider requests or database adoption."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    VerifiedNewsAbsence,
    VerifiedProductResult,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.execution_wait_budget import (
    remaining_execution_seconds,
)
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
    NewsProjectionOutcome,
    verify_news_absence,
)
from game_market_intel.research_reports.news_plan import (
    NewsExecutionPlan,
    PlannedNewsSource,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.steam_news import (
    SteamNewsRequest,
    SteamNewsSnapshot,
    project_steam_news,
)

if TYPE_CHECKING:
    from test_automatic_news_planning import (
        attempt,
        binding,
        news_policy,
        root_finished,
        usage,
    )
    from test_automatic_research_planning import compile, policy
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_news_planning import (
        attempt,
        binding,
        news_policy,
        root_finished,
        usage,
    )
    from tests.unit.test_automatic_research_planning import compile, policy
    from tests.unit.test_strategy_core import NOW

FINISHED = NOW + timedelta(seconds=3)


def inventory(
    *, ongoing: bool = False
) -> tuple[AutomaticResearchPlan, NewsExecutionPlan, ProductAttempt]:
    parent = compile(news_policy(ongoing=ongoing), translate=True)
    policy = parent.policy.news
    assert policy
    permission = (
        policy.permission.for_execution(parent.deadline_at)
        if ongoing
        else policy.permission
    )
    start = NOW + timedelta(seconds=1)
    plan = NewsExecutionPlan(
        owner_user_id=parent.owner_user_id,
        attempt_id=parent.attempt_id,
        request_sha256=parent.request_sha256,
        parent_execution_sha256=parent.sha256,
        policy_sha256=parent.policy.sha256,
        authorization_reference=parent.policy.authorization_reference,
        created_at=start,
        product_deadline_at=parent.deadline_at,
        cost=policy.cost,
        sources=tuple(
            PlannedNewsSource(
                request=SteamNewsRequest(
                    subject_id=f"subject-{i}",
                    steam_app_id=100 + i,
                    window_start=start - timedelta(days=policy.lookback_days),
                    window_end=start,
                    count=5,
                ),
                identity_sha256=str(i + 1) * 64,
                permission=permission,
                feed_names=policy.feed_names,
                source_charge=policy.source_charge,
            )
            for i in range(2)
        ),
    )
    return parent, plan, root_finished(attempt(parent))


def pending(source: PlannedNewsSource) -> NewsCollectionReceipt:
    return NewsCollectionReceipt(
        source_sha256=fingerprint(source.model_dump(mode="json")),
        updated_at=source.request.window_end,
    )


def observed(
    source: PlannedNewsSource,
    *,
    status: int = 200,
    size: int = 10,
    complete: bool = True,
) -> NewsCollectionReceipt:
    return (
        pending(source)
        .advance("dispatched", FINISHED)
        .advance(
            "returned",
            FINISHED,
            observation=CollectionObservation(
                status_code=status,
                received_bytes=size,
                body_complete=complete,
                elapsed_ms=1,
            ),
        )
    )


def snapshot(
    source: PlannedNewsSource, *, feed: str | None = None
) -> SteamNewsSnapshot:
    items = (
        []
        if feed is None
        else [
            {
                "appid": source.request.steam_app_id,
                "gid": "123",
                "title": "Synthetic update",
                "url": "https://example.test/news",
                "author": "Synthetic author",
                "feedname": feed,
                "feedlabel": "Synthetic feed",
                "is_external_url": True,
                "date": int(NOW.timestamp()),
                "contents": "A synthetic substantive update.",
            }
        ]
    )
    body = json.dumps(
        {"appnews": {"appid": source.request.steam_app_id, "newsitems": items}}
    ).encode()
    return project_steam_news(body, source.request, FINISHED)


def projected(
    source: PlannedNewsSource, *, feed: str | None = None
) -> NewsCollectionReceipt:
    value = snapshot(source, feed=feed)
    return (
        observed(source, size=value.response_bytes)
        .advance("settled", FINISHED)
        .project(source, value, FINISHED)
    )


def complete_empty(plan: NewsExecutionPlan) -> tuple[NewsCollectionReceipt, ...]:
    return tuple(projected(source) for source in plan.sources)


@pytest.mark.parametrize("ongoing", [False, True])
@pytest.mark.parametrize("case", ["empty", "ordinary-failure", "queue", "outside-feed"])
def test_complete_known_absence_releases_only_unused_news_and_preserves_report(
    ongoing: bool, case: str
) -> None:
    parent, plan, value = inventory(ongoing=ongoing)
    records = complete_empty(plan)
    if case == "ordinary-failure":
        records = (
            observed(plan.sources[0], status=503)
            .advance("settled", FINISHED)
            .fail("news_upstream", FINISHED),
            records[1],
        )
    elif case == "queue":
        records = (
            pending(plan.sources[0]).release("source_wait_expired", FINISHED),
            records[1],
        )
    elif case == "outside-feed":
        records = (projected(plan.sources[0], feed="not-permitted"), records[1])
    before = value.model_dump_json()
    proof = verify_news_absence(parent, plan, value, records, now=FINISHED)
    result = value.accept_news_absence(proof)
    assert value.model_dump_json() == before
    assert result.original == value.original
    assert result.expires_at == value.expires_at
    assert result.held_units == value.held_units - plan.reservation_usd_nano
    assert (usage(result).paid_attempts, usage(result).successful_reports) == (1, 0)
    assert result.accept_news_absence(proof) == result
    assert ProductAttempt.model_validate_json(result.model_dump_json()) == result
    assert remaining_execution_seconds(result, "strategy") == 780
    with pytest.raises(ModelQueueUnavailable):
        remaining_execution_seconds(result, "news")
    with pytest.raises(ValueError):
        result.claim_bound(binding(), FINISHED)
    for stage in result.stages[4:]:
        result = result.dispatch(stage.stage, FINISHED).settle(stage.stage, 1, FINISHED)
    assert result.original
    result = result.complete(
        VerifiedProductResult(
            owner_user_id=result.owner_user_id,
            attempt_id=result.attempt_id,
            report_id=result.original.report_id,
            content_sha256=result.original.content_sha256,
            verified_at=FINISHED,
        ),
        FINISHED,
    )
    assert (usage(result).paid_attempts, usage(result).successful_reports) == (1, 1)
    assert (result.spent_units, result.held_units) == (5, 0)


def test_one_valid_news_source_prevents_omission_even_when_another_fails() -> None:
    parent, plan, value = inventory()
    records = (
        observed(plan.sources[0], status=503)
        .advance("settled", FINISHED)
        .fail("news_upstream", FINISHED),
        projected(plan.sources[1], feed=plan.sources[1].feed_names[0]),
    )
    assert isinstance(records[1].outcome, NewsProjectionOutcome)
    assert records[1].outcome.permitted_items == 1
    with pytest.raises(ValueError, match="complete, known"):
        verify_news_absence(parent, plan, value, records, now=FINISHED)
    assert value.claim_bound(binding(), FINISHED).stages[2].state == "claimed"
    assert value.held_units > 0
    with pytest.raises(ValueError):
        records[1].fail("news_response_invalid", FINISHED)


@pytest.mark.parametrize(
    "state",
    ["missing", "duplicate", "reserved", "dispatched", "returned", "unclassified"],
)
def test_incomplete_or_ambiguous_sources_never_release_reservations(state: str) -> None:
    parent, plan, value = inventory()
    records = complete_empty(plan)
    if state == "missing":
        records = records[:1]
    elif state == "duplicate":
        records = (records[0], records[0])
    else:
        row = pending(plan.sources[0])
        if state == "dispatched":
            row = row.advance("dispatched", FINISHED)
        elif state in {"returned", "unclassified"}:
            row = observed(plan.sources[0])
            if state == "unclassified":
                row = row.advance("settled", FINISHED)
        records = (row, records[1])
    before = value.model_dump_json()
    with pytest.raises(ValueError):
        verify_news_absence(parent, plan, value, records, now=FINISHED)
    assert value.model_dump_json() == before


@pytest.mark.parametrize("status", [400, 401, 403])
def test_permission_and_request_errors_cannot_be_downgraded(status: int) -> None:
    _, plan, _ = inventory()
    row = observed(plan.sources[0], status=status).advance("settled", FINISHED)
    for reason in ("news_timeout", "news_response_invalid", "news_upstream"):
        with pytest.raises(ValueError):
            row.fail(reason, FINISHED)
    with pytest.raises(ValidationError):
        NewsCollectionReceipt.model_validate(
            {
                **row.model_dump(),
                "outcome": {"kind": "ordinary_failure", "reason": "news_permission"},
            }
        )


def test_dispatched_or_unknown_source_cannot_claim_predispatch_release() -> None:
    _, plan, _ = inventory()
    row = pending(plan.sources[0]).advance("dispatched", FINISHED)
    with pytest.raises(ValueError):
        row.release("source_queue_busy", FINISHED)
    with pytest.raises(ValueError):
        row.fail("news_timeout", FINISHED)
    with pytest.raises(ValueError):
        row.advance("settled", FINISHED)
    with pytest.raises(ValueError):
        row.advance("dispatched", FINISHED)


@pytest.mark.parametrize(
    "case", ["wrong-source", "bytes", "partial", "future", "backwards"]
)
def test_projection_and_journal_evidence_are_bound(case: str) -> None:
    _, plan, _ = inventory()
    source = plan.sources[0]
    snap = snapshot(source)
    row = observed(
        source, size=snap.response_bytes + (case == "bytes"), complete=case != "partial"
    ).advance("settled", FINISHED)
    if case == "wrong-source":
        source = plan.sources[1]
    elif case == "future":
        snap = SteamNewsSnapshot.model_validate(
            {**snap.model_dump(), "retrieved_at": FINISHED + timedelta(seconds=1)}
        )
    now = FINISHED - timedelta(seconds=1) if case == "backwards" else FINISHED
    with pytest.raises(ValueError):
        row.project(source, snap, now)


@pytest.mark.parametrize(
    "field,change",
    [
        ("owner_user_id", UUID(int=99)),
        ("attempt_id", UUID(int=99)),
        ("request_sha256", "d" * 64),
        ("execution_sha256", "d" * 64),
        ("verified_at", NOW - timedelta(seconds=1)),
    ],
)
def test_proof_cannot_cross_owner_request_execution_or_time(
    field: str, change: Any
) -> None:
    parent, plan, value = inventory()
    proof = verify_news_absence(parent, plan, value, complete_empty(plan), now=FINISHED)
    with pytest.raises(ValueError):
        invalid = VerifiedNewsAbsence.model_validate(
            {**proof.model_dump(), field: change}
        )
        value.accept_news_absence(invalid)


@pytest.mark.parametrize(
    "case", ["claimed", "dispatched", "uncertain", "closed", "root-incomplete"]
)
def test_news_absence_cannot_erase_model_attempts_or_create_a_root(case: str) -> None:
    parent, plan, value = inventory()
    if case == "claimed":
        value = value.claim_bound(binding(), FINISHED)
    elif case in {"dispatched", "uncertain"}:
        value = value.dispatch("news_research", FINISHED)
        if case == "uncertain":
            value = value.fail_after_fencing(FINISHED)
    elif case == "closed":
        value = value.fail_after_fencing(FINISHED)
    else:
        value = attempt(parent)
    before = value.model_dump_json()
    with pytest.raises(ValueError):
        verify_news_absence(parent, plan, value, complete_empty(plan), now=FINISHED)
    assert value.model_dump_json() == before
    assert usage(value).successful_reports == 0
    if case == "uncertain":
        assert value.stages[2].held_units > 0


@pytest.mark.parametrize(
    "case",
    [
        "parent",
        "policy",
        "owner",
        "lookback",
        "feed",
        "permission",
        "journal-future",
        "deadline",
    ],
)
def test_full_manifest_must_match_frozen_product_policy(case: str) -> None:
    parent, plan, value = inventory()
    data = plan.model_dump()
    now = FINISHED
    if case in {"parent", "policy"}:
        data["parent_execution_sha256" if case == "parent" else "policy_sha256"] = (
            "f" * 64
        )
    elif case == "owner":
        data["owner_user_id"] = UUID(int=99)
    elif case == "lookback":
        data["sources"][0]["request"]["window_start"] -= timedelta(days=1)
    elif case == "feed":
        data["sources"][0]["feed_names"] = ("other",)
    elif case == "permission":
        data["sources"][0]["permission"]["authorization_reference"] = "another-scope"
    elif case == "deadline":
        now = plan.deadline_at
    plan = NewsExecutionPlan.model_validate(data)
    records = complete_empty(plan)
    if case == "journal-future":
        records = (
            NewsCollectionReceipt.model_validate(
                {
                    **records[0].model_dump(),
                    "updated_at": FINISHED + timedelta(seconds=1),
                }
            ),
            records[1],
        )
    with pytest.raises(ValueError):
        verify_news_absence(parent, plan, value, records, now=now)


def test_legacy_attempt_has_no_new_receipt_field_and_cannot_skip_root() -> None:
    legacy = attempt(compile(policy()))
    assert "news_absence" not in legacy.model_dump()
    with pytest.raises(ValueError):
        legacy.stages[0].changed(state="no_evidence")


def test_all_news_sources_fail_but_a_valid_root_is_not_discarded() -> None:
    parent, plan, value = inventory()
    records = tuple(
        observed(source, status=503)
        .advance("settled", FINISHED)
        .fail("news_upstream", FINISHED)
        for source in plan.sources
    )
    proof = verify_news_absence(parent, plan, value, records, now=FINISHED)
    skipped = value.accept_news_absence(proof)
    started = skipped.claim_bound(binding(kind="strategy"), FINISHED)
    closed = started.fail_after_fencing(FINISHED + timedelta(seconds=1))
    assert closed.original == value.original
    assert closed.stages[2].state == closed.stages[3].state == "no_evidence"
    assert closed.stages[4].state == "unconfirmed"
    assert closed.held_units == value.stages[4].reserved_units
    assert closed.result is None
    assert usage(closed).paid_attempts == 1
    assert usage(closed).successful_reports == 0
    with pytest.raises(ValueError):
        verify_news_absence(
            parent, plan, closed, records, now=FINISHED + timedelta(seconds=1)
        )


def test_absence_requires_both_stages_and_the_receipt_when_reloaded() -> None:
    parent, plan, value = inventory()
    proof = verify_news_absence(parent, plan, value, complete_empty(plan), now=FINISHED)
    complete = value.accept_news_absence(proof).model_dump()
    without_receipt = {**complete, "news_absence": None}
    with pytest.raises(ValueError):
        ProductAttempt.model_validate(without_receipt)
    complete["stages"][3]["state"] = "planned"
    with pytest.raises(ValueError):
        ProductAttempt.model_validate(complete)


def test_expired_or_changed_product_cannot_consume_old_absence() -> None:
    parent, plan, value = inventory()
    records = complete_empty(plan)
    proof = verify_news_absence(parent, plan, value, records, now=FINISHED)
    with pytest.raises(ValueError):
        value.accept_news_absence(
            VerifiedNewsAbsence.model_validate(
                {**proof.model_dump(), "verified_at": value.expires_at}
            )
        )
    altered = NewsExecutionPlan.model_validate(
        {**plan.model_dump(), "authorization_reference": "another-authority"}
    )
    with pytest.raises(ValueError):
        verify_news_absence(parent, altered, value, records, now=FINISHED)
    data = value.model_dump()
    data["stages"][2]["cost_policy"] = None
    data["stages"][2]["reserved_units"] = 1
    with pytest.raises(ValueError):
        altered_attempt = ProductAttempt.model_validate(data)
        verify_news_absence(parent, plan, altered_attempt, records, now=FINISHED)
