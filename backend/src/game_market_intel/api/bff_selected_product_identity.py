"""Read bounded edition relationships with the exact selected IGDB identity."""

from __future__ import annotations

from typing import Any

from game_market_intel.identity.igdb import (
    IgdbIdentityAdapter,
    IgdbProjectionError,
    project_igdb_candidates,
)
from game_market_intel.identity.models import (
    IdentityCandidate,
    IdentityResolveRequest,
    IgdbIdIdentityRequest,
)


class SelectedProductIdentityAdapter(IgdbIdentityAdapter):
    def __init__(self) -> None:
        self.steam_edition: IdentityCandidate | None = None

    def build_query(self, request: IdentityResolveRequest) -> str:
        original = super().build_query(request)
        fields = (
            "bundles.id,bundles.name,bundles.slug,bundles.game_type.type,"
            "bundles.external_games.uid,"
            "bundles.external_games.external_game_source.name,"
        )
        return original.replace("fields ", "fields " + fields, 1)

    def project_candidates(
        self,
        payload: Any,
        request: IdentityResolveRequest,
        *,
        evaluation_instant: float,
    ) -> tuple[IdentityCandidate, ...]:
        self.steam_edition = None
        if type(payload) is not list or len(payload) != 1:
            return super().project_candidates(
                payload, request, evaluation_instant=evaluation_instant
            )
        row = payload[0]
        if type(row) is not dict:
            raise IgdbProjectionError
        primary = super().project_candidates(
            [{k: v for k, v in row.items() if k != "bundles"}],
            request,
            evaluation_instant=evaluation_instant,
        )
        # An absent/ambiguous edition must not remove the confirmed main game.
        bundles = row.get("bundles", [])
        if type(bundles) is not list or len(bundles) > 4:
            return primary
        candidates: list[IdentityCandidate] = []
        try:
            for member in bundles:
                if type(member) is not dict or type(member.get("id")) is not int:
                    return primary
                candidate = project_igdb_candidates(
                    [member],
                    IgdbIdIdentityRequest(mode="igdb_id", igdb_id=member["id"]),
                    evaluation_instant=evaluation_instant,
                )[0]
                raw_external = member.get("external_games", [])
                if type(raw_external) is not list or len(raw_external) > 12:
                    return primary
                steam = {
                    e.uid
                    for e in candidate.external_ids
                    if e.source.casefold() == "steam"
                }
                if candidate.entity_class == "bundle" and steam:
                    if len(steam) != 1:
                        return primary
                    candidates.append(candidate)
        except (IgdbProjectionError, ValueError, IndexError):
            return primary
        if len(candidates) == 1:
            self.steam_edition = candidates[0]
        return primary
