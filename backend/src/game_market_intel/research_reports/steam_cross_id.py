"""Recognize an independently verified Wikidata-to-Steam identity chain."""

from __future__ import annotations

from collections.abc import Iterable

from game_market_intel.research_reports.edition_base import EditionBase
from game_market_intel.research_reports.joint_contract import JointBinding


def wikidata_steam_cross_id(
    bindings: Iterable[JointBinding],
    igdb_id: str | None,
    *,
    base: EditionBase | None = None,
) -> bool:
    rows = {binding.stream: binding for binding in bindings}
    wiki = rows.get("wikidata")
    steam = rows.get("steam_store") or rows.get("steam_reviews")
    if wiki is None or steam is None or steam.method != "official_cross_id":
        return False
    pair = rows.get("steam_reviews")
    if pair is not None and (
        pair.provider_id != steam.provider_id
        or pair.method != steam.method
        or pair.evidence_references != steam.evidence_references
    ):
        return False
    edge = f"wikidata:{wiki.provider_id}/steam:{steam.provider_id}"
    if wiki.method == "canonical_wikidata":
        return wiki.evidence_references == (
            f"wikidata:{wiki.provider_id}/P31:Q7889",
        ) and steam.evidence_references == (edge,)
    if igdb_id is None:
        return False
    identity = f"wikidata:{wiki.provider_id}/igdb:{igdb_id}"
    prefix = base.evidence_references if base is not None else ()
    return (
        wiki.method == "official_cross_id"
        and (
            base is None
            or (
                igdb_id == str(base.igdb_id)
                and wiki.selected_title == steam.selected_title == base.title
                and set(prefix).issubset(wiki.evidence_references)
            )
        )
        and (
            identity in wiki.evidence_references
            or f"igdb:{igdb_id}/wikidata:{wiki.provider_id}" in wiki.evidence_references
        )
        and steam.evidence_references == (*prefix, identity, edge)
    )
