"""Recognize the saved exact Wikidata-to-IGDB-and-OpenCritic identity chain."""

from __future__ import annotations

from collections.abc import Iterable

from game_market_intel.research_reports.joint_contract import JointBinding


def wikidata_critic_cross_id(
    bindings: Iterable[JointBinding], igdb_id: str | None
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
    return (
        wiki.method == critic.method == "official_cross_id"
        and (
            edge in wiki.evidence_references
            or f"igdb:{igdb_id}/wikidata:{wiki.provider_id}" in wiki.evidence_references
        )
        and critic.evidence_references
        == (edge, f"wikidata:{wiki.provider_id}/opencritic:{critic.provider_id}")
    )
