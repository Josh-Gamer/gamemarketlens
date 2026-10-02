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
from game_market_intel.research_reports.edition_base import EditionBase


class SelectedProductIdentityAdapter(IgdbIdentityAdapter):
    def __init__(self) -> None:
        self.steam_edition: IdentityCandidate | None = None
        self.version_base: IdentityCandidate | None = None
        self.edition_base: EditionBase | None = None

    def build_query(self, request: IdentityResolveRequest) -> str:
        original = super().build_query(request)
        fields = (
            "bundles.id,bundles.name,bundles.slug,bundles.game_type.type,"
            "bundles.external_games.uid,"
            "bundles.external_games.external_game_source.name,"
            "version_parent.slug,version_parent.game_type.type,"
            "version_parent.version_title,version_parent.version_parent.id,"
            "version_parent.version_parent.name,version_parent.parent_game.id,"
            "version_parent.parent_game.name,version_parent.external_games.uid,"
            "version_parent.external_games.external_game_source.name,"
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
        self.version_base = None
        self.edition_base = None
        if type(payload) is not list or len(payload) != 1:
            return super().project_candidates(
                payload, request, evaluation_instant=evaluation_instant
            )
        row = payload[0]
        if type(row) is not dict:
            raise IgdbProjectionError
        selected_row = {k: v for k, v in row.items() if k != "bundles"}
        parent = row.get("version_parent")
        if type(parent) is dict:
            selected_row["version_parent"] = {
                k: v for k, v in parent.items() if k in {"id", "name"}
            }
        primary = super().project_candidates(
            [selected_row], request, evaluation_instant=evaluation_instant
        )
        if len(primary) == 1 and type(parent) is dict:
            self.version_base, self.edition_base = self._version_base(
                primary[0], parent, evaluation_instant=evaluation_instant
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
        # Associations remain separate from the exact selected identity.
        if len(candidates) == 1:
            self.steam_edition = candidates[0]
        return primary

    @staticmethod
    def _version_base(
        selected: IdentityCandidate,
        parent: dict[str, Any],
        *,
        evaluation_instant: float,
    ) -> tuple[IdentityCandidate | None, EditionBase | None]:
        identity = parent.get("id")
        kind = parent.get("game_type")
        if (
            type(identity) is not int
            or type(kind) is not dict
            or type(kind.get("type")) is not str
        ):
            return None, None
        try:
            base = project_igdb_candidates(
                [parent],
                IgdbIdIdentityRequest(mode="igdb_id", igdb_id=identity),
                evaluation_instant=evaluation_instant,
            )[0]
            relation = EditionBase.from_candidates(
                selected, base, provider_base_type=kind["type"]
            )
        except (IgdbProjectionError, ValueError, IndexError):
            return None, None
        return base, relation
