"""Reader projections from already validated typed owners; no research or parsing."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, localcontext

from game_market_intel.publication.igdb import release_dates
from game_market_intel.publication.wikidata import publication_dates
from game_market_intel.research_reports.joint_contract import JointFact
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.sources.itad_projection import ItadOffer
from game_market_intel.sources.opencritic_critic import OpenCriticReview

STRUCTURED_KINDS = frozenset({"critic_entry", "critic_metric", "offer"})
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


def shown(value: object | None) -> str:
    return "Unknown" if value is None else str(value)


def rounded(value: Decimal | None, places: int = 1) -> str:
    if value is None:
        return "Unknown"
    with localcontext() as context:
        context.prec = 40
        return format(
            value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP), "f"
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


def critic_text(row: OpenCriticReview, *, eligible: bool) -> str:
    scale = row.score_format_short_name or row.score_format_name or "scale unknown"
    return (
        (
            row.snippet
            if eligible and row.snippet is not None
            else "No eligible excerpt retained as a fact."
        )
        + "\n"
        + f"Original numeric verdict: {shown(row.original_numeric_score)} {scale}; "
        f"normalized score: {rounded(row.normalized_score)} / 100 "
        "(display rounded to one decimal). "
        f"Published: {shown(row.published_date)}. "
        f"Platforms: {', '.join(row.platforms or ()) or 'Unknown'}. "
        f"Original language: {shown(row.language)}. "
        "Individual author not present in the saved projection; "
        "outlet attribution retained."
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


def offer_text(offer: ItadOffer) -> str:
    return (
        f"Country: US. Offer: {offer.price.currency} {rounded(offer.price.amount, 2)}; "
        f"regular: {offer.regular.currency} {rounded(offer.regular.amount, 2)}; "
        f"supplier discount: {offer.cut}%; voucher: None.\n"
        f"DRM: {', '.join(d.name for d in offer.drm) or 'Unspecified'}. "
        f"Platforms: {', '.join(p.name for p in offer.platforms)}.\n"
        f"Supplier observed: {offer.timestamp.isoformat()}. "
        f"Expiry: {offer.expiry.isoformat() if offer.expiry else 'Unknown'}."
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


def reader_text(
    value: JointReportExport, fact: JointFact, *, exact: bool = False
) -> str:
    dates = publication_dates(value, fact) or release_dates(value, fact)
    if dates:
        return fact.statement if exact else dates
    if row := critic_owner(value, fact):
        return (
            f"{row.outlet_name}: "
            + critic_text(row, eligible=True)
            + ("\nExact stored critic data: " + critic_exact(row) if exact else "")
        )
    if offer := offer_owner(value, fact):
        return (
            f"{offer.shop.name}: "
            + offer_text(offer)
            + " Dated US / USD / Windows offer; no checkout guarantee. "
            "Display rounded to two decimals; see Pricing for terms and limitations."
            + ("\nExact stored offer data: " + offer_exact(offer) if exact else "")
        )
    if (
        fact.kind == "critic_metric"
        and fact.stream == "opencritic"
        and value.critic_evidence
    ):
        metric = METRICS.get(fact.locator)
        if metric:
            name, label, unit = metric
            number: Decimal | None = getattr(value.critic_evidence.projection, name)
            display = rounded(number) + (unit if number is not None else "")
            return (
                fact.statement
                if exact
                else f"OpenCritic {label}: {display}; denominator unknown; "
                "mixed-platform aggregate. Display rounded to one decimal."
            )
    if fact.kind in STRUCTURED_KINDS:
        return (
            "Reader presentation is limited for this saved structured observation. "
            f"Retained ID: {fact.fact_id}; locator: {fact.locator}. "
            "Inspect this fact in Evidence and the canonical JSON/Markdown originals."
        )
    return fact.statement
