"""Two bounded event roles over retained excerpts; no tools or runtime route."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from game_market_intel.research_reports.news_events import build_event_input
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDraft,
    NewsEventReview,
    NewsRoleReceipt,
    event_review_input,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    _load_prompt,
    _parse,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.steam_news import NEWS_ITEMS

NEWS_EVENT_INPUT_BYTES = 262144
NEWS_REVIEW_INPUT_BYTES = 524288


def generate_news_events(
    records: tuple[RetainedNewsExcerpt, ...],
    *,
    owner_user_id: str,
    product_request_id: str,
    synthetic: bool,
    analysis_id: UUID,
    client: OpenAIClient,
    model: str,
    clock: Callable[[], datetime],
    check: Callable[[], None],
) -> NewsEventArtifact:
    """Research once, independently review once, then validate exact role closure.

    The product caller must supply admitted, metered transport and current
    authority checks. These local ceilings do not authorize or budget new stages.
    There is no runtime integration, unmetered client construction, browsing,
    automatic repair, retry, source acquisition or report publication here.
    """
    check()
    if len(records) > NEWS_ITEMS:
        raise ValueError("News role input exceeds the bounded manifest.")
    distinct = {record.sha256: record for record in records}
    ordered = tuple(distinct[key] for key in sorted(distinct))

    def current() -> None:
        check()
        now = clock()
        for record in ordered:
            record.require_retained(owner_user_id, now)

    current()
    visible = build_event_input(
        ordered,
        owner_user_id=owner_user_id,
        product_request_id=product_request_id,
        synthetic=synthetic,
        now=clock(),
    )
    if not visible["records"]:
        raise ValueError("No model-permitted news evidence supports event research.")
    source_text = json.dumps(visible, ensure_ascii=False, separators=(",", ":"))
    if len(source_text.encode("utf-8")) > NEWS_EVENT_INPUT_BYTES:
        raise ValueError("News research input exceeds its bounded byte limit.")
    current()
    draft = _parse(
        client,
        model=model,
        instructions=_load_prompt("news_events_v1.txt"),
        input_text=source_text,
        text_format=NewsEventDraft,
        expected_type=NewsEventDraft,
        stage="news event research",
    )
    current()
    reviewed = event_review_input(
        ordered,
        draft,
        owner_user_id=owner_user_id,
        product_request_id=product_request_id,
        synthetic=synthetic,
        now=clock(),
    )
    review_text = json.dumps(reviewed, ensure_ascii=False, separators=(",", ":"))
    if len(review_text.encode("utf-8")) > NEWS_REVIEW_INPUT_BYTES:
        raise ValueError("News review input exceeds its bounded byte limit.")
    current()
    review = _parse(
        client,
        model=model,
        instructions=_load_prompt("news_review_v1.txt"),
        input_text=review_text,
        text_format=NewsEventReview,
        expected_type=NewsEventReview,
        stage="independent news evidence review",
    )
    current()
    ids = tuple(record.evidence_id for record in ordered if record.use.model_text)
    return NewsEventArtifact(
        analysis_id="news-" + analysis_id.hex,
        owner_user_id=owner_user_id,
        product_request_id=product_request_id,
        synthetic=synthetic,
        generated_at=clock(),
        records=ordered,
        draft=draft,
        review=review,
        roles=(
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
        ),
    )
