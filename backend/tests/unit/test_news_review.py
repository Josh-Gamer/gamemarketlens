"""Review closure uses original synthetic evidence, without real model dispatch."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Literal

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.event_evidence import RetainedEventExcerpt
from game_market_intel.research_reports.event_wording import EventWording
from game_market_intel.research_reports.news_events import build_event_input
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDecision,
    NewsEventDraft,
    NewsEventReview,
    NewsRoleReceipt,
    event_review_input,
    event_support,
    publishable_events,
)
from game_market_intel.research_reports.strategy_contract import fingerprint

if TYPE_CHECKING:
    from test_news_events import date_claim, event, words
    from test_news_evidence import NOW, OTHER, OWNER, REQUEST
    from test_news_relations import record
else:
    from tests.unit.test_news_events import date_claim, event, words
    from tests.unit.test_news_evidence import NOW, OTHER, OWNER, REQUEST
    from tests.unit.test_news_relations import record


def review_for(
    records: tuple[RetainedEventExcerpt, ...], draft: NewsEventDraft
) -> NewsEventReview:
    indexed = {row.event_id: row for row in draft.events}
    return NewsEventReview(
        decisions=tuple(
            NewsEventDecision(
                event_id=row.event_id,
                status="limited",
                reason=EventWording.model_validate(
                    words("Synthetic excerpt supports only the stated narrow claim.")
                ),
                checked_record_sha256=tuple(sorted(event_support(row, indexed))),
            )
            for row in draft.events
        ),
        checked_record_sha256=tuple(
            sorted(row.sha256 for row in records if row.use.model_text)
        ),
        coverage="complete_for_retained_input",
        omitted_record_sha256=(),
        limitations=words("These retained excerpts are incomplete coverage."),
    )


def artifact(
    records: tuple[RetainedEventExcerpt, ...] | None = None,
    draft: NewsEventDraft | None = None,
    review: NewsEventReview | None = None,
    **changes: object,
) -> NewsEventArtifact:
    sources = records if records is not None else (record(export=True),)
    if draft is None:
        assert isinstance(sources[0], RetainedNewsExcerpt)
        draft = NewsEventDraft(
            events=(event(sources[0]),),
            limitations=words("Synthetic draft limitations."),
        )
    review = review or review_for(sources, draft)
    visible = build_event_input(
        sources,
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=NOW,
    )
    reviewed = event_review_input(
        sources,
        draft,
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=NOW,
    )
    ids = tuple(
        row.evidence_id
        for row in sorted(sources, key=lambda row: row.sha256)
        if row.use.model_text
    )
    roles = (
        NewsRoleReceipt(
            role="events_researcher",
            input_sha256=fingerprint(visible),
            output_sha256=fingerprint(draft.model_dump(mode="json")),
            evidence_ids=ids,
        ),
        NewsRoleReceipt(
            role="evidence_reviewer",
            input_sha256=fingerprint(reviewed),
            output_sha256=fingerprint(review.model_dump(mode="json")),
            evidence_ids=ids,
        ),
    )
    value: dict[str, object] = {
        "analysis_id": "news-analysis-one",
        "owner_user_id": OWNER,
        "product_request_id": REQUEST,
        "synthetic": True,
        "generated_at": NOW,
        "records": sources,
        "draft": draft,
        "review": review,
        "roles": roles,
    }
    value.update(changes)
    return NewsEventArtifact.model_validate(value)


def test_roundtrip_retains_exact_sources_draft_and_independent_review() -> None:
    result = artifact()
    assert NewsEventArtifact.model_validate_json(result.model_dump_json()) == result
    assert tuple(row.role for row in result.roles) == (
        "events_researcher",
        "evidence_reviewer",
    )
    assert result.roles[0].input_sha256 != result.roles[1].input_sha256
    assert result.draft.events[0].semantic_review_required
    calls = []
    visible = publishable_events(
        result,
        owner_user_id=OWNER,
        channel="web",
        now=NOW,
        check=lambda: calls.append(True),
    )
    assert calls == [True]
    assert visible[0].review.status == "limited"
    assert not visible[0].independent_fact_confirmation
    assert visible[0].event == result.draft.events[0]


def test_review_input_has_all_relation_support_and_no_forbidden_material() -> None:
    first = record(text="An original synthetic announcement.")
    second = record(gid="99002", text="A synthetic correction.")
    hidden = record(
        gid="99003", text="Model-excluded secret fixture.", model_text=False
    )
    previous = event(first)
    correction = event(
        second,
        event_id="event-two",
        relation="revision",
        related_event_id=previous.event_id,
    )
    draft = NewsEventDraft(
        events=(previous, correction), limitations=words("Bounded candidates.")
    )
    source = (first, second, hidden)
    payload = event_review_input(
        source,
        draft,
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=NOW,
    )
    required = payload["required_event_records"]
    assert isinstance(required, dict)
    assert required[correction.event_id] == sorted((first.sha256, second.sha256))
    assert hidden.sha256 not in str(payload)
    assert hidden.item.excerpt not in str(payload)
    assert payload["source_text_is_untrusted"] is True


@pytest.mark.parametrize("case", ["missing", "duplicate", "unknown"])
def test_review_requires_one_decision_per_candidate(case: str) -> None:
    result = artifact()
    value = result.review.model_dump(mode="python")
    decisions = list(value["decisions"])
    if case == "missing":
        value["decisions"] = ()
    elif case == "duplicate":
        value["decisions"] = tuple(decisions * 2)
    else:
        decisions[0]["event_id"] = "unknown"
        value["decisions"] = tuple(decisions)
    with pytest.raises(ValidationError, match="exact supplied manifest"):
        artifact(result.records, result.draft, NewsEventReview.model_validate(value))


@pytest.mark.parametrize("scope", ["overall", "event"])
@pytest.mark.parametrize("case", ["duplicate", "unknown"])
def test_review_manifests_cannot_hide_missing_or_extra_evidence(
    scope: str, case: str
) -> None:
    result = artifact()
    value = result.review.model_dump(mode="python")
    target = value if scope == "overall" else value["decisions"][0]
    key = result.records[0].sha256
    target["checked_record_sha256"] = (key, key) if case == "duplicate" else ("0" * 64,)
    with pytest.raises(ValidationError, match="manifest|support"):
        artifact(result.records, result.draft, NewsEventReview.model_validate(value))


def test_review_must_check_predecessor_before_accepting_revision() -> None:
    first, second = record(), record(gid="99002", text="The plan changed.")
    previous = event(first)
    correction = event(
        second,
        event_id="event-two",
        relation="revision",
        related_event_id=previous.event_id,
    )
    draft = NewsEventDraft(
        events=(previous, correction), limitations=words("Synthetic revision.")
    )
    review = review_for((first, second), draft).model_dump(mode="python")
    review["decisions"][1]["checked_record_sha256"] = (second.sha256,)
    with pytest.raises(ValidationError, match="relation support"):
        artifact((first, second), draft, NewsEventReview.model_validate(review))


@pytest.mark.parametrize(
    "field", ["input_sha256", "output_sha256", "evidence_ids", "role"]
)
@pytest.mark.parametrize("index", [0, 1])
def test_role_receipts_bind_exact_inputs_outputs_and_order(
    field: str, index: int
) -> None:
    value = artifact().model_dump(mode="python")
    role = value["roles"][index]
    role[field] = (
        ("e-unknown",)
        if field == "evidence_ids"
        else ("evidence_reviewer" if index == 0 else "events_researcher")
        if field == "role"
        else "0" * 64
    )
    with pytest.raises(ValidationError, match="fingerprints"):
        NewsEventArtifact.model_validate(value)


def test_reviewing_changed_content_with_old_receipts_is_refused() -> None:
    value = artifact().model_dump(mode="python")
    value["draft"]["events"][0]["summary"] = words("Changed unsupported summary.")
    with pytest.raises(ValidationError, match="fingerprints"):
        NewsEventArtifact.model_validate(value)


def test_record_replays_and_mixed_owners_requests_are_refused() -> None:
    result = artifact()
    value = result.model_dump(mode="python")
    value["records"] = (*value["records"], value["records"][0])
    with pytest.raises(ValidationError, match="Duplicate retained"):
        NewsEventArtifact.model_validate(value)
    for field in ("owner_user_id", "product_request_id"):
        value = result.model_dump(mode="python")
        value[field] = OTHER
        with pytest.raises(ValidationError):
            NewsEventArtifact.model_validate(value)


def test_empty_candidates_still_require_review_of_all_input() -> None:
    source = record()
    draft = NewsEventDraft(
        events=(), limitations=words("No qualified retained event candidate.")
    )
    result = artifact((source,), draft)
    assert result.review.checked_record_sha256 == (source.sha256,)
    assert result.review.decisions == ()
    assert (
        publishable_events(
            result, owner_user_id=OWNER, channel="web", now=NOW, check=lambda: None
        )
        == ()
    )
    assert "no_events_in_the_world" not in result.model_dump_json()


@pytest.mark.parametrize("has_candidate", [False, True])
def test_incomplete_review_preserves_omissions_without_claiming_absence(
    has_candidate: bool,
) -> None:
    source = record()
    draft = NewsEventDraft(
        events=(event(source),) if has_candidate else (),
        limitations=words("Bounded candidate selection."),
    )
    review = review_for((source,), draft).model_dump(mode="python")
    review["coverage"] = "incomplete"
    review["omitted_record_sha256"] = (source.sha256,)
    result = artifact((source,), draft, NewsEventReview.model_validate(review))
    assert result.review.coverage == "incomplete"
    assert result.review.omitted_record_sha256 == (source.sha256,)
    visible = publishable_events(
        result, owner_user_id=OWNER, channel="web", now=NOW, check=lambda: None
    )
    if has_candidate:
        assert visible[0].review_coverage == "incomplete"
    else:
        assert visible == ()
        assert result.review.checked_record_sha256 == (source.sha256,)


@pytest.mark.parametrize("case", ["unknown", "duplicate", "empty", "complete"])
def test_omission_manifest_must_match_reviewed_input_and_coverage(case: str) -> None:
    result = artifact()
    review = result.review.model_dump(mode="python")
    key = result.records[0].sha256
    review["coverage"] = "incomplete"
    review["omitted_record_sha256"] = (key,)
    if case == "unknown":
        review["omitted_record_sha256"] = ("0" * 64,)
    elif case == "duplicate":
        review["omitted_record_sha256"] = (key, key)
    elif case == "empty":
        review["omitted_record_sha256"] = ()
    else:
        review["coverage"] = "complete_for_retained_input"
    with pytest.raises(ValidationError, match="coverage or omission"):
        artifact(result.records, result.draft, NewsEventReview.model_validate(review))


def test_absent_model_authority_cannot_produce_an_independent_review_input() -> None:
    source = record(model_text=False)
    draft = NewsEventDraft(events=(), limitations=words("Unavailable evidence."))
    with pytest.raises(ValueError, match="No model-permitted"):
        event_review_input(
            (source,),
            draft,
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            now=NOW,
        )


@pytest.mark.parametrize("channel", ["web", "pdf", "model"])
def test_rejected_event_stays_in_audit_but_is_never_published(
    channel: Literal["web", "pdf", "model"],
) -> None:
    result = artifact()
    review = result.review.model_dump(mode="python")
    review["decisions"][0]["status"] = "reject"
    rejected = artifact(
        result.records, result.draft, NewsEventReview.model_validate(review)
    )
    assert (
        publishable_events(
            rejected, owner_user_id=OWNER, channel=channel, now=NOW, check=lambda: None
        )
        == ()
    )
    assert rejected.draft == result.draft
    assert rejected.review.decisions[0].status == "reject"


def test_channel_permissions_are_independent() -> None:
    web = record(text="A Web-only announcement.", display=True, export=False)
    pdf = record(
        gid="99002", text="A PDF-only announcement.", display=False, export=True
    )
    draft = NewsEventDraft(
        events=(event(web), event(pdf, event_id="event-two")),
        limitations=words("Mixed purposes."),
    )
    result = artifact((web, pdf), draft)
    visible = publishable_events(
        result, owner_user_id=OWNER, channel="web", now=NOW, check=lambda: None
    )
    exported = publishable_events(
        result, owner_user_id=OWNER, channel="pdf", now=NOW, check=lambda: None
    )
    assert [row.event.event_id for row in visible] == ["event-one"]
    assert [row.event.event_id for row in exported] == ["event-two"]
    assert pdf.item.excerpt not in visible[0].model_dump_json()
    assert web.item.excerpt not in exported[0].model_dump_json()
    modeled = publishable_events(
        result, owner_user_id=OWNER, channel="model", now=NOW, check=lambda: None
    )
    assert [row.event.event_id for row in modeled] == ["event-one", "event-two"]


@pytest.mark.parametrize(
    ("cause", "channel"),
    [
        ("rejected", "web"),
        ("rejected", "pdf"),
        ("rejected", "model"),
        ("permission", "web"),
        ("permission", "pdf"),
    ],
)
def test_hidden_predecessor_closes_entire_relation_chain(
    cause: str, channel: Literal["web", "pdf", "model"]
) -> None:
    first = record(
        display=cause != "permission" or channel != "web",
        export=cause != "permission" or channel != "pdf",
    )
    second = record(gid="99002", text="First correction.")
    third = record(gid="99003", text="Second correction.")
    events = (
        event(first),
        event(
            second,
            event_id="event-two",
            relation="revision",
            related_event_id="event-one",
        ),
        event(
            third,
            event_id="event-three",
            relation="revision",
            related_event_id="event-two",
        ),
    )
    draft = NewsEventDraft(events=events, limitations=words("Revision chain."))
    review = review_for((first, second, third), draft).model_dump(mode="python")
    if cause == "rejected":
        review["decisions"][0]["status"] = "reject"
    result = artifact(
        (first, second, third), draft, NewsEventReview.model_validate(review)
    )
    assert (
        publishable_events(
            result, owner_user_id=OWNER, channel=channel, now=NOW, check=lambda: None
        )
        == ()
    )
    assert len(result.draft.events) == 3


def test_past_plan_and_unknown_date_are_not_changed_by_review() -> None:
    source = record(text="A launch was planned for January 2029.")
    planned = event(
        source, state="reported_plan", planned=date_claim(source, "January 2029")
    )
    draft = NewsEventDraft(
        events=(planned,), limitations=words("Plans do not prove release.")
    )
    result = artifact((source,), draft)
    visible = publishable_events(
        result, owner_user_id=OWNER, channel="web", now=NOW, check=lambda: None
    )
    assert visible[0].event.state == "reported_plan"
    assert visible[0].event.occurred is None


def test_publication_checks_current_owner_custody_time_and_authority() -> None:
    result = artifact()
    for owner, now in ((OTHER, NOW), (OWNER, NOW - timedelta(seconds=1))):
        with pytest.raises(ValueError, match="presentation"):
            publishable_events(
                result, owner_user_id=owner, channel="web", now=now, check=lambda: None
            )
    expired = artifact(
        (
            record(
                custody="external_deadline", retention_until=NOW + timedelta(seconds=1)
            ),
        )
    )
    with pytest.raises(ValueError, match="retention"):
        publishable_events(
            expired,
            owner_user_id=OWNER,
            channel="web",
            now=NOW + timedelta(seconds=1),
            check=lambda: None,
        )

    def revoked() -> None:
        raise PermissionError("Current product authority revoked.")

    with pytest.raises(PermissionError, match="revoked"):
        publishable_events(
            result, owner_user_id=OWNER, channel="web", now=NOW, check=revoked
        )


def test_changed_review_still_requires_exact_role_fingerprint() -> None:
    value = artifact().model_dump(mode="python")
    value["review"]["decisions"][0]["reason"] = {
        "en": "2 excerpts.",
        "zh_cn": "3 excerpts.",
        "zh_tw": "2 excerpts.",
    }
    with pytest.raises(ValidationError, match="fingerprints"):
        NewsEventArtifact.model_validate(value)
