"""Explicit IGDB version-parent provenance, distinct from the selected product."""

from __future__ import annotations

import re
from typing import Literal, Self, get_args

from pydantic import (
    Field,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer,
    model_validator,
)

from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.research_reports.edition_bundle import (
    EditionBundleMember,
    bundle_base,
)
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
    bundle_members: tuple[EditionBundleMember, ...] = Field(default=(), max_length=5)

    @model_serializer(mode="wrap")
    def preserve_version_originals(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, object]:
        value: dict[str, object] = handler(self)
        if not self.bundle_members:
            value.pop("bundle_members", None)
        return value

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
        if self.bundle_members:
            base = bundle_base(self.selected_igdb_id, self.bundle_members)
            expected_type = (
                "base_game"
                if base.game_type == "main game"
                else base.game_type.replace(" ", "_")
            )
            if (base.igdb_id, base.title, expected_type) != (
                self.igdb_id,
                self.title,
                self.game_type,
            ):
                raise ValueError("Bundle base differs from its recorded membership.")
        return self

    @property
    def evidence_references(self) -> tuple[str, ...]:
        if self.bundle_members:
            return (
                f"igdb:{self.selected_igdb_id}/bundle_base:{self.igdb_id}",
                f"igdb:{self.igdb_id}/bundles:{self.selected_igdb_id}",
            )
        return (
            f"igdb:{self.selected_igdb_id}/version_parent:{self.igdb_id}",
            f"igdb:{self.igdb_id}",
        )

    def bundle_version_matches(
        self, version_parent: tuple[int, str] | None, version_title: str | None
    ) -> bool:
        """A recorded version edge must agree with the independently proved base."""
        return bool(self.bundle_members) and (
            version_parent == (self.igdb_id, self.title)
            or version_parent is None
            and version_title is None
        )

    def matches_selected(self, selected: IdentityCandidate) -> bool:
        context = selected.version_or_parent_context
        parent = context.version_parent
        if selected.source_game_id != self.selected_igdb_id:
            return False
        if self.bundle_members:
            return (
                selected.entity_class == "bundle"
                and context.parent_game is None
                and self.bundle_version_matches(
                    (parent.source_game_id, parent.name)
                    if parent is not None
                    else None,
                    context.version_title,
                )
            )
        return parent is not None and (parent.source_game_id, parent.name) == (
            self.igdb_id,
            self.title,
        )

    @classmethod
    def from_bundle_candidates(
        cls,
        selected: IdentityCandidate,
        base: IdentityCandidate,
        members: tuple[EditionBundleMember, ...],
    ) -> Self:
        row = bundle_base(selected.source_game_id, members)
        context = base.version_or_parent_context
        if (
            base.source_game_id != row.igdb_id
            or base.canonical_title != row.title
            or base.identity_provenance.entity_url is None
            or context.parent_game is not None
            or context.version_parent is not None
            or context.version_title is not None
        ):
            raise ValueError("Bundle base identity is inconsistent.")
        result = cls.model_validate(
            {
                "selected_igdb_id": selected.source_game_id,
                "igdb_id": base.source_game_id,
                "title": base.canonical_title,
                "canonical_url": base.identity_provenance.entity_url,
                "game_type": "base_game"
                if row.game_type == "main game"
                else row.game_type.replace(" ", "_"),
                "bundle_members": members,
            }
        )
        if not result.matches_selected(selected):
            raise ValueError("Selected product is not this bundle edition.")
        return result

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
