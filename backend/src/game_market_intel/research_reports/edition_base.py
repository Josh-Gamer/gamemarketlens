"""Explicit IGDB version-parent provenance, distinct from the selected product."""

from __future__ import annotations

import re
from typing import Literal, Self, get_args

from pydantic import Field, field_validator, model_validator

from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.sources.itad_projection import Closed

BaseGameType = Literal["base_game", "remake", "remaster", "port", "expanded_game"]
BaseStream = Literal["wikidata", "steam_store", "steam_reviews", "opencritic", "itad"]
BASE_STREAMS: tuple[BaseStream, ...] = get_args(BaseStream)
BASE_TYPES: dict[str, BaseGameType] = {
    "main/base game": "base_game",
    "remake": "remake",
    "remaster": "remaster",
    "port": "port",
    "expanded game": "expanded_game",
}


class EditionBase(Closed):
    """One proved parent; stream labels never authorize additional collection."""

    selected_igdb_id: int = Field(strict=True, ge=1, le=9_007_199_254_740_991)
    igdb_id: int = Field(strict=True, ge=1, le=9_007_199_254_740_991)
    title: str = Field(min_length=1, max_length=180)
    canonical_url: str = Field(min_length=1, max_length=500)
    game_type: BaseGameType
    inherited_streams: tuple[BaseStream, ...] = Field(default=(), max_length=5)

    @field_validator("title")
    @classmethod
    def bounded_title(cls, value: str) -> str:
        if value != value.strip() or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Invalid base-game title.")
        return value

    @field_validator("canonical_url")
    @classmethod
    def igdb_url(cls, value: str) -> str:
        if (
            re.fullmatch(
                r"https://www\.igdb\.com/games/[a-z0-9](?:[a-z0-9-]{0,198}[a-z0-9])?/?",
                value,
            )
            is None
        ):
            raise ValueError("Invalid base-game source URL.")
        return value

    @model_validator(mode="after")
    def distinct_and_ordered(self) -> Self:
        if self.selected_igdb_id == self.igdb_id or self.inherited_streams != tuple(
            stream for stream in BASE_STREAMS if stream in self.inherited_streams
        ):
            raise ValueError("Invalid edition/base relationship.")
        return self

    @property
    def evidence_references(self) -> tuple[str, str]:
        return (
            f"igdb:{self.selected_igdb_id}/version_parent:{self.igdb_id}",
            f"igdb:{self.igdb_id}",
        )

    @classmethod
    def from_candidates(
        cls,
        selected: IdentityCandidate,
        base: IdentityCandidate,
        *,
        provider_base_type: str,
    ) -> Self:
        context = selected.version_or_parent_context
        parent = context.version_parent
        base_context = base.version_or_parent_context
        game_type = BASE_TYPES.get(base.entity_class)
        provider_type = provider_base_type.casefold()
        # Discovery intentionally keeps Main Game as unknown. The explicit
        # version-parent edge plus its raw provider type supplies this narrower
        # proof; this does not change general discovery taxonomy.
        if base.entity_class == "unknown" and provider_type == "main game":
            game_type = "base_game"
        expected_type = {
            "base_game": "main game",
            "remake": "remake",
            "remaster": "remaster",
            "port": "port",
            "expanded_game": "expanded game",
        }.get(game_type or "")
        if (
            parent is None
            or parent.source_game_id != base.source_game_id
            or parent.name != base.canonical_title
            or selected.entity_class
            not in {"version/edition", "main/base game", "unknown"}
            or provider_type != expected_type
            or context.parent_game is not None
            or base_context.parent_game is not None
            or base_context.version_parent is not None
            or base_context.version_title is not None
            or game_type is None
            or base.identity_provenance.entity_url is None
        ):
            raise ValueError("A verified edition requires an explicit base game.")
        return cls(
            selected_igdb_id=selected.source_game_id,
            igdb_id=base.source_game_id,
            title=base.canonical_title,
            canonical_url=base.identity_provenance.entity_url,
            game_type=game_type,
        )
