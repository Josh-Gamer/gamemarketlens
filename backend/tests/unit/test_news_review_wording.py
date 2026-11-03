"""Bound reviewer wording to events; isolate numeric failures without new calls."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Literal
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.event_presentation import present_events
from game_market_intel.research_reports.event_wording import EventWording
from game_market_intel.research_reports.news_events import NewsEventCandidate
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_presentation import NewsEventPresentation
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDecision,
    NewsEventDraft,
    NewsEventReview,
    publishable_events,
)
from game_market_intel.research_reports.strategy_contract import Wording, fingerprint

if TYPE_CHECKING:
    from test_news_agents import Client, run
    from test_news_events import date_claim, event, words
    from test_news_evidence import NOW, OWNER
    from test_news_presentation import read
    from test_news_provider import prepare
    from test_news_provider import run as metered_run
    from test_news_relations import record
    from test_news_review import artifact, review_for
    from test_news_wording_isolation import reordered
    from test_saved_events import fixture as mixed_fixture
    from test_saved_news import fixture
else:
    from tests.unit.test_news_agents import Client, run
    from tests.unit.test_news_events import date_claim, event, words
    from tests.unit.test_news_evidence import NOW, OWNER
    from tests.unit.test_news_presentation import read
    from tests.unit.test_news_provider import prepare
    from tests.unit.test_news_provider import run as metered_run
    from tests.unit.test_news_relations import record
    from tests.unit.test_news_review import artifact, review_for
    from tests.unit.test_news_wording_isolation import reordered
    from tests.unit.test_saved_events import fixture as mixed_fixture
    from tests.unit.test_saved_news import fixture


def review_wording(
    records: tuple[RetainedNewsExcerpt, ...],
    *,
    dependent: bool = False,
    all_invalid: bool = False,
) -> tuple[NewsEventDraft, NewsEventReview]:
    source = records[0]
    events: tuple[NewsEventCandidate, ...] = (
        event(source),
        event(source, event_id="review-invalid"),
    )
    if dependent:
        events += (
            event(
                source,
                event_id="dependent",
                relation="revision",
                related_event_id="review-invalid",
            ),
            event(
                source,
                event_id="transitive",
                relation="duplicate_report",
                related_event_id="dependent",
            ),
        )
    draft = NewsEventDraft(events=events, limitations=words("Synthetic scope."))
    review = review_for(records, draft).model_dump(mode="json")
    for decision in review["decisions"]:
        if all_invalid or decision["event_id"] == "review-invalid":
            decision["reason"] = {
                "en": "Count 10",
                "zh_cn": "数量11",
                "zh_tw": "數量11",
            }
    return draft, NewsEventReview.model_validate_json(json.dumps(review))


@pytest.mark.parametrize("named_month", [False, True])
def test_review_date_reordering_keeps_exact_content_and_two_role_receipts(
    named_month: bool,
) -> None:
    source = record(text="The sample reached 10 years on March 4, 2026.", export=True)
    candidate = event(
        source,
        state="reported_occurrence",
        occurred=date_claim(source, "March 4, 2026"),
    )
    reason = (
        EventWording(
            en="10 items were reported on March 4.",
            zh_cn="10个项目的报告日期为3月4日。",
            zh_tw="10個項目的報告日期為3月4日。",
        )
        if named_month
        else reordered()
    )
    draft = NewsEventDraft(events=(candidate,), limitations=words("Bounded scope."))
    data = review_for((source,), draft).model_dump(mode="json")
    data["decisions"][0]["reason"] = reason.model_dump(mode="json")
    review = NewsEventReview.model_validate_json(json.dumps(data))
    client = Client((draft, review))
    result = run((source,), client)
    assert len(client.calls) == 2
    assert result.excluded_event_count == 0
    assert result.review.model_dump(mode="json") == data
    assert result.roles[1].output_sha256 == fingerprint(data)
    reopened = NewsEventArtifact.model_validate_json(result.model_dump_json())
    for channel in ("web", "pdf", "model"):
        visible = publishable_events(
            reopened, owner_user_id=OWNER, channel=channel, now=NOW, check=lambda: None
        )
        assert len(visible) == 1 and visible[0].review.reason == reason
    dto = NewsEventPresentation(
        event=candidate,
        evidence_ids=(source.evidence_id,),
        review_status="limited",
        review_reason=reason,
    )
    assert NewsEventPresentation.model_validate_json(dto.model_dump_json()) == dto
    if not named_month:
        with pytest.raises(ValidationError, match="numeric anchors"):
            Wording.model_validate(reason.model_dump())


@pytest.mark.parametrize(
    "translated",
    [
        "样本于2026-03-04迎来11周年。",
        "样本于2026-03-05迎来10周年。",
        "样本于2026-03-04迎来周年。",
        "样本于2026-03-04迎来10周年、10周年。",
        "样本于2026-03-04和2026-03-04迎来10周年。",
        "样本迎来10周年。",
    ],
)
def test_review_numeric_drift_is_retained_but_never_published(translated: str) -> None:
    source = record(text="The sample reached 10 years on March 4, 2026.", export=True)
    candidate = event(
        source,
        state="reported_occurrence",
        occurred=date_claim(source, "March 4, 2026"),
    )
    reason = reordered(translated=translated)
    draft = NewsEventDraft(events=(candidate,), limitations=words("Synthetic scope."))
    data = review_for((source,), draft).model_dump(mode="json")
    data["decisions"][0]["reason"] = reason.model_dump(mode="json")
    result = artifact(
        (source,), draft, NewsEventReview.model_validate_json(json.dumps(data))
    )
    assert result.excluded_review_ids == frozenset((candidate.event_id,))
    assert result.excluded_event_count == 1
    assert result.review.model_dump(mode="json") == data
    for channel in ("web", "pdf", "model"):
        assert not publishable_events(
            result, owner_user_id=OWNER, channel=channel, now=NOW, check=lambda: None
        )
    with pytest.raises(ValidationError):
        NewsEventPresentation(
            event=candidate,
            evidence_ids=(source.evidence_id,),
            review_status="limited",
            review_reason=reason,
        )


@pytest.mark.parametrize("kind", ["none", "relative", "several", "foreign"])
def test_review_date_exception_requires_unambiguous_bound_source_date(
    kind: str,
) -> None:
    source = record(text="March 4, 2026; March 5, 2026; tomorrow.")
    dates = {}
    if kind == "relative":
        dates["occurred"] = date_claim(source, "tomorrow")
    elif kind == "several":
        dates["occurred"] = date_claim(source, "March 4, 2026")
        dates["updated"] = date_claim(source, "March 5, 2026")
    elif kind == "foreign":
        dates["occurred"] = date_claim(source, "March 5, 2026")
    candidate = event(source, state="reported_occurrence", **dates)
    draft = NewsEventDraft(events=(candidate,), limitations=words("Scope."))
    data = review_for((source,), draft).model_dump(mode="json")
    data["decisions"][0]["reason"] = reordered().model_dump(mode="json")
    result = artifact(
        (source,), draft, NewsEventReview.model_validate_json(json.dumps(data))
    )
    assert result.excluded_review_ids == frozenset((candidate.event_id,))


@pytest.mark.parametrize(
    "dependent,all_invalid", [(False, False), (True, False), (False, True)]
)
@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_saved_review_exclusions_keep_independent_results_fees_and_reopen(
    dependent: bool, all_invalid: bool, channel: Literal["web", "pdf"]
) -> None:
    def outputs(
        records: tuple[RetainedNewsExcerpt, ...],
    ) -> tuple[NewsEventDraft, NewsEventReview]:
        return review_wording(records, dependent=dependent, all_invalid=all_invalid)

    with patch("tests.unit.test_saved_news.outputs", side_effect=outputs):
        case = fixture()
    before = case.value.to_bytes(), case.evidence.after.model_dump_json()
    reader = read(case, channel)
    assert len(reader.events) == (0 if all_invalid else 1)
    assert reader.excluded_events == (2 if all_invalid else 3 if dependent else 1)
    assert reader.withheld_events == 0 and len(reader.evidence) == 1
    assert before == (case.value.to_bytes(), case.evidence.after.model_dump_json())
    assert "excluded_review_ids" not in case.value.model_dump_json()


@pytest.mark.parametrize("all_invalid", [False, True])
def test_metered_review_exclusions_do_not_retry_or_erase_actual_cost(
    all_invalid: bool,
) -> None:
    client, transport, ledger, recorder, records = prepare()
    transport.outputs = review_wording(records, all_invalid=all_invalid)
    result = metered_run(client, records)
    assert result.excluded_event_count == (2 if all_invalid else 1)
    assert len(transport.requests) == 2
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880
    assert recorder.events.count("invoked:extraction") == 1
    assert recorder.events.count("invoked:synthesis") == 1


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_mixed_saved_review_exclusion_retains_both_sources_and_exact_fees(
    channel: Literal["web", "pdf"],
) -> None:
    def decision(**values: object) -> NewsEventDecision:
        if values["event_id"] == "event-0":
            values["reason"] = {
                "en": "Count 10",
                "zh_cn": "数量11",
                "zh_tw": "數量11",
            }
        return NewsEventDecision.model_validate(values)

    with patch("tests.unit.test_saved_events.NewsEventDecision", side_effect=decision):
        case = mixed_fixture()
    saved = case.read(now=case.value.completed_at)
    before = saved.to_bytes(), case.evidence.completion.attempt.model_dump_json()
    reader = present_events(
        saved,
        owner_user_id=saved.context.owner_user_id,
        channel=channel,
        now=saved.completed_at,
        check=lambda: None,
    )
    assert len(reader.events) == 1
    assert len(reader.evidence) == 2
    assert reader.excluded_events == 1 and reader.withheld_events == 0
    assert before == (
        saved.to_bytes(),
        case.evidence.completion.attempt.model_dump_json(),
    )


def test_invalid_review_does_not_relax_manifest_or_current_authority() -> None:
    records = (record(),)
    draft, review = review_wording(records)
    changed = review.model_dump(mode="json")
    changed["decisions"][1]["checked_record_sha256"] = ["f" * 64]
    with pytest.raises(ValidationError, match="relation support"):
        artifact(
            records, draft, NewsEventReview.model_validate_json(json.dumps(changed))
        )
    result = artifact(records, draft, review)

    def denied() -> None:
        raise PermissionError("Synthetic current authority revoked.")

    with pytest.raises(PermissionError, match="revoked"):
        publishable_events(
            result, owner_user_id=OWNER, channel="web", now=NOW, check=denied
        )
