"""Retain a fresh same-AppID catalog label without changing game subjects."""

from __future__ import annotations

from game_market_intel.research_reports.joint_contract import JointBinding, JointScope
from game_market_intel.sources.source_title_aliases import retained_title_aliases
from game_market_intel.sources.steam_catalog_title import same_app_catalog_title


def can_reconcile_catalog_title(scope: JointScope, steam: JointBinding) -> bool:
    selected = scope.canonical_binding
    return (
        selected.stream == "igdb"
        and selected.game_type in {"base_game", "unknown"}
        and selected.edition == "base_game"
        and scope.steam_edition is None
        and scope.edition_base is None
        and steam.stream == "steam_store"
        and steam.method == "official_cross_id"
        and steam.evidence_references
        == (f"igdb:{selected.provider_id}/steam:{steam.provider_id}",)
    )


def retain_steam_catalog_title(scope: JointScope) -> JointScope:
    store = next((b for b in scope.bindings if b.stream == "steam_store"), None)
    price = next((b for b in scope.bindings if b.stream == "itad"), None)
    if (
        store is None
        or price is None
        or not can_reconcile_catalog_title(scope, store)
        or price.method != "official_cross_id"
        or price.selected_title is None
        or price.evidence_references
        != (f"steam:{store.provider_id}/itad:{price.provider_id}",)
        or not same_app_catalog_title(
            price.selected_title, store.selected_title or scope.research_object.title
        )
    ):
        return scope
    # Keep both original catalog subjects and the native label. Existing evidence
    # references stay identical for Store/Reviews; ITAD retains the exact reverse
    # edge. The saved scope digest covers both bindings and the bounded alias.
    aliases = retained_title_aliases(
        (price.selected_title, *store.verified_title_aliases)
    )
    if aliases == store.verified_title_aliases:
        return scope
    return JointScope.model_validate(
        {
            **scope.model_dump(),
            "bindings": tuple(
                {**b.model_dump(), "verified_title_aliases": aliases}
                if b.stream == "steam_store"
                else b.model_dump()
                for b in scope.bindings
            ),
        }
    )
