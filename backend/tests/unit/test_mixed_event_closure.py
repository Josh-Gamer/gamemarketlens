"""Mixed-source review closure and refusal by the legacy saved envelope."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.news_events import NewsEventCandidate
from game_market_intel.research_reports.news_relations import publication_groups
from game_market_intel.research_reports.news_review import publishable_events
from game_market_intel.research_reports.saved_news import ReviewedSavedNews

if TYPE_CHECKING:
    from test_news_evidence import NOW
    from test_news_relations import record
    from test_official_web_evidence import candidate, compose, web_records
    from test_saved_news import fixture
else:
    from tests.unit.test_news_evidence import NOW
    from tests.unit.test_news_relations import record
    from tests.unit.test_official_web_evidence import candidate, compose, web_records
    from tests.unit.test_saved_news import fixture


def test_equal_web_and_steam_publications_do_not_create_independent_witnesses() -> None:
    web = web_records()[0]
    assert web.page.excerpt is not None
    steam = record(
        url=web.page.candidate.url,
        text=web.page.excerpt,
        owner_user_id=web.use.owner_user_id,
        product_request_id=web.use.product_request_id,
    )
    groups = publication_groups(
        (steam, web),
        owner_user_id=web.use.owner_user_id,
        product_request_id=web.use.product_request_id,
        synthetic=True,
        channel="model",
        now=max(NOW, web.retrieved_at),
    )
    assert len(groups) == 1
    assert len(groups[0].record_sha256) == 2
    assert groups[0].relations[0].bases == (
        "same_exact_url",
        "same_retained_excerpt",
    )
    assert not groups[0].relations[0].observed_content_difference
    assert not groups[0].event_equivalence_verified
    assert not groups[0].publisher_independence_verified


@pytest.mark.parametrize("restriction", ["rejected", "display"])
def test_hidden_or_rejected_predecessor_does_not_leak_through_revision(
    restriction: str,
) -> None:
    web = web_records(display=restriction != "display")[0]
    steam = record(
        subject=web.request.search.scope.subject_id,
        owner_user_id=web.use.owner_user_id,
        product_request_id=web.use.product_request_id,
    )
    previous = candidate(web, "event-original")
    revision = NewsEventCandidate.model_validate(
        {
            **candidate(steam, "event-correction").model_dump(),
            "relation": "revision",
            "related_event_id": previous.event_id,
        }
    )
    saved, _ = compose(
        (web, steam),
        (previous, revision),
        rejected=frozenset({previous.event_id})
        if restriction == "rejected"
        else frozenset(),
    )
    assert len(saved.draft.events) == 2
    visible = publishable_events(
        saved,
        owner_user_id=web.use.owner_user_id,
        channel="web",
        now=saved.generated_at,
        check=lambda: None,
    )
    assert visible == ()


def test_legacy_saved_envelope_cannot_skip_web_journal_custody() -> None:
    web = web_records()[0]
    reviewed, _ = compose((web,), (candidate(web),))
    previous = fixture().value.outcome
    assert isinstance(previous, ReviewedSavedNews)
    with pytest.raises(ValueError, match="webpage collection custody"):
        ReviewedSavedNews(model=previous.model, artifact=reviewed)
    assert all(row.version == "retained-news-excerpt-v1" for row in previous.records)
    assert previous.records == previous.artifact.records


def test_web_only_empty_draft_is_reviewed_without_claiming_no_world_events() -> None:
    web = web_records()[0]
    saved, client = compose((web,), ())
    assert len(client.calls) == 2
    assert saved.review.checked_record_sha256 == (web.sha256,)
    assert saved.draft.events == () and saved.roles[1].status == "completed"
    assert saved.review.coverage == "complete_for_retained_input"
