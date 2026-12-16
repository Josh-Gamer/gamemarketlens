"""Opt-in strategic IGDB fields; legacy profile bytes and token custody stay intact."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import Field, field_validator

from game_market_intel.sources.igdb_game_profile import (
    IGDB_GAME_PROFILE_FIELDS,
    IgdbGameProfileProjectionError,
    IgdbGameProfileSourceAdapter,
    ProjectedIgdbGameProfile,
    validate_canonical_igdb_game_url,
)
from game_market_intel.sources.itad_projection import Closed

CANDIDATE_LIMIT = 20
SIMILAR_RECEIVE_LIMIT = 128
COMPETITIVE_FIELDS = (
    IGDB_GAME_PROFILE_FIELDS
    + ",similar_games.id,similar_games.name,similar_games.url,updated_at"
)


class IgdbCompetitionCandidate(Closed):
    """A provider-suggested reference, never proof of commercial competition."""

    igdb_id: int = Field(gt=0, le=2_147_483_647)
    title: str = Field(min_length=1, max_length=180)
    url: str
    locator: str = Field(pattern=r"^/similar_games/[0-9]{1,3}$")
    basis: Literal["provider_similar_games"] = "provider_similar_games"

    _url = field_validator("url")(validate_canonical_igdb_game_url)

    @field_validator("title")
    @classmethod
    def bounded_title(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 720 or any(
            ord(character) < 32 or 127 <= ord(character) <= 159 for character in value
        ):
            raise IgdbGameProfileProjectionError
        if not value.strip():
            raise IgdbGameProfileProjectionError
        return value


@dataclass(frozen=True)
class CompetitiveIgdbProfile(ProjectedIgdbGameProfile):
    """The old typed profile plus separately versioned discovery observations.

    The source service still makes one exact-ID query and revokes its own token.
    No candidate profile is fetched here, and no old original gains new fields.
    """

    candidates: tuple[IgdbCompetitionCandidate, ...]
    similar_field_state: Literal["not_returned", "returned"]
    similar_received_count: int
    similar_omitted_count: int
    provider_updated_at: datetime | None
    competitive_sha256: str

    def competitive_content(self) -> dict[str, object]:
        return {
            "schema_version": "igdb_competitive_profile_v1",
            "profile": self.structured_projection.canonical_dict(),
            **(
                {"release_assessment": self.release_assessment.model_dump(mode="json")}
                if self.release_assessment is not None
                else {}
            ),
            "candidates": [row.model_dump(mode="json") for row in self.candidates],
            "similar_field_state": self.similar_field_state,
            "similar_received_count": self.similar_received_count,
            "similar_omitted_count": self.similar_omitted_count,
            "provider_updated_at": (
                self.provider_updated_at.isoformat()
                if self.provider_updated_at
                else None
            ),
            "retrieved_at": self.retrieved_at.isoformat(),
        }


class IgdbCompetitiveProfileAdapter(IgdbGameProfileSourceAdapter):
    """Reuse exact profile validation without widening the historical adapter."""

    def build_query(self, igdb_id: int) -> str:
        # Preserve the old integer-only admission before constructing APICalypse.
        super().build_query(igdb_id)
        if igdb_id > 2_147_483_647:
            raise IgdbGameProfileProjectionError
        return f"where id = {igdb_id};\nfields {COMPETITIVE_FIELDS};\nlimit 1;"

    def project(
        self,
        payload: Any,
        requested_id: int,
        *,
        retrieved_at: datetime,
    ) -> CompetitiveIgdbProfile:
        self.build_query(requested_id)
        if (
            type(payload) is not list
            or len(payload) != 1
            or type(payload[0]) is not dict
        ):
            raise IgdbGameProfileProjectionError
        item = dict(payload[0])
        similar = item.pop("similar_games", None)
        updated = item.pop("updated_at", None)
        base = super().project([item], requested_id, retrieved_at=retrieved_at)
        provider_updated_at = None
        if updated is not None:
            if type(updated) is not int or not 1 <= updated <= 253_402_300_799:
                raise IgdbGameProfileProjectionError
            try:
                provider_updated_at = datetime.fromtimestamp(updated, UTC)
            except (ValueError, OverflowError, OSError):
                raise IgdbGameProfileProjectionError from None
            if provider_updated_at > retrieved_at:
                raise IgdbGameProfileProjectionError
        candidates: list[IgdbCompetitionCandidate] = []
        if similar is not None:
            if type(similar) is not list or len(similar) > SIMILAR_RECEIVE_LIMIT:
                raise IgdbGameProfileProjectionError
            seen: set[int] = set()
            for index, raw in enumerate(similar):
                if type(raw) is not dict or set(raw) != {"id", "name", "url"}:
                    raise IgdbGameProfileProjectionError
                row = IgdbCompetitionCandidate(
                    igdb_id=raw["id"],
                    title=raw["name"],
                    url=raw["url"],
                    locator=f"/similar_games/{index}",
                )
                if row.igdb_id == requested_id or row.igdb_id in seen:
                    raise IgdbGameProfileProjectionError
                seen.add(row.igdb_id)
                # Validate the entire received list before applying the visible cap.
                if index < CANDIDATE_LIMIT:
                    candidates.append(row)
        count = len(similar) if similar is not None else 0
        provisional = CompetitiveIgdbProfile(
            source_game_id=base.source_game_id,
            title=base.title,
            canonical_url=base.canonical_url,
            retrieved_at=base.retrieved_at,
            content_text=base.content_text,
            structured_projection=base.structured_projection,
            limitation_events=base.limitation_events,
            release_assessment=base.release_assessment,
            candidates=tuple(candidates),
            similar_field_state="not_returned" if similar is None else "returned",
            similar_received_count=count,
            similar_omitted_count=max(0, count - CANDIDATE_LIMIT),
            provider_updated_at=provider_updated_at,
            competitive_sha256="",
        )
        content = json.dumps(
            provisional.competitive_content(),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
        # The old profile projection has its own tighter independent limit.
        if len(content) > 65_536:
            raise IgdbGameProfileProjectionError
        return replace(
            provisional, competitive_sha256=hashlib.sha256(content).hexdigest()
        )
