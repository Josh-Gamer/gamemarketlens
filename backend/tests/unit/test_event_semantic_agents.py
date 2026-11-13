"""Same two bounded model roles, with an exact named subject manifest."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.research_reports.event_subjects import EventSubject
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_review import NewsSemanticReview

if TYPE_CHECKING:
    from test_event_semantic_review import semantic_artifact
    from test_news_agents import Client
    from test_news_events import event
    from test_news_evidence import NOW, OWNER, REQUEST
    from test_news_relations import record
else:
    from tests.unit.test_event_semantic_review import semantic_artifact
    from tests.unit.test_news_agents import Client
    from tests.unit.test_news_events import event
    from tests.unit.test_news_evidence import NOW, OWNER, REQUEST
    from tests.unit.test_news_relations import record


def test_both_roles_receive_named_subjects_without_an_extra_call() -> None:
    source = record(export=True)
    expected = semantic_artifact((source,), (event(source),), ({},))
    client = Client((expected.draft, expected.review))
    result = generate_news_events(
        (source,),
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        analysis_id=UUID("00000000-0000-0000-0000-000000000003"),
        client=client,
        model="synthetic-model",
        clock=lambda: NOW,
        check=lambda: None,
        subjects=expected.subjects,
    )
    assert len(client.calls) == 2
    assert client.calls[1]["text_format"] is NewsSemanticReview
    for call in client.calls:
        payload = call["input"]
        assert isinstance(payload, dict)
        assert payload["version"] == "news-event-input-v3"
        assert payload["subjects"] == [
            row.model_dump(mode="json") for row in expected.subjects
        ]
        assert call["store"] is False
    assert result.subjects == expected.subjects
    assert result.schema_version == "news-event-artifact-v3"
    assert result.review == expected.review
    assert all(row.version == "news-agents-v3" for row in result.roles)


@pytest.mark.parametrize(
    "subjects",
    [
        (
            EventSubject(
                subject_id="foreign", name="Another Game", identity_sha256="a" * 64
            ),
        ),
        (
            EventSubject(subject_id="target", name="Celeste", identity_sha256="a" * 64),
            EventSubject(
                subject_id="foreign", name="Another Game", identity_sha256="b" * 64
            ),
        ),
    ],
)
def test_missing_or_extra_subject_cannot_dispatch(
    subjects: tuple[EventSubject, ...],
) -> None:
    source = record(export=True)
    client = Client(())
    with pytest.raises(ValueError, match="subject manifest"):
        generate_news_events(
            (source,),
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            analysis_id=UUID("00000000-0000-0000-0000-000000000003"),
            client=client,
            model="synthetic-model",
            clock=lambda: NOW,
            check=lambda: None,
            subjects=subjects,
        )
    assert client.calls == []
