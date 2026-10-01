"""Validate retained native identity edges without fetching another supplier."""

from __future__ import annotations

from typing import Literal

from game_market_intel.research_reports.critic_cross_id import wikidata_critic_cross_id
from game_market_intel.research_reports.joint_contract import (
    JointBinding,
    JointScope,
    JointStop,
)

type NativeEdge = Literal["steam", "wikidata", "provider"]


def has_provider_confirmation(scope: JointScope, binding: JointBinding) -> bool:
    selected = scope.research_object
    reference = (
        f"confirmed:{selected.canonical_source.lower()}:{selected.canonical_source_id}"
        f"/{binding.stream}:{binding.provider_id}"
    )
    return (
        binding.method == "author_confirmed_candidate"
        and binding.evidence_references == (reference,)
    )


def native_edge(scope: JointScope, stream: Literal["opencritic", "itad"]) -> NativeEdge:
    bindings = {row.stream: row for row in scope.bindings}
    binding = bindings.get(stream)
    if binding is None or binding.selected_title is None:
        raise JointStop("identity_conflict")
    igdb = bindings.get("igdb")
    if stream == "opencritic" and wikidata_critic_cross_id(
        scope.bindings, igdb.provider_id if igdb is not None else None
    ):
        return "wikidata"
    steam = bindings.get("steam_store") or bindings.get("steam_reviews")
    if (
        binding.method == "official_cross_id"
        and steam is not None
        and binding.evidence_references
        == (f"steam:{steam.provider_id}/{stream}:{binding.provider_id}",)
    ):
        return "steam"
    if has_provider_confirmation(scope, binding):
        return "provider"
    raise JointStop("identity_conflict")
