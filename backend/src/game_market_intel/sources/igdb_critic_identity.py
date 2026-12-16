"""Same-read IGDB identity metadata for explicit critic candidate confirmation."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from game_market_intel.sources.igdb_game_profile import (
    _GAME_KEYS,
    IgdbGameProfileProjectionError,
    IgdbGameProfileSourceAdapter,
    IgdbItadGameProfileAdapter,
    ProjectedIgdbGameProfile,
    _array,
    _exact_mapping,
    _text,
    project_igdb_game_profile,
)


@dataclass(frozen=True)
class CriticBoundIgdbProfile(ProjectedIgdbGameProfile):
    steam_app_id: int | None
    website_relations: tuple[tuple[int, str], ...] = field(default=(), kw_only=True)


class IgdbCriticGameProfileAdapter(IgdbGameProfileSourceAdapter):
    """Reuse a bounded exact-ID query; absent cross-ID requires confirmation."""

    external_games_receive_cap = 32

    def build_query(self, igdb_id: int) -> str:
        return IgdbItadGameProfileAdapter().build_query(igdb_id)

    def validate_profile(self, profile: ProjectedIgdbGameProfile) -> None:
        if (
            profile.structured_projection.game_type is None
            or profile.structured_projection.game_type.casefold() != "main game"
        ):
            raise IgdbGameProfileProjectionError

    def project(
        self, payload: Any, requested_id: int, *, retrieved_at: datetime
    ) -> CriticBoundIgdbProfile:
        if type(payload) is not list or len(payload) != 1:
            raise IgdbGameProfileProjectionError
        item = _exact_mapping(
            payload[0],
            allowed=_GAME_KEYS | {"external_games"},
            required=frozenset({"id", "name", "url"}),
        )
        app_ids: list[int] = []
        for raw in _array(
            item.get("external_games", []), cap=self.external_games_receive_cap
        ):
            external = _exact_mapping(
                raw,
                allowed=frozenset({"id", "uid", "external_game_source"}),
                required=frozenset({"uid", "external_game_source"}),
            )
            source = _exact_mapping(
                external["external_game_source"],
                allowed=frozenset({"id", "name"}),
                required=frozenset({"name"}),
            )
            name = _text(source["name"], maximum_scalars=180, maximum_bytes=720)
            uid = _text(external["uid"], maximum_scalars=128, maximum_bytes=512)
            if name.casefold() == "steam":
                if re.fullmatch(r"[1-9][0-9]{0,9}", uid) is None:
                    raise IgdbGameProfileProjectionError
                app_ids.append(int(uid))
        if len(app_ids) > 1 or (app_ids and app_ids[0] > 2_147_483_647):
            raise IgdbGameProfileProjectionError
        profile = project_igdb_game_profile(
            [{k: v for k, v in item.items() if k != "external_games"}],
            requested_id,
            retrieved_at=retrieved_at,
        )
        self.validate_profile(profile)
        return CriticBoundIgdbProfile(
            source_game_id=profile.source_game_id,
            title=profile.title,
            canonical_url=profile.canonical_url,
            retrieved_at=profile.retrieved_at,
            content_text=profile.content_text,
            structured_projection=profile.structured_projection,
            release_assessment=profile.release_assessment,
            limitation_events=profile.limitation_events,
            steam_app_id=app_ids[0] if app_ids else None,
        )
