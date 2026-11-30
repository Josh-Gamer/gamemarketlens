"""Reader projections from already validated typed owners; no research or parsing."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, localcontext

from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.evidence_copy import evidence_text
from game_market_intel.publication.igdb import release_dates
from game_market_intel.publication.igdb_metadata import metadata_items as igdb_metadata
from game_market_intel.publication.steam_purchase import purchase_offer_text
from game_market_intel.publication.wikidata import publication_dates
from game_market_intel.publication.wikidata_metadata import metadata_items
from game_market_intel.research_reports.joint_contract import JointFact
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.original_report_language import (
    source_matches_language,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.sources.itad_projection import ItadOffer
from game_market_intel.sources.opencritic_critic import OpenCriticReview

STRUCTURED_KINDS = frozenset({"critic_entry", "critic_metric", "offer", "steam_offer"})
METRICS = {
    "/top_critic_average": ("top_critic_average", "Top Critic Average", " / 100"),
    "/all_numeric_review_average": (
        "all_numeric_review_average",
        "All numeric review average",
        " / 100",
    ),
    "/critics_recommend_percent": (
        "critics_recommend_percent",
        "Critics recommend",
        "%",
    ),
}


def shown(value: object | None, *, language: ReportLanguage | None = None) -> str:
    return evidence_text(language, "unknown") if value is None else str(value)


def rounded(
    value: Decimal | None, places: int = 1, *, language: ReportLanguage | None = None
) -> str:
    if value is None:
        return evidence_text(language, "unknown")
    with localcontext() as context:
        context.prec = 40
        return format(
            value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP), "f"
        )


def critic_metric_text(text: str, metrics: tuple[Decimal, ...]) -> str:
    """Round only numbers matching retained critic aggregates in reader prose.

    Match the saved decimal or its floating-point spelling, never unrelated
    numbers, identifiers or original evidence. Stored wording remains unchanged.
    """

    def replace(match: re.Match[str]) -> str:
        number = Decimal(match[0])
        if any(abs(number - metric) <= Decimal("0.0000000001") for metric in metrics):
            return rounded(number, 2)
        return match[0]

    return re.sub(
        r"(?<![A-Za-z0-9_./-])[0-9]+\.[0-9]{3,}(?![A-Za-z0-9_.])", replace, text
    )


def critic_owner(value: JointReportExport, fact: JointFact) -> OpenCriticReview | None:
    if (
        fact.kind != "critic_entry"
        or fact.stream != "opencritic"
        or not value.critic_evidence
    ):
        return None
    return next(
        (
            row
            for i, row in enumerate(value.critic_evidence.projection.reviews)
            if fact.locator == f"/reviews/{i}"
        ),
        None,
    )


def offer_owner(value: JointReportExport, fact: JointFact) -> ItadOffer | None:
    if fact.kind != "offer" or fact.stream != "itad" or not value.pricing:
        return None
    return next(
        (
            row
            for i, row in enumerate(value.pricing.offers)
            if fact.locator == f"/offers/{i}"
        ),
        None,
    )


def critic_text(
    row: OpenCriticReview,
    *,
    eligible: bool,
    translated_excerpt: str | None = None,
    language: ReportLanguage | None = None,
) -> str:
    if translated_excerpt is not None and (not eligible or row.snippet is None):
        raise ValueError("Translation requires its retained critic excerpt.")
    scale = (
        row.score_format_short_name
        or row.score_format_name
        or evidence_text(language, "scale_unknown")
    )
    # Recognize only complete supplier verdict templates; metadata is unchanged.
    # score_base remains a conversion factor, never an inferred denominator.
    placeholder = re.fullmatch(
        r"x(?:\.(?:x+|5))?\s*(/\s*\d+(?:\.\d+)?(?:\s+stars)?|%)", scale
    )
    verdict = shown(row.original_numeric_score, language=language) + " " + scale
    if placeholder is not None and row.original_numeric_score is not None:
        suffix = placeholder[1]
        separator = "" if suffix == "%" else " "
        verdict = str(row.original_numeric_score) + separator + suffix
    if not eligible or row.snippet is None:
        excerpt = evidence_text(language, "no_excerpt")
    elif language is not None and source_matches_language(row.language, language):
        excerpt = row.snippet
    elif translated_excerpt is not None:
        excerpt = translated_excerpt
    elif language in ("zh-CN", "zh-TW"):
        excerpt = evidence_text(language, "original_excerpt_in_appendix")
    else:
        excerpt = row.snippet
    return (
        excerpt
        + "\n"
        + evidence_text(
            language,
            "critic_detail",
            verdict=verdict,
            normalized=rounded(row.normalized_score, language=language),
            published=shown(row.published_date, language=language),
            platforms=", ".join(row.platforms or ())
            or evidence_text(language, "unknown"),
            review_language=shown(row.language, language=language),
        )
    )


def critic_exact(row: OpenCriticReview) -> str:
    return (
        f"Outlet ID: {row.outlet_id}; outlet: {row.outlet_name}. "
        f"Original numeric verdict (exact): {shown(row.original_numeric_score)}; "
        f"format: {shown(row.score_format_name)}; "
        f"short format: {shown(row.score_format_short_name)}. "
        f"Normalized score (exact): {shown(row.normalized_score)} / 100. "
        f"Supplier score_base: {shown(row.score_base)} "
        "(conversion factor, not the original denominator); "
        f"score_decimals: {shown(row.score_decimals)}; numeric: {shown(row.numeric)}. "
        f"Recommendation signal: {shown(row.recommendation_signal)}; "
        f"supplier page band: {row.band}. Original URL: {row.external_url}"
    )


def offer_text(offer: ItadOffer, *, language: ReportLanguage | None = None) -> str:
    return evidence_text(
        language,
        "offer_detail",
        currency=offer.price.currency,
        price=rounded(offer.price.amount, 2),
        regular_currency=offer.regular.currency,
        regular=rounded(offer.regular.amount, 2),
        discount=str(offer.cut),
        drm=", ".join(d.name for d in offer.drm)
        or evidence_text(language, "unspecified"),
        platforms=", ".join(p.name for p in offer.platforms),
        observed=reader_timestamp(offer.timestamp),
        expiry=reader_timestamp(offer.expiry)
        if offer.expiry
        else evidence_text(language, "unknown"),
    )


def offer_exact(offer: ItadOffer) -> str:
    drm = ", ".join(f"{d.id}: {d.name}" for d in offer.drm) or "None"
    platforms = ", ".join(f"{p.id}: {p.name}" for p in offer.platforms)
    return (
        f"Shop ID: {offer.shop.id}; shop: {offer.shop.name}; country: US. "
        f"Exact price: {offer.price.amount} {offer.price.currency}; "
        f"exact regular price: {offer.regular.amount} {offer.regular.currency}; "
        f"amountInt / regular amountInt: {offer.price.amountInt} / "
        f"{offer.regular.amountInt}; supplier scale unspecified. "
        f"DRM IDs/names: {drm}; platform IDs/names: {platforms}. "
        f"Original URL: {offer.url}"
    )


def critic_metric_detail(
    value: JointReportExport, fact: JointFact, language: ReportLanguage | None
) -> str | None:
    metric = METRICS.get(fact.locator)
    if (
        fact.kind != "critic_metric"
        or fact.stream != "opencritic"
        or value.critic_evidence is None
        or metric is None
    ):
        return None
    name, _, unit = metric
    number: Decimal | None = getattr(value.critic_evidence.projection, name)
    display = rounded(number, 2, language=language) + (
        unit if number is not None else ""
    )
    return evidence_text(
        language, "metric_detail", label=evidence_text(language, name), display=display
    )


def reader_text(
    value: JointReportExport,
    fact: JointFact,
    *,
    exact: bool = False,
    technical_fields: bool = True,
) -> str:
    include_fields = exact and technical_fields
    language = (
        None
        if exact
        else value.reader_language
        or (value.presentation.language if value.presentation else None)
    )
    if metadata := igdb_metadata(value, fact, language=language):
        return fact.statement if exact else metadata
    dates = publication_dates(value, fact, language=language) or release_dates(
        value, fact, language=language
    )
    if dates:
        return fact.statement if exact else dates
    if language in ("zh-CN", "zh-TW") and (
        fact.stream == "wikidata"
        and fact.kind == "metadata"
        and fact.locator == "json:wikidata_game_profile_source_v1#/statement_contexts"
    ):
        return metadata_items(value, fact, language=language) or evidence_text(
            language, "original_metadata_in_appendix"
        )
    if row := critic_owner(value, fact):
        return (
            f"{row.outlet_name}: "
            + critic_text(row, eligible=True, language=language)
            + (
                "\nExact stored critic data: " + critic_exact(row)
                if include_fields
                else ""
            )
        )
    if fact.kind == "steam_offer" and value.steam_purchase is not None:
        for index, product in enumerate(value.steam_purchase.catalog.offers):
            if fact.locator == f"/purchase_options/offers/{index}":
                return purchase_offer_text(product, language) + (
                    "\nExact stored purchase data: " + fact.statement
                    if include_fields
                    else ""
                )
    if itad_offer := offer_owner(value, fact):
        return (
            f"{itad_offer.shop.name}: "
            + offer_text(itad_offer, language=language)
            + evidence_text(language, "offer_note")
            + (
                "\nExact stored offer data: " + offer_exact(itad_offer)
                if include_fields
                else ""
            )
        )
    if metric := critic_metric_detail(value, fact, language):
        return fact.statement if exact else metric
    if fact.kind in STRUCTURED_KINDS:
        return evidence_text(
            language, "structured_limit", fact=fact.fact_id, locator=fact.locator
        )
    return fact.statement
