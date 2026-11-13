"""Shared event input while retaining Steam and official-page provenance."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import Field, TypeAdapter

from game_market_intel.research_reports.news_evidence import (
    RetainedNewsExcerpt,
    news_model_input,
)
from game_market_intel.research_reports.official_web_evidence import (
    RetainedOfficialWebExcerpt,
)
from game_market_intel.sources.official_web_request import WEB_EXTRACT_PAGES
from game_market_intel.sources.steam_news import NEWS_ITEMS

type RetainedEventExcerpt = Annotated[
    RetainedNewsExcerpt | RetainedOfficialWebExcerpt, Field(discriminator="version")
]
EVENT_EXCERPT: TypeAdapter[RetainedEventExcerpt] = TypeAdapter(RetainedEventExcerpt)
MAX_EVENT_RECORDS = NEWS_ITEMS + WEB_EXTRACT_PAGES


def has_official_pages(records: tuple[RetainedEventExcerpt, ...]) -> bool:
    return any(isinstance(row, RetainedOfficialWebExcerpt) for row in records)


def require_event_inventory(records: tuple[RetainedEventExcerpt, ...]) -> None:
    if (
        len(records) > MAX_EVENT_RECORDS
        or sum(isinstance(row, RetainedNewsExcerpt) for row in records) > NEWS_ITEMS
        or sum(isinstance(row, RetainedOfficialWebExcerpt) for row in records)
        > WEB_EXTRACT_PAGES
    ):
        raise ValueError("Event evidence exceeds its bounded manifest inventory.")


def event_subject(record: RetainedEventExcerpt) -> str:
    if isinstance(record, RetainedNewsExcerpt):
        return record.request.subject_id
    return record.request.search.scope.subject_id


def event_excerpt(record: RetainedEventExcerpt) -> str:
    if isinstance(record, RetainedNewsExcerpt):
        return record.item.excerpt
    assert record.page.excerpt is not None
    return record.page.excerpt


def event_url(record: RetainedEventExcerpt) -> str:
    if isinstance(record, RetainedNewsExcerpt):
        return record.item.url
    return record.page.candidate.url


def event_text_hashes(record: RetainedEventExcerpt) -> tuple[str, str]:
    if isinstance(record, RetainedNewsExcerpt):
        return record.item.excerpt_sha256, record.item.received_content_sha256
    assert record.page.excerpt_sha256 is not None
    assert record.page.received_content_sha256 is not None
    return record.page.excerpt_sha256, record.page.received_content_sha256


def event_truncated(record: RetainedEventExcerpt) -> bool:
    if isinstance(record, RetainedNewsExcerpt):
        return record.item.locally_truncated
    return record.page.locally_truncated


def event_prompt_names(
    records: tuple[RetainedEventExcerpt, ...], *, semantic: bool = False
) -> tuple[str, str]:
    suffix = "v3" if semantic else "v2" if has_official_pages(records) else "v1"
    return f"news_events_{suffix}.txt", f"news_review_{suffix}.txt"


def event_model_input(
    records: tuple[RetainedEventExcerpt, ...], *, owner_user_id: str, now: datetime
) -> tuple[dict[str, object], ...]:
    """Exact excerpts only; no search snippets or inferred publisher/event dates."""
    require_event_inventory(records)
    if (
        len({row.evidence_id for row in records}) != len(records)
        or len({row.use.product_request_id for row in records}) > 1
        or len({row.use.synthetic for row in records}) > 1
    ):
        raise ValueError("Event evidence contains duplicate or mixed owned inputs.")
    values: list[dict[str, object]] = []
    for record in records:
        record.require_retained(owner_user_id, now)
        if not record.use.model_text:
            continue
        if isinstance(record, RetainedNewsExcerpt):
            values.extend(
                news_model_input((record,), owner_user_id=owner_user_id, now=now)
            )
            continue
        page = record.page
        values.append(
            {
                "evidence": record.evidence(owner_user_id, now).model_dump(mode="json"),
                "publication": {
                    "publication_id": record.publication_id,
                    "published_at": None,
                    "occurred_at": None,
                    "planned_for": None,
                    "updated_at": None,
                    "title": page.candidate.title,
                    "title_origin": "unverified_discovery_metadata",
                    "author": None,
                    "feed_name": None,
                    "publisher_verified": False,
                    "subject_relevance": "requires_content_review",
                    "reported_url_kind": "external",
                    "reading_extent": "provider_extracted_excerpt",
                    "locally_truncated": page.locally_truncated,
                    "source_locator": f"/pages/{page.candidate.ordinal}/excerpt",
                    "response_sha256": record.response_sha256,
                    "capture_extent": record.capture_extent,
                },
            }
        )
    return tuple(values)
