"""Human-readable rendering of typed offers and critic facts; originals stay exact."""

from __future__ import annotations

import json
from datetime import timedelta

from game_market_intel.publication.steam_purchase import purchase_offer_text
from game_market_intel.research_reports.joint_contract import JointFact
from game_market_intel.research_reports.selected_igdb_wikidata_export import (
    _table_cell_literal,
)
from game_market_intel.sources.itad_projection import ItadSnapshot
from game_market_intel.sources.steam_purchase import SteamPurchaseOffer


def plain(value: str) -> str:
    return _table_cell_literal(value)


def fact_text(fact: JointFact) -> str:
    if fact.kind == "steam_offer":
        return purchase_offer_text(
            SteamPurchaseOffer.model_validate_json(fact.statement)
        )
    if fact.kind == "offer":
        row = json.loads(fact.statement)
        return (
            f"{row['shop']['name']}: {row['price']['amount']} "
            f"{row['price']['currency']}; observed {row['timestamp']}."
        )
    if fact.kind == "critic_entry":
        row = json.loads(fact.statement)
        return f"{row['outlet_name']}: “{row['snippet']}”"
    return fact.statement


def render_prices(snapshot: ItadSnapshot, *, selected_product: bool = False) -> str:
    product = "selected Windows product" if selected_product else "Windows base game"
    lines = [
        f"ITAD catalog mapping; US / USD / {product}; Steam 61 and GOG 35.",
        "Catalog mapping does not independently verify equivalent shop SKUs or "
        "editions. Supplier precision and affiliate URLs are preserved.",
        "No currency conversion, price ranking or checkout guarantee. "
        "Reopening does not refresh prices.",
        "Retrieved: " + snapshot.retrieved_at.isoformat() + ".",
    ]
    for offer in snapshot.offers:
        lines.extend(
            [
                "",
                "### " + plain(offer.shop.name),
                "",
                f"- Current price: {offer.price.amount} {offer.price.currency}.",
                f"- Regular price: {offer.regular.amount} {offer.regular.currency}.",
                f"- Supplier discount: {offer.cut}%.",
                f"- amountInt / regular amountInt: {offer.price.amountInt} / "
                f"{offer.regular.amountInt}; supplier scale is unspecified.",
                "- DRM: "
                + plain(", ".join(d.name for d in offer.drm) or "Unspecified"),
                "- Platforms: " + plain(", ".join(p.name for p in offer.platforms)),
                "- Supplier timestamp: " + offer.timestamp.isoformat(),
                "- Expiry: "
                + (offer.expiry.isoformat() if offer.expiry is not None else "Unknown"),
                f"- [Original offer](<{offer.url}>)",
            ]
        )
        if snapshot.retrieved_at - offer.timestamp > timedelta(days=7):
            lines.append(
                "- Quote is more than seven days older than retrieval; "
                "freshness is not independently verified."
            )
    for omission in snapshot.omissions:
        lines.append(f"- Excluded shop {omission.shop_id}: {omission.reason}.")
    return "\n".join(lines)
