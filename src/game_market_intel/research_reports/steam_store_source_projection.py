"""Trusted-material and segment projection for one Steam Store page."""

from __future__ import annotations

from pydantic import AnyHttpUrl, TypeAdapter

from game_market_intel.research_reports.ids import (
    content_sha256,
    create_source_id_from_components,
)
from game_market_intel.research_reports.models import (
    ResearchObject,
    SourceRecord,
    ValidatedSourceMaterial,
)
from game_market_intel.research_reports.source_projection import (
    STEAM_ABOUT_TEXT_LOCATOR,
    STEAM_SHORT_DESCRIPTION_LOCATOR,
    UnstructuredTextSegment,
    ValidatedSteamStoreProjectedSourceMaterial,
)
from game_market_intel.sources.steam_store_html import (
    SteamStoreProductPageProjectionV1,
)

_URL_ADAPTER: TypeAdapter[AnyHttpUrl] = TypeAdapter(AnyHttpUrl)

STEAM_SOURCE_ATTRIBUTION = (
    "Steam Store — Valve-hosted product page. The product copy is "
    "developer/publisher-controlled Store marketing material."
)
STEAM_SOURCE_REUSE_NOTE = (
    "Experimental local HTML acquisition under the product owner's accepted "
    "unresolved automation/reuse risk. Technical availability is not Valve "
    "permission. Store copy is marketing material, not independent verification, "
    "player sentiment, or market-performance evidence. Only a bounded attributed "
    "excerpt and bounded fact summaries are public; raw HTML and complete product "
    "copy are not retained or exported."
)


def _public_excerpt(value: str) -> str:
    """Represent a strict, deterministic non-complete prefix within 200/800."""

    prefix = value[:199]
    if len(prefix) == len(value):
        prefix = value[:-1]
    while prefix and len((prefix + "…").encode("utf-8", "strict")) > 800:
        prefix = prefix[:-1]
    return (prefix + "…") if prefix else "…"


def build_steam_store_validated_material(
    research_object: ResearchObject,
    projection: SteamStoreProductPageProjectionV1,
) -> ValidatedSteamStoreProjectedSourceMaterial:
    content_text = projection.canonical_content_text()
    digest = content_sha256(content_text)
    source_id = create_source_id_from_components(
        research_object,
        source_key="steam-store-product-page",
        canonical_url=projection.canonical_source_url,
        provider_source_id=str(projection.steam_app_id),
        content_digest=digest,
    )
    source_record = SourceRecord(
        source_id=source_id,
        research_object_id=research_object.research_object_id,
        research_object_revision=research_object.revision,
        source_family="official_product_page",
        source_type="steam_store_app_page",
        source_label=f"Steam Store product page — {projection.validated_title}",
        canonical_url=_URL_ADAPTER.validate_python(projection.canonical_source_url),
        provider_source_id=str(projection.steam_app_id),
        retrieved_at=projection.retrieved_at,
        published_at=None,
        language=projection.observed_language,
        platform=None,
        region=None,
        time_scope="Current run-time Steam Store product-page snapshot",
        attribution=STEAM_SOURCE_ATTRIBUTION,
        reuse_note=STEAM_SOURCE_REUSE_NOTE,
        content_sha256=digest,
        safe_excerpt=_public_excerpt(projection.short_description),
    )
    material = ValidatedSourceMaterial(
        source_record=source_record,
        content_text=content_text,
    )
    return ValidatedSteamStoreProjectedSourceMaterial(
        material=material,
        structured_projection=projection,
        limitation_events=projection.projection_limitation_events,
        unstructured_segments=(
            UnstructuredTextSegment(
                source_id=source_id,
                locator=STEAM_SHORT_DESCRIPTION_LOCATOR,
                segment_kind="steam_short_description",
                text=projection.short_description,
                allowed_fact_types=("product_positioning",),
                allowed_classifications=("quotation_summary",),
                maximum_facts=1,
            ),
            UnstructuredTextSegment(
                source_id=source_id,
                locator=STEAM_ABOUT_TEXT_LOCATOR,
                segment_kind="steam_about",
                text=projection.about_text,
                allowed_fact_types=("product_positioning", "core_experience"),
                allowed_classifications=("quotation_summary",),
                maximum_facts=3,
            ),
        ),
    )
