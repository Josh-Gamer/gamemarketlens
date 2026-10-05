"""Approved single-product types; relationships never substitute the selected ID."""

from __future__ import annotations

from game_market_intel.identity.models import EntityClass, IdentityCandidate
from game_market_intel.research_reports.joint_contract import (
    JointGameType,
    JointScope,
    JointStop,
)
from game_market_intel.sources.igdb_game_profile import ProjectedIgdbGameProfile

PRIVATE_GAME_TYPES: dict[EntityClass, JointGameType] = {
    "main/base game": "base_game",
    "unknown": "unknown",
    "remake": "remake",
    "remaster": "remaster",
    "port": "port",
    "expanded game": "expanded_game",
    "standalone expansion": "standalone_expansion",
    "DLC": "dlc",
    "expansion": "expansion",
    "episode": "episode",
    "version/edition": "version",
}
# A derivative may name its original game without becoming that game's edition.
PARENT_RELATION_GAME_TYPES = frozenset({"remake", "remaster", "port"})
PROVIDER_TYPES: dict[JointGameType, frozenset[str]] = {
    "base_game": frozenset({"main game"}),
    "unknown": frozenset({"main game"}),
    "remake": frozenset({"remake"}),
    "remaster": frozenset({"remaster"}),
    "port": frozenset({"port"}),
    "expanded_game": frozenset({"expanded game"}),
    "standalone_expansion": frozenset({"standalone expansion"}),
    "dlc": frozenset({"dlc addon", "dlc add-on", "dlc"}),
    "expansion": frozenset({"expansion"}),
    "episode": frozenset({"episode"}),
    "version": frozenset({"version", "edition", "main game", "game"}),
    "single_game_bundle": frozenset({"bundle"}),
}


def private_game_type(candidate: IdentityCandidate) -> JointGameType | None:
    kind = PRIVATE_GAME_TYPES.get(candidate.entity_class)
    context = candidate.version_or_parent_context
    if kind in {"base_game", "unknown"} and (
        context.version_title is not None or context.version_parent is not None
    ):
        return "version"
    return kind


def require_selected_profile(
    scope: JointScope, value: ProjectedIgdbGameProfile
) -> None:
    selected = scope.research_object
    binding = next(b for b in scope.bindings if b.stream == "igdb")
    profile = value.structured_projection
    extended = binding.game_type not in {"base_game", "unknown"}
    name = profile.game_type.casefold() if profile.game_type is not None else None
    expected_types = PROVIDER_TYPES[binding.game_type]
    if scope.edition_base is not None and scope.edition_base.bundle_members:
        expected_types = frozenset({"bundle"})
        if (
            profile.parent_game is not None
            or not scope.edition_base.bundle_version_matches(
                profile.version_parent, profile.version_title
            )
        ):
            raise JointStop("identity_conflict")
    edition_context = (
        profile.version_parent is not None or profile.version_title is not None
    )
    if (
        str(value.source_game_id) != binding.provider_id
        or value.title.casefold()
        != (binding.selected_title or selected.title).casefold()
        or (
            profile.parent_game is not None
            and (
                not extended
                or (
                    selected.canonical_source != "IGDB"
                    and binding.game_type not in PARENT_RELATION_GAME_TYPES
                )
            )
        )
        or (edition_context and binding.edition != "selected_edition")
        or (
            binding.edition == "selected_edition"
            and not edition_context
            and name not in {"version", "edition", "bundle"}
        )
        or (name is None and extended)
        or (name is not None and name not in expected_types)
        or (
            binding.game_type == "version"
            and name in {"main game", "game"}
            and not edition_context
        )
    ):
        raise JointStop("identity_conflict")
