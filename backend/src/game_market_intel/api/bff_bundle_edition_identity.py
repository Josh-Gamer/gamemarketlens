"""Verify a bundle edition's base without inventing its missing Steam AppID."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from game_market_intel.identity.igdb import (
    IGDB_FIELDS,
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
from game_market_intel.research_reports.edition_bundle import (
    bundle_kind_diagnostics,
    project_bundle_members,
)
from game_market_intel.research_reports.trial_policy import TrialSelectionUnsupported


class BundleEditionIdentityAdapter(IgdbIdentityAdapter):
    def __init__(
        self,
        selected: IdentityCandidate,
        diagnose: Callable[[str, tuple[str, ...]], None] | None = None,
    ) -> None:
        self.diagnose = diagnose
        self.selected = selected
        self.base_candidate: IdentityCandidate | None = None
        self.edition_base: EditionBase | None = None

    def build_query(self, request: IdentityResolveRequest) -> str:
        if (
            not isinstance(request, IgdbIdIdentityRequest)
            or request.igdb_id != self.selected.source_game_id
            or self.selected.entity_class != "bundle"
        ):
            raise TrialSelectionUnsupported("game_type")
        # The sixth row is an overflow sentinel; never silently choose one base.
        return (
            f"fields {IGDB_FIELDS},bundles;"
            f" where bundles = ({request.igdb_id}); limit 6;"
        )

    def project_candidates(
        self,
        payload: Any,
        request: IdentityResolveRequest,
        *,
        evaluation_instant: float,
    ) -> tuple[IdentityCandidate, ...]:
        self.base_candidate, self.edition_base = None, None
        self.build_query(request)
        stage = "membership"
        try:
            members = project_bundle_members(payload, self.selected.source_game_id)
            stage = "candidate_projection"
            candidates = tuple(
                project_igdb_candidates(
                    [{key: value for key, value in row.items() if key != "bundles"}],
                    IgdbIdIdentityRequest(mode="igdb_id", igdb_id=row["id"]),
                    evaluation_instant=evaluation_instant,
                )[0]
                for row in payload
            )
            base = next(
                candidate
                for candidate in candidates
                if candidate.source_game_id
                == next(row.igdb_id for row in members if row.parent_igdb_id is None)
            )
            stage = "edition_proof"
            proof = EditionBase.from_bundle_candidates(self.selected, base, members)
        except (ValueError, IndexError, StopIteration, IgdbProjectionError):
            if self.diagnose is not None:
                self.diagnose(stage, bundle_kind_diagnostics(payload))
            raise TrialSelectionUnsupported("game_type") from None
        self.base_candidate, self.edition_base = base, proof
        return candidates
