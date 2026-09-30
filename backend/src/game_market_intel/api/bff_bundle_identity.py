"""A bounded server-owned reverse-membership read for single-game bundles."""

from __future__ import annotations

from typing import Any

from game_market_intel.identity.igdb import IgdbIdentityAdapter, project_igdb_candidates
from game_market_intel.identity.models import (
    IdentityCandidate,
    IdentityResolveRequest,
    IgdbIdIdentityRequest,
)
from game_market_intel.research_reports.product_bundle import SingleGameBundleProof
from game_market_intel.research_reports.trial_policy import TrialSelectionUnsupported

BASE_TYPES = frozenset(
    {
        "main game",
        "game",
        "remake",
        "remaster",
        "port",
        "expanded game",
        "standalone expansion",
        "version",
        "edition",
    }
)
ADDON_TYPES = frozenset({"dlc addon", "dlc add-on", "dlc", "expansion", "episode"})


class SingleGameBundleAdapter(IgdbIdentityAdapter):
    def __init__(self, bundle_id: int, steam_id: int) -> None:
        self.bundle_id, self.steam_id = bundle_id, steam_id
        self.proof: SingleGameBundleProof | None = None

    def build_query(self, request: IdentityResolveRequest) -> str:
        if (
            not isinstance(request, IgdbIdIdentityRequest)
            or request.igdb_id != self.bundle_id
        ):
            raise TrialSelectionUnsupported("game_type")
        # IGDB bundles is reverse membership, not a bundle's contents field.
        # Six rows is an overflow sentinel for our five-member maximum.
        return (
            "fields id,name,slug,game_type.type,"
            "parent_game.id,parent_game.name,bundles;"
            f" where bundles = ({self.bundle_id}); limit 6;"
        )

    def project_candidates(
        self,
        payload: Any,
        request: IdentityResolveRequest,
        *,
        evaluation_instant: float,
    ) -> tuple[IdentityCandidate, ...]:
        self.proof = None
        self.build_query(request)
        if type(payload) is not list or not 2 <= len(payload) <= 5:
            raise TrialSelectionUnsupported("game_type")
        bases: list[int] = []
        addons: list[tuple[int, int]] = []
        candidates: list[IdentityCandidate] = []
        for row in payload:
            if type(row) is not dict:
                raise TrialSelectionUnsupported("game_type")
            memberships = row.get("bundles")
            kind = row.get("game_type")
            if (
                type(memberships) is not list
                or not 1 <= len(memberships) <= 32
                or any(type(i) is not int or i <= 0 for i in memberships)
                or self.bundle_id not in memberships
                or type(kind) is not dict
                or type(kind.get("type")) is not str
                or type(row.get("id")) is not int
                or row["id"] == self.bundle_id
            ):
                raise TrialSelectionUnsupported("game_type")
            member = {k: v for k, v in row.items() if k != "bundles"}
            candidate = project_igdb_candidates(
                [member],
                IgdbIdIdentityRequest(mode="igdb_id", igdb_id=row["id"]),
                evaluation_instant=evaluation_instant,
            )[0]
            candidates.append(candidate)
            if kind["type"].casefold() in BASE_TYPES:
                bases.append(candidate.source_game_id)
            elif kind["type"].casefold() in ADDON_TYPES:
                parent = candidate.version_or_parent_context.parent_game
                if parent is None:
                    raise TrialSelectionUnsupported("game_type")
                addons.append((candidate.source_game_id, parent.source_game_id))
            else:
                raise TrialSelectionUnsupported("game_type")
        if (
            len(bases) != 1
            or not addons
            or any(parent != bases[0] for _, parent in addons)
        ):
            raise TrialSelectionUnsupported("game_type")
        try:
            self.proof = SingleGameBundleProof(
                self.bundle_id,
                self.steam_id,
                bases[0],
                tuple(sorted(i for i, _ in addons)),
            )
        except ValueError:
            raise TrialSelectionUnsupported("game_type") from None
        return tuple(candidates)
