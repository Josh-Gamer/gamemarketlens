"""Recognize the saved exact Wikidata-to-IGDB-and-OpenCritic identity chain."""

from __future__ import annotations

from collections.abc import Iterable

from game_market_intel.research_reports.edition_base import EditionBase
from game_market_intel.research_reports.joint_contract import JointBinding, JointScope


def wikidata_critic_cross_id(
    bindings: Iterable[JointBinding],
    igdb_id: str | None,
    *,
    base: EditionBase | None = None,
) -> bool:
    rows = {binding.stream: binding for binding in bindings}
    wiki, critic = rows.get("wikidata"), rows.get("opencritic")
    if wiki is None or critic is None:
        return False
    if wiki.method == "canonical_wikidata":
        return (
            wiki.evidence_references == (f"wikidata:{wiki.provider_id}/P31:Q7889",)
            and critic.method == "official_cross_id"
            and critic.evidence_references
            == (f"wikidata:{wiki.provider_id}/opencritic:{critic.provider_id}",)
        )
    if igdb_id is None:
        return False
    edge = f"wikidata:{wiki.provider_id}/igdb:{igdb_id}"
    prefix = base.evidence_references if base is not None else ()
    return (
        wiki.method == critic.method == "official_cross_id"
        and (
            base is None
            or (
                igdb_id == str(base.igdb_id)
                and wiki.selected_title == critic.selected_title == base.title
                and set(prefix).issubset(wiki.evidence_references)
            )
        )
        and (
            edge in wiki.evidence_references
            or f"igdb:{igdb_id}/wikidata:{wiki.provider_id}" in wiki.evidence_references
        )
        and critic.evidence_references
        == (
            *prefix,
            edge,
            f"wikidata:{wiki.provider_id}/opencritic:{critic.provider_id}",
        )
    )


def verified_base_steam_cross_id(
    scope: JointScope, additional_bindings: tuple[JointBinding, ...] = ()
) -> bool:
    """Exact independently selected base game; no edition or title-only inference."""
    if (
        scope.research_object.canonical_source != "IGDB"
        or scope.edition_base is not None
        or scope.steam_edition is not None
    ):
        return False
    rows: dict[str, JointBinding] = {}
    for row in (*scope.bindings, *additional_bindings):
        if row.stream in rows and rows[row.stream] != row:
            return False
        rows[row.stream] = row
    igdb = rows.get("igdb")
    steam = rows.get("steam_store") or rows.get("steam_reviews")
    if (
        igdb is None
        or steam is None
        or igdb.method != "canonical_igdb"
        or igdb.provider_id != scope.research_object.canonical_source_id
        or igdb.game_type != "base_game"
        or igdb.edition != "base_game"
        or igdb.evidence_references != (f"igdb:{igdb.provider_id}",)
        or steam.method != "official_cross_id"
        or steam.edition != "base_game"
        or steam.evidence_references
        != (f"igdb:{igdb.provider_id}/steam:{steam.provider_id}",)
        or any(
            row.stream in {"igdb", "steam_store", "steam_reviews"}
            and row.reason == "identity_conflict"
            for row in scope.binding_exclusions
        )
    ):
        return False
    pair = rows.get("steam_reviews")
    return pair is None or (
        pair.provider_id == steam.provider_id
        and pair.method == steam.method
        and pair.evidence_references == steam.evidence_references
    )


def steam_critic_cross_id(scope: JointScope) -> bool:
    """A saved critic edge must complete the independently verified Steam chain."""
    if not verified_base_steam_cross_id(scope):
        return False
    rows = {row.stream: row for row in scope.bindings}
    steam = rows.get("steam_store") or rows.get("steam_reviews")
    critic = rows.get("opencritic")
    return (
        steam is not None
        and critic is not None
        and critic.method == "official_cross_id"
        and critic.evidence_references
        == (f"steam:{steam.provider_id}/opencritic:{critic.provider_id}",)
    )
