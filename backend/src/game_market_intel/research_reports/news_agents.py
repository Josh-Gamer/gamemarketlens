"""Two bounded event roles over retained excerpts; no tools or runtime route."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from typing import Literal
from uuid import UUID

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.event_evidence import (
    RetainedEventExcerpt,
    event_prompt_names,
    has_official_pages,
    require_event_inventory,
)
from game_market_intel.research_reports.event_subjects import EventSubject
from game_market_intel.research_reports.news_capacity import (
    news_input_limits,
)
from game_market_intel.research_reports.news_events import build_event_input
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDraft,
    NewsEventReview,
    NewsRoleReceipt,
    NewsSemanticReview,
    event_review_input,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    _load_prompt,
    _parse,
)
from game_market_intel.research_reports.strategy_contract import fingerprint


def generate_news_events(
    records: tuple[RetainedEventExcerpt, ...],
    *,
    owner_user_id: str,
    product_request_id: str,
    synthetic: bool,
    analysis_id: UUID,
    client: OpenAIClient,
    model: str,
    clock: Callable[[], datetime],
    check: Callable[[], None],
    cost: ResearchCostPolicy | None = None,
    subjects: tuple[EventSubject, ...] = (),
) -> NewsEventArtifact:
    """Research once, independently review once, then validate exact role closure.

    The product caller must supply admitted, metered transport and current
    authority checks. These local ceilings do not authorize or budget new stages.
    There is no runtime integration, unmetered client construction, browsing,
    automatic repair, retry, source acquisition or report publication here.
    """
    check()
    source_limit, review_limit = news_input_limits(cost)
    if cost is not None and (cost.model != model or cost.synthetic != synthetic):
        raise ValueError("News capacity differs from its bound execution policy.")
    require_event_inventory(records)
    researcher_prompt, _ = event_prompt_names(records, semantic=bool(subjects))
    role_version: Literal["news-agents-v1", "news-agents-v2", "news-agents-v3"] = (
        "news-agents-v3"
        if subjects
        else "news-agents-v2"
        if has_official_pages(records)
        else "news-agents-v1"
    )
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
        subjects=subjects,
    )
    if not visible["records"]:
        raise ValueError("No model-permitted news evidence supports event research.")
    source_text = json.dumps(visible, ensure_ascii=False, separators=(",", ":"))
    if len(source_text.encode("utf-8")) > source_limit:
        raise ValueError("News research input exceeds its bounded byte limit.")
    current()
    draft = _parse(
        client,
        model=model,
        instructions=_load_prompt(researcher_prompt),
        input_text=source_text,
        text_format=NewsEventDraft,
        expected_type=NewsEventDraft,
        stage="news event research",
    )
    return review_news_draft(
        ordered,
        draft,
        owner_user_id=owner_user_id,
        product_request_id=product_request_id,
        synthetic=synthetic,
        analysis_id=analysis_id,
        client=client,
        model=model,
        clock=clock,
        check=current,
        review_limit=review_limit,
        subjects=subjects,
        researcher=NewsRoleReceipt(
            role="events_researcher",
            version=role_version,
            input_sha256=fingerprint(visible),
            output_sha256=fingerprint(draft.model_dump(mode="json")),
            evidence_ids=tuple(
                row.evidence_id for row in ordered if row.use.model_text
            ),
        ),
    )


def review_news_draft(
    records: tuple[RetainedEventExcerpt, ...],
    draft: NewsEventDraft,
    *,
    owner_user_id: str,
    product_request_id: str,
    synthetic: bool,
    analysis_id: UUID,
    client: OpenAIClient,
    model: str,
    clock: Callable[[], datetime],
    check: Callable[[], None],
    review_limit: int,
    subjects: tuple[EventSubject, ...],
    researcher: NewsRoleReceipt,
    expected_manifest_sha256: str | None = None,
) -> NewsEventArtifact:
    """Review one draft using the caller's admitted transport and research receipt."""
    check()
    _, reviewer_prompt = event_prompt_names(records, semantic=bool(subjects))
    ordered = tuple(sorted(records, key=lambda record: record.sha256))
    reviewed = event_review_input(
        ordered,
        draft,
        owner_user_id=owner_user_id,
        product_request_id=product_request_id,
        synthetic=synthetic,
        now=clock(),
        subjects=subjects,
    )
    review_text = json.dumps(reviewed, ensure_ascii=False, separators=(",", ":"))
    if len(review_text.encode("utf-8")) > review_limit:
        raise ValueError("News review input exceeds its bounded byte limit.")
    if (
        expected_manifest_sha256 is not None
        and fingerprint(reviewed) != expected_manifest_sha256
    ):
        raise ValueError("Review input differs from the authorized manifest.")
    check()
    review_type = NewsSemanticReview if subjects else NewsEventReview
    review = _parse(
        client,
        model=model,
        instructions=_load_prompt(reviewer_prompt),
        input_text=review_text,
        text_format=review_type,
        expected_type=review_type,
        stage="independent news evidence review",
    )
    check()
    ids = tuple(record.evidence_id for record in ordered if record.use.model_text)
    return NewsEventArtifact(
        schema_version="news-event-artifact-v3"
        if subjects
        else "news-event-artifact-v2"
        if has_official_pages(records)
        else "news-event-artifact-v1",
        subjects=subjects,
        analysis_id=f"news-{analysis_id.hex}",
        owner_user_id=owner_user_id,
        product_request_id=product_request_id,
        synthetic=synthetic,
        generated_at=clock(),
        records=ordered,
        draft=draft,
        review=review,
        review_number_rule="quoted-half-price-v1"
        if subjects
        and any(row.reason.mentions_half_price() for row in review.decisions)
        else None,
        roles=(
            researcher,
            NewsRoleReceipt(
                role="evidence_reviewer",
                version=researcher.version,
                input_sha256=fingerprint(reviewed),
                output_sha256=fingerprint(review.model_dump(mode="json")),
                evidence_ids=ids,
            ),
        ),
    )
