"""Exact named-input creation and saved reopening; no provider or production I/O."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.event_subject_custody import with_event_subjects
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_review import (
    NewsSemanticReview,
    event_support,
)
from game_market_intel.research_reports.recovered_event_input import (
    prepare_retained_event_input,
)
from game_market_intel.research_reports.saved_events import SavedEventOutcome

if TYPE_CHECKING:
    from test_news_agents import Client
    from test_saved_events import Fixture, fixture
else:
    from tests.unit.test_news_agents import Client
    from tests.unit.test_saved_events import Fixture, fixture


def semantic_saved(source: str = "mixed", *, fault: str | None = None) -> Fixture:
    old = fixture(source)
    evidence = old.evidence
    prepared = prepare_retained_event_input(
        evidence.before,
        old.value.context,
        evidence.policy,
        evidence.quote,
        evidence.checkpoint,
        evidence.worker,
        evidence.journal,
        evidence.projections,
        evidence.web[0] if evidence.web else None,
        evidence.web[1] if len(evidence.web) > 1 else None,
        now=old.value.model.created_at,
        accounting_wait=evidence.accounting_wait,
    )
    prepared = with_event_subjects(prepared, evidence.before)
    model = prepared.model_binding(
        old.value.model.operation_id, now=old.value.model.created_at
    )
    legacy = old.value.artifact
    draft = legacy.draft
    if fault == "relation":
        first, second, *rest = draft.events
        second = second.model_copy(
            update={"relation": "duplicate_report", "related_event_id": first.event_id}
        )
        draft = type(draft).model_validate(
            {**draft.model_dump(), "events": (first, second, *rest)}
        )
    indexed = {event.event_id: event for event in draft.events}
    review = NewsSemanticReview.model_validate(
        {
            **legacy.review.model_dump(mode="python"),
            "version": "news-semantic-review-v1",
            "decisions": tuple(
                {
                    **row.model_dump(mode="python"),
                    "checked_record_sha256": tuple(
                        sorted(event_support(draft.events[index], indexed))
                    ),
                    "subject_relevance": "unsupported"
                    if fault == "subject" and index == 0
                    else "supported",
                    "relation_support": "unsupported"
                    if fault == "relation" and index == 1
                    else "not_applicable",
                    "standalone_supported": True,
                }
                for index, row in enumerate(legacy.review.decisions)
            ),
        }
    )
    client = Client((draft, review))
    artifact = generate_news_events(
        prepared.records,
        owner_user_id=str(model.owner_user_id),
        product_request_id=str(model.attempt_id),
        synthetic=True,
        analysis_id=model.operation_id,
        client=client,
        model=model.cost.model,
        cost=model.cost,
        subjects=model.subjects,
        clock=lambda: old.value.completed_at,
        check=lambda: None,
    )
    assert len(client.calls) == 2
    saved = SavedEventOutcome(
        collection=old.value.collection,
        web=old.value.web,
        model=model,
        artifact=artifact,
        completed_at=old.value.completed_at,
    )
    return type(old)(
        saved,
        replace(
            evidence,
            completion=evidence.completion.model_copy(update={"binding": model}),
        ),
        old.probe,
    )


@pytest.mark.parametrize("source", ["mixed", "web", "steam"])
def test_named_creation_and_reopen_keep_exact_source_custody(source: str) -> None:
    saved = semantic_saved(source)
    original = JointReportExport.model_validate_json(
        saved.evidence.before.original_bytes
    )
    subject = saved.value.model.subjects[0]
    assert subject.subject_id == "subject-0"
    assert subject.name == original.descriptor.scope.research_object.title
    assert subject.identity_sha256 == saved.value.original.content_sha256
    assert saved.value.model.version == "news-model-binding-v3"
    assert saved.value.artifact.subjects == saved.value.model.subjects
    before = saved.evidence.completion.attempt.model_dump_json()
    assert saved.read().to_bytes() == saved.value.to_bytes()
    assert saved.evidence.completion.attempt.model_dump_json() == before
    assert not saved.evidence.completion.attempt.successful_report


@pytest.mark.parametrize("field", ["name", "identity_sha256"])
def test_saved_binding_cannot_substitute_a_different_subject(field: str) -> None:
    saved = semantic_saved()
    data = saved.value.model_dump(mode="python")
    data["model"]["subjects"][0][field] = (
        "Unrelated game" if field == "name" else "f" * 64
    )
    with pytest.raises(ValidationError, match="exact owned input"):
        SavedEventOutcome.model_validate(data)


def test_completion_cannot_drop_the_named_manifest() -> None:
    saved = semantic_saved()
    legacy = fixture()
    with pytest.raises(ValueError, match="captured completion"):
        saved.evidence.completion.complete(legacy.value.artifact)
