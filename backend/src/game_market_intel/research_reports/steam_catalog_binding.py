"""Retain a fresh same-AppID catalog label without changing game subjects."""

from __future__ import annotations

from game_market_intel.research_reports.joint_contract import JointBinding, JointScope
from game_market_intel.sources.source_title_aliases import retained_title_aliases
from game_market_intel.sources.steam_catalog_title import same_app_catalog_title


def can_reconcile_catalog_title(scope: JointScope, steam: JointBinding) -> bool:
    selected = scope.canonical_binding
    if (
        selected.stream != "igdb"
        or scope.steam_edition is not None
        or steam.stream != "steam_store"
        or steam.method != "official_cross_id"
    ):
        return False
    base = scope.base_for("steam_store")
    if base is not None:
        return (
            selected.game_type == "version"
            and selected.edition == "selected_edition"
            and base.game_type == "base_game"
            and not base.bundle_members
            and steam.selected_title == base.title
            and steam.evidence_references
            == (
                *base.evidence_references,
                f"igdb:{base.igdb_id}/steam:{steam.provider_id}",
            )
        )
    return (
        scope.edition_base is None
        and selected.game_type in {"base_game", "unknown"}
        and selected.edition == "base_game"
        and steam.evidence_references
        == (f"igdb:{selected.provider_id}/steam:{steam.provider_id}",)
    )


def inherited_price_aliases(scope: JointScope) -> tuple[str, ...]:
    """Reuse only the same proved base product's retained catalog label."""
    store = next((b for b in scope.bindings if b.stream == "steam_store"), None)
    price = next((b for b in scope.bindings if b.stream == "itad"), None)
    base = scope.base_for("steam_store")
    if (
        store is None
        or price is None
        or base is None
        or scope.base_for("itad") != base
        or not can_reconcile_catalog_title(scope, store)
        or price.method != "official_cross_id"
        or price.evidence_references
        != (
            *base.evidence_references,
            f"steam:{store.provider_id}/itad:{price.provider_id}",
        )
    ):
        return ()
    return tuple(
        title
        for title in store.verified_title_aliases
        if same_app_catalog_title(title, base.title)
    )


def retain_steam_catalog_title(
    scope: JointScope,
    catalog_binding: JointBinding | None = None,
) -> JointScope:
    store = next((b for b in scope.bindings if b.stream == "steam_store"), None)
    price = next((b for b in scope.bindings if b.stream == "itad"), None)
    catalog = catalog_binding or price
    base = scope.base_for("steam_store")
    if (
        store is None
        or price is None
        or catalog is None
        or not can_reconcile_catalog_title(scope, store)
        or price.method != "official_cross_id"
        or catalog.stream != "itad"
        or catalog.method != "official_cross_id"
        or catalog.provider_id != price.provider_id
        or catalog.selected_title is None
        or catalog.evidence_references
        != (f"steam:{store.provider_id}/itad:{price.provider_id}",)
        or price.evidence_references
        != (
            *(base.evidence_references if base is not None else ()),
            f"steam:{store.provider_id}/itad:{price.provider_id}",
        )
        or (
            base is not None
            and (
                scope.base_for("itad") != base
                or catalog.selected_title == store.selected_title
            )
        )
        or not same_app_catalog_title(
            catalog.selected_title, store.selected_title or scope.research_object.title
        )
    ):
        return scope
    # Keep both original catalog subjects and the native label. Existing evidence
    # references stay identical for Store/Reviews; ITAD retains the exact reverse
    # edge. The saved scope digest covers both bindings and the bounded alias.
    aliases = retained_title_aliases(
        (catalog.selected_title, *store.verified_title_aliases)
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
