"""Bounded parent profile in the selected edition's existing exact-ID response."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from game_market_intel.research_reports.edition_base import EditionBase
from game_market_intel.sources.igdb_critic_identity import (
    CriticBoundIgdbProfile,
    IgdbCriticGameProfileAdapter,
)
from game_market_intel.sources.igdb_game_profile import (
    IGDB_GAME_PROFILE_FIELDS,
    IgdbGameProfileProjectionError,
    ProjectedIgdbGameProfile,
)

BASE_PROFILE_FIELDS = ",".join(
    "version_parent." + field
    for field in (
        IGDB_GAME_PROFILE_FIELDS
        + ",external_games.uid,external_games.external_game_source.name"
    ).split(",")
)
BASE_PROFILE_TYPES = {
    "base_game": "main game",
    "remake": "remake",
    "remaster": "remaster",
    "port": "port",
    "expanded_game": "expanded game",
}


@dataclass(frozen=True)
class EditionBoundIgdbProfile(CriticBoundIgdbProfile):
    base_profile: CriticBoundIgdbProfile


class _BaseProfileAdapter(IgdbCriticGameProfileAdapter):
    external_games_receive_cap = 64

    def __init__(self, base: EditionBase) -> None:
        self.base = base

    def validate_profile(self, profile: ProjectedIgdbGameProfile) -> None:
        validate_base_profile(self.base, profile)


def validate_base_profile(base: EditionBase, profile: ProjectedIgdbGameProfile) -> None:
    value = profile.structured_projection
    if (
        profile.source_game_id != base.igdb_id
        or profile.title != base.title
        or profile.canonical_url != base.canonical_url
        or value.game_type is None
        or value.game_type.casefold() != BASE_PROFILE_TYPES[base.game_type]
        or value.parent_game is not None
        or value.version_parent is not None
        or value.version_title is not None
    ):
        raise IgdbGameProfileProjectionError


def split_edition_profile(
    payload: Any,
    selected_id: int,
    base: EditionBase,
    *,
    retrieved_at: datetime,
) -> tuple[list[dict[str, Any]], CriticBoundIgdbProfile]:
    """Validate the nested parent without mutating or substituting the selected row."""
    if (
        type(selected_id) is not int
        or selected_id != base.selected_igdb_id
        or type(payload) is not list
        or len(payload) != 1
        or type(payload[0]) is not dict
    ):
        raise IgdbGameProfileProjectionError
    selected = payload[0]
    parent = selected.get("version_parent")
    if (
        type(selected.get("id")) is not int
        or selected["id"] != selected_id
        or type(parent) is not dict
        or type(parent.get("id")) is not int
        or parent["id"] != base.igdb_id
    ):
        raise IgdbGameProfileProjectionError
    projected = _BaseProfileAdapter(base).project(
        [parent], base.igdb_id, retrieved_at=retrieved_at
    )
    primary = dict(selected)
    primary["version_parent"] = {"id": parent["id"], "name": parent["name"]}
    return [primary], projected
