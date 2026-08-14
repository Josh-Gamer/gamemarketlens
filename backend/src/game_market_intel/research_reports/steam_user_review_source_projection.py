"""Public-safe Source Records and private segments for Steam review strata."""

from __future__ import annotations

from datetime import datetime

from pydantic import AnyHttpUrl, TypeAdapter

from game_market_intel.research_reports.ids import (
    content_sha256,
    create_source_id_from_components,
)
from game_market_intel.research_reports.models import (
    FactType,
    ResearchObject,
    SourceRecord,
    ValidatedSourceMaterial,
)
from game_market_intel.research_reports.source_projection import (
    UnstructuredTextSegment,
    ValidatedSteamUserReviewProjectedSourceMaterial,
)
from game_market_intel.sources.steam_user_reviews import (
    SteamUserReviewStratumProjectionV1,
)

_URL_ADAPTER: TypeAdapter[AnyHttpUrl] = TypeAdapter(AnyHttpUrl)

_SOURCE_TYPES = {
    ("english", "positive"): "steam_user_reviews_recent_english_positive",
    ("english", "negative"): "steam_user_reviews_recent_english_negative",
    (
        "schinese",
        "positive",
    ): "steam_user_reviews_recent_simplified_chinese_positive",
    (
        "schinese",
        "negative",
    ): "steam_user_reviews_recent_simplified_chinese_negative",
}
_COUNT_WORDS = {0: "No", 1: "One", 2: "Two", 3: "Three", 4: "Four"}


def _utc_text(value: datetime | None) -> str:
    return value.isoformat().replace("+00:00", "Z") if value is not None else "none"


def build_steam_user_review_validated_material(
    research_object: ResearchObject,
    projection: SteamUserReviewStratumProjectionV1,
) -> ValidatedSteamUserReviewProjectedSourceMaterial:
    """Build one count-only public record plus request-scoped item segments."""

    content_text = projection.canonical_content_text()
    digest = content_sha256(content_text)
    source_type = _SOURCE_TYPES[(projection.language_code, projection.polarity)]
    provider_source_id = (
        f"{projection.steam_app_id}:{projection.language_code}:{projection.polarity}"
    )
    source_id = create_source_id_from_components(
        research_object,
        source_key=source_type,
        canonical_url=projection.request_url,
        provider_source_id=provider_source_id,
        content_digest=digest,
    )
    count = projection.counts.projected_count
    safe_excerpt = (
        f"{_COUNT_WORDS[count]} recent {projection.display_language} "
        f"{projection.polarity} Steam review{' was' if count == 1 else 's were'} "
        "included in the bounded analysis sample."
    )
    source_record = SourceRecord(
        source_id=source_id,
        research_object_id=research_object.research_object_id,
        research_object_revision=research_object.revision,
        source_family="player_feedback",
        source_type=source_type,
        source_label=(
            f"Recent {projection.display_language} {projection.polarity} "
            "Steam review sample"
        ),
        canonical_url=_URL_ADAPTER.validate_python(projection.request_url),
        provider_source_id=provider_source_id,
        retrieved_at=projection.retrieved_at,
        published_at=None,
        language=projection.display_language,
        platform="Steam",
        region=None,
        time_scope=(
            "Fixed recent bounded Steam review sample for the current request; "
            f"received={projection.counts.received_count}; "
            f"eligible_unique={projection.counts.eligible_count}; "
            f"projected={projection.counts.projected_count}; "
            "oldest_projected_at="
            f"{_utc_text(projection.counts.oldest_projected_at)}; "
            "newest_projected_at="
            f"{_utc_text(projection.counts.newest_projected_at)}"
        ),
        attribution=(
            "Valve-hosted Steam User Reviews user-generated content. Language is "
            "provider metadata and does not identify nationality, residence, or market."
        ),
        reuse_note=(
            "Non-representative fixed recent sample with exact-text deduplication; "
            "no prevalence or market inference is supported. Only aggregate counts "
            "and paraphrased facts are public; raw reviews and reviewer identity are "
            "not retained."
        ),
        content_sha256=digest,
        safe_excerpt=safe_excerpt,
    )
    allowed_fact_types: tuple[FactType, ...] = (
        ("strength_signal", "player_feedback_signal")
        if projection.polarity == "positive"
        else ("weakness_signal", "player_feedback_signal")
    )
    return ValidatedSteamUserReviewProjectedSourceMaterial(
        material=ValidatedSourceMaterial(
            source_record=source_record,
            content_text=content_text,
        ),
        structured_projection=projection,
        limitation_events=(),
        unstructured_segments=tuple(
            UnstructuredTextSegment(
                source_id=source_id,
                locator=item.locator,
                segment_kind="steam_review",
                text=item.text,
                allowed_fact_types=allowed_fact_types,
                allowed_classifications=("quotation_summary",),
                maximum_facts=5,
            )
            for item in projection.items
        ),
    )
