"""Opt-in IGDB cross-identities for C; existing B queries and snapshots stay fixed.

This pure projection performs no collection or name lookup. A future C-aware
source owner must bind this query and its retained result to the exact execution
journal before using it. Old B receipts do not prove these fields were requested.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileUse,
    RetainedCompetitiveProfile,
)
from game_market_intel.sources.igdb_competitive_profile import (
    COMPETITIVE_FIELDS,
    CompetitiveIgdbProfile,
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionError
from game_market_intel.sources.itad_projection import Closed

EXTERNAL_ID_LIMIT = 64
NEWS_IDENTITY_FIELDS = (
    COMPETITIVE_FIELDS
    + ",external_games.id,external_games.game,external_games.uid"
    + ",external_games.external_game_source.name"
)


class ExternalGameSource(Closed):
    id: int | None = Field(default=None, gt=0, le=2_147_483_647)
    name: str = Field(min_length=1, max_length=120)

    @field_validator("name")
    @classmethod
    def safe_name(cls, value: str) -> str:
        if value != value.strip() or any(
            ord(c) < 32 or 127 <= ord(c) <= 159 for c in value
        ):
            raise ValueError("Invalid external source name.")
        return value


class ExternalGameIdentity(Closed):
    """A directed provider edge, not an identity inferred from a game title."""

    id: int = Field(gt=0, le=2_147_483_647)
    game: int = Field(gt=0, le=2_147_483_647)
    uid: str = Field(min_length=1, max_length=128)
    external_game_source: ExternalGameSource
    locator: str = Field(pattern=r"^/external_games/[0-9]{1,2}$")

    @field_validator("uid")
    @classmethod
    def safe_uid(cls, value: str) -> str:
        if value != value.strip() or any(
            ord(c) < 32 or 127 <= ord(c) <= 159 for c in value
        ):
            raise ValueError("Invalid external identity value.")
        return value

    @model_validator(mode="after")
    def canonical_steam_id(self) -> Self:
        if self.external_game_source.name == "Steam" and (
            not self.uid.isascii()
            or not self.uid.isdigit()
            or self.uid.startswith("0")
            or len(self.uid) > 10
            or int(self.uid) > 4_294_967_295
        ):
            raise ValueError("Steam identity must be a canonical positive AppID.")
        return self


class NewsIdentityDisposition(Closed):
    igdb_id: int = Field(gt=0, le=2_147_483_647)
    steam_app_id: int | None = Field(default=None, gt=0, le=4_294_967_295)
    reason: Literal[
        "verified_direct_identity",
        "missing_steam_identity",
        "ambiguous_steam_identity",
        "non_base_game_identity",
    ]
    identity_sha256: Hash

    @model_validator(mode="after")
    def exact_disposition(self) -> Self:
        if (self.steam_app_id is not None) != (
            self.reason == "verified_direct_identity"
        ):
            raise ValueError("News identity disposition is inconsistent.")
        return self


class NewsIdentityContent(Closed):
    version: Literal["igdb-news-cross-identities-v1"] = "igdb-news-cross-identities-v1"
    profile_sha256: Hash
    igdb_id: int = Field(gt=0, le=2_147_483_647)
    field_state: Literal["not_returned", "returned"]
    external_games: tuple[ExternalGameIdentity, ...] = Field(
        max_length=EXTERNAL_ID_LIMIT
    )

    @model_validator(mode="after")
    def exact_edges(self) -> Self:
        ids = [row.id for row in self.external_games]
        if (
            len(ids) != len(set(ids))
            or (self.field_state == "not_returned" and ids)
            or any(
                row.game != self.igdb_id or row.locator != f"/external_games/{index}"
                for index, row in enumerate(self.external_games)
            )
        ):
            raise ValueError("External identities do not bind the exact IGDB profile.")
        return self


@dataclass(frozen=True)
class NewsIgdbProfile(CompetitiveIgdbProfile):
    identity_content: NewsIdentityContent


class RetainedNewsIdentity(Closed):
    """A separate snapshot; its hash describes projection bytes, not a raw body."""

    version: Literal["retained-news-identity-v1"] = "retained-news-identity-v1"
    profile: RetainedCompetitiveProfile
    content: NewsIdentityContent
    content_sha256: Hash

    @model_validator(mode="after")
    def exact_profile(self) -> Self:
        if (
            self.content.profile_sha256 != self.profile.content_sha256
            or self.content.igdb_id != self.profile.content.profile.source_game_id
            or self.content_sha256 != fingerprint(self.content.model_dump(mode="json"))
        ):
            raise ValueError("Retained news identity fingerprint or profile differs.")
        return self

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))

    @classmethod
    def retain(
        cls, profile: NewsIgdbProfile, use: CompetitiveProfileUse
    ) -> RetainedNewsIdentity:
        return cls(
            profile=RetainedCompetitiveProfile.retain(profile, use),
            content=profile.identity_content,
            content_sha256=fingerprint(
                profile.identity_content.model_dump(mode="json")
            ),
        )

    def disposition(self, now: datetime) -> NewsIdentityDisposition:
        """Check retained identity only; this does not grant collection authority."""
        self.profile.require_retained(now)
        profile = self.profile.content.profile
        app_ids = {
            int(row.uid)
            for row in self.content.external_games
            if row.external_game_source.name == "Steam"
        }
        reason: Literal[
            "verified_direct_identity",
            "missing_steam_identity",
            "ambiguous_steam_identity",
            "non_base_game_identity",
        ]
        app_id = None
        if (
            profile.game_type != "Main Game"
            or profile.parent_game is not None
            or profile.version_parent is not None
            or profile.version_title is not None
        ):
            reason = "non_base_game_identity"
        elif not app_ids:
            reason = "missing_steam_identity"
        elif len(app_ids) != 1:
            reason = "ambiguous_steam_identity"
        else:
            reason = "verified_direct_identity"
            app_id = next(iter(app_ids))
        return NewsIdentityDisposition(
            igdb_id=self.content.igdb_id,
            steam_app_id=app_id,
            reason=reason,
            identity_sha256=self.sha256,
        )


class IgdbNewsIdentityAdapter(IgdbCompetitiveProfileAdapter):
    """An explicit C query; never widen the existing A/B source transport."""

    def build_query(self, igdb_id: int) -> str:
        IgdbCompetitiveProfileAdapter().build_query(igdb_id)
        return f"where id = {igdb_id};\nfields {NEWS_IDENTITY_FIELDS};\nlimit 1;"

    def project(
        self,
        payload: Any,
        requested_id: int,
        *,
        retrieved_at: datetime,
    ) -> NewsIgdbProfile:
        self.build_query(requested_id)
        if (
            type(payload) is not list
            or len(payload) != 1
            or type(payload[0]) is not dict
        ):
            raise IgdbGameProfileProjectionError
        item = dict(payload[0])
        returned = "external_games" in item
        external = item.pop("external_games", [])
        if type(external) is not list or len(external) > EXTERNAL_ID_LIMIT:
            raise IgdbGameProfileProjectionError
        # Validate every edge, including non-Steam rows; never truncate conflicts.
        edges = []
        for index, raw in enumerate(external):
            if type(raw) is not dict or set(raw) != {
                "id",
                "game",
                "uid",
                "external_game_source",
            }:
                raise IgdbGameProfileProjectionError
            edges.append(
                ExternalGameIdentity(**raw, locator=f"/external_games/{index}")
            )
        projected = IgdbCompetitiveProfileAdapter().project(
            [item], requested_id, retrieved_at=retrieved_at
        )
        content = NewsIdentityContent(
            profile_sha256=projected.competitive_sha256,
            igdb_id=requested_id,
            field_state="returned" if returned else "not_returned",
            external_games=tuple(edges),
        )
        return NewsIgdbProfile(
            source_game_id=projected.source_game_id,
            title=projected.title,
            canonical_url=projected.canonical_url,
            retrieved_at=projected.retrieved_at,
            content_text=projected.content_text,
            structured_projection=projected.structured_projection,
            release_assessment=projected.release_assessment,
            limitation_events=projected.limitation_events,
            candidates=projected.candidates,
            similar_field_state=projected.similar_field_state,
            similar_received_count=projected.similar_received_count,
            similar_omitted_count=projected.similar_omitted_count,
            provider_updated_at=projected.provider_updated_at,
            competitive_sha256=projected.competitive_sha256,
            identity_content=content,
        )
