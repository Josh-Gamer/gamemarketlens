"""Synthetic wrong-subject and unsupported-relation regressions; no live calls."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.event_subjects import EventSubject
from game_market_intel.research_reports.news_events import (
    NewsEventCandidate,
    build_event_input,
)
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDraft,
    NewsRoleReceipt,
    NewsSemanticReview,
    event_review_input,
    publishable_events,
)
from game_market_intel.research_reports.strategy_contract import fingerprint

if TYPE_CHECKING:
    from test_news_events import event, words
    from test_news_evidence import NOW, OWNER, REQUEST
    from test_news_relations import record
    from test_news_review import artifact, review_for
else:
    from tests.unit.test_news_events import event, words
    from tests.unit.test_news_evidence import NOW, OWNER, REQUEST
    from tests.unit.test_news_relations import record
    from tests.unit.test_news_review import artifact, review_for


def semantic_artifact(
    records: tuple[RetainedNewsExcerpt, ...],
    events: tuple[NewsEventCandidate, ...],
    changes: tuple[dict[str, object], ...],
) -> NewsEventArtifact:
    draft = NewsEventDraft(events=events, limitations=words("Bounded synthetic input."))
    legacy = review_for(records, draft).model_dump(mode="python")
    review = NewsSemanticReview.model_validate(
        {
            **legacy,
            "version": "news-semantic-review-v1",
            "decisions": tuple(
                {
                    **row,
                    "subject_relevance": "supported",
                    "relation_support": "not_applicable"
                    if events[index].relation == "none"
                    else "supported",
                    "standalone_supported": True,
                    **changes[index],
                }
                for index, row in enumerate(legacy["decisions"])
            ),
        }
    )
    subjects = (
        EventSubject(subject_id="target", name="Celeste", identity_sha256="a" * 64),
    )
    # Bind the actual inputs independently; do not reuse publication's decisions.
    inputs = (
        build_event_input(
            records,
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            now=NOW,
            subjects=subjects,
        ),
        event_review_input(
            records,
            draft,
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            now=NOW,
            subjects=subjects,
        ),
    )
    outputs = (draft, review)
    ids = tuple(row.evidence_id for row in sorted(records, key=lambda row: row.sha256))
    return NewsEventArtifact(
        schema_version="news-event-artifact-v3",
        subjects=subjects,
        analysis_id="semantic-synthetic",
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        generated_at=NOW,
        records=records,
        draft=draft,
        review=review,
        roles=(
            NewsRoleReceipt(
                version="news-agents-v3",
                role="events_researcher",
                input_sha256=fingerprint(inputs[0]),
                output_sha256=fingerprint(outputs[0].model_dump(mode="json")),
                evidence_ids=ids,
            ),
            NewsRoleReceipt(
                version="news-agents-v3",
                role="evidence_reviewer",
                input_sha256=fingerprint(inputs[1]),
                output_sha256=fingerprint(outputs[1].model_dump(mode="json")),
                evidence_ids=ids,
            ),
        ),
    )


@pytest.mark.parametrize("channel", ["web", "pdf", "model"])
@pytest.mark.parametrize("relevance", ["unsupported", "uncertain"])
def test_mention_and_matching_hash_do_not_override_subject_rejection(
    channel: Literal["web", "pdf", "model"],
    relevance: str,
) -> None:
    wrong = record(
        text="Big Walk has a platform announcement. Further reading: Celeste.",
        export=True,
    )
    good = record(gid="99002", text="Celeste has an announced update.", export=True)
    draft = (
        event(wrong, title=words("Big Walk platform announcement")),
        event(good, event_id="event-two"),
    )
    result = semantic_artifact(
        (wrong, good), draft, ({"subject_relevance": relevance}, {})
    )
    before = result.model_dump_json()
    visible = publishable_events(
        result, owner_user_id=OWNER, channel=channel, now=NOW, check=lambda: None
    )
    assert tuple(row.event.event_id for row in visible) == ("event-two",)
    assert result.excluded_event_count == 1
    assert result.model_dump_json() == before
    assert NewsEventArtifact.model_validate_json(before).model_dump_json() == before


@pytest.mark.parametrize("standalone", [False, True])
def test_denied_relation_survives_only_as_explicitly_supported_standalone(
    standalone: bool,
) -> None:
    first = record(
        text="Big Walk announcement. Celeste is also mentioned.", export=True
    )
    second = record(gid="99002", text="Celeste update announcement.", export=True)
    previous = event(first)
    related = event(
        second,
        event_id="event-two",
        relation="duplicate_report",
        related_event_id=previous.event_id,
    )
    result = semantic_artifact(
        (first, second),
        (previous, related),
        (
            {"subject_relevance": "unsupported"},
            {"relation_support": "unsupported", "standalone_supported": standalone},
        ),
    )
    visible = publishable_events(
        result, owner_user_id=OWNER, channel="web", now=NOW, check=lambda: None
    )
    assert len(visible) == int(standalone)
    if standalone:
        assert visible[0].event.relation == "none"
        assert visible[0].event.related_event_id is None
        assert visible[0].event.summary == related.summary
    assert result.draft.events[1] == related
    assert result.excluded_event_count == 2 - int(standalone)


def test_supported_relationship_cannot_publish_a_rejected_predecessor() -> None:
    first, second = record(export=True), record(gid="99002", export=True)
    previous = event(first)
    related = event(
        second,
        event_id="event-two",
        relation="revision",
        related_event_id=previous.event_id,
    )
    result = semantic_artifact(
        (first, second), (previous, related), ({"subject_relevance": "unsupported"}, {})
    )
    assert result.publication_candidates == ()
    assert result.excluded_event_count == 2


def test_removed_relationship_keeps_original_source_permission_guard() -> None:
    first, second = record(display=False), record(gid="99002", export=True)
    previous = event(first)
    related = event(
        second,
        event_id="event-two",
        relation="duplicate_report",
        related_event_id=previous.event_id,
    )
    result = semantic_artifact(
        (first, second), (previous, related), ({}, {"relation_support": "unsupported"})
    )
    assert len(result.publication_candidates) == 2
    assert (
        publishable_events(
            result, owner_user_id=OWNER, channel="web", now=NOW, check=lambda: None
        )
        == ()
    )


@pytest.mark.parametrize(
    "field,value", [("name", "Big Walk"), ("identity_sha256", "b" * 64)]
)
def test_changed_subject_cannot_reuse_role_receipts(field: str, value: str) -> None:
    source = record(export=True)
    result = semantic_artifact((source,), (event(source),), ({},)).model_dump(
        mode="python"
    )
    result["subjects"][0][field] = value
    with pytest.raises(ValidationError, match="fingerprints"):
        NewsEventArtifact.model_validate(result)


def test_new_artifact_requires_explicit_semantic_review() -> None:
    source = record(export=True)
    result = semantic_artifact((source,), (event(source),), ({},)).model_dump(
        mode="python"
    )
    result["review"] = review_for(
        (source,), NewsEventDraft.model_validate(result["draft"])
    )
    with pytest.raises(ValidationError, match="versions"):
        NewsEventArtifact.model_validate(result)


def test_legacy_review_is_not_silently_promoted_or_reserialized() -> None:
    old = artifact()
    text = old.model_dump_json()
    assert '"subjects"' not in text
    assert '"subject_relevance"' not in text
    assert not isinstance(old.review, NewsSemanticReview)
    assert NewsEventArtifact.model_validate_json(text).model_dump_json() == text
