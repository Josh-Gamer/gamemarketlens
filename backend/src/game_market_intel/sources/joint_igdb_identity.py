"""Reuse the exact IGDB identity query, preserving known conflicts as hard stops."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Any

from game_market_intel.research_reports.joint_contract import JointScope, JointStop
from game_market_intel.research_reports.selected_game_scope import (
    require_selected_profile,
)
from game_market_intel.sources.igdb_bundle_profile import (
    bundle_profile_query,
    split_bundle_profile,
)
from game_market_intel.sources.igdb_critic_identity import (
    CriticBoundIgdbProfile,
    IgdbCriticGameProfileAdapter,
)
from game_market_intel.sources.igdb_edition_profile import (
    BASE_PROFILE_FIELDS,
    EditionBoundIgdbProfile,
    split_edition_profile,
)
from game_market_intel.sources.igdb_game_profile import ProjectedIgdbGameProfile
from game_market_intel.sources.official_site_metadata import igdb_official_sites


class JointIgdbIdentityAdapter(IgdbCriticGameProfileAdapter):
    # Match the already-verified identity source's receive ceiling; examine all
    # entries so a late conflicting Steam ID can never be hidden by truncation.
    external_games_receive_cap = 64

    def __init__(
        self,
        scope: JointScope,
        *,
        auxiliary_conflicts: bool = False,
        include_official_sites: bool = False,
        include_http_candidates: bool = False,
    ) -> None:
        self.include_http_candidates = include_http_candidates
        self.scope = scope
        self.auxiliary_conflicts = auxiliary_conflicts
        self.include_official_sites = include_official_sites

    def build_query(self, igdb_id: int) -> str:
        query = super().build_query(igdb_id)
        if self.scope.edition_base is not None:
            if self.scope.edition_base.bundle_members:
                query = bundle_profile_query(igdb_id)
            else:
                query = query.replace(
                    "fields ", "fields " + BASE_PROFILE_FIELDS + ",", 1
                )
        if self.include_official_sites:
            query = query.replace(
                "fields ", "fields websites.game,websites.type.type,websites.url,", 1
            )
        return query

    def validate_profile(self, profile: ProjectedIgdbGameProfile) -> None:
        canonical = next(b for b in self.scope.bindings if b.stream == "igdb")
        if canonical.game_type in {"base_game", "unknown"}:
            super().validate_profile(profile)
        require_selected_profile(self.scope, profile)

    def project(
        self,
        payload: Any,
        requested_id: int,
        *,
        retrieved_at: datetime,
    ) -> CriticBoundIgdbProfile:
        selected = self.scope.research_object
        canonical = next(b for b in self.scope.bindings if b.stream == "igdb")
        legacy = canonical.game_type in {"base_game", "unknown"}
        base_profile = None
        websites: tuple[tuple[int, str], ...] = ()
        if self.include_official_sites and isinstance(payload, list):
            records = []
            for item in payload:
                if isinstance(item, dict) and "websites" in item:
                    row = item.copy()
                    relations = row.pop("websites")
                    if type(row.get("id")) is int and row["id"] == requested_id:
                        websites = igdb_official_sites(
                            relations,
                            requested_id,
                            include_http_candidates=self.include_http_candidates,
                        )
                    records.append(row)
                else:
                    records.append(item)
            payload = records
        if self.scope.edition_base is not None:
            split = (
                split_bundle_profile
                if self.scope.edition_base.bundle_members
                else split_edition_profile
            )
            payload, base_profile = split(
                payload,
                requested_id,
                self.scope.edition_base,
                retrieved_at=retrieved_at,
            )
        if type(payload) is list and len(payload) == 1 and type(payload[0]) is dict:
            row = payload[0]
            game_type = row.get("game_type")
            if (
                type(row.get("id")) is int
                and row["id"] != requested_id
                or type(row.get("name")) is str
                and row["name"].casefold()
                != (canonical.selected_title or selected.title).casefold()
                or legacy
                and row.get("parent_game") is not None
                or legacy
                and row.get("version_parent") is not None
                or legacy
                and type(game_type) is dict
                and type(game_type.get("name")) is str
                and game_type["name"].casefold() != "main game"
            ):
                raise JointStop("identity_conflict")
        projected = super().project(payload, requested_id, retrieved_at=retrieved_at)
        proved_urls = {
            ref.removesuffix("/")
            for ref in canonical.evidence_references
            if ref.startswith("https://www.igdb.com/games/")
        }
        if proved_urls and proved_urls != {projected.canonical_url.removesuffix("/")}:
            raise JointStop("identity_conflict")
        steam = next(
            (
                binding
                for binding in self.scope.bindings
                if binding.stream in ("steam_store", "steam_reviews")
            ),
            None,
        )
        steam_profile = (
            base_profile
            if steam is not None
            and self.scope.base_for(steam.stream) is not None
            and base_profile is not None
            else projected
        )
        if (
            not self.auxiliary_conflicts
            and steam is not None
            and steam_profile.steam_app_id is not None
            and str(steam_profile.steam_app_id) != steam.provider_id
        ):
            raise JointStop("identity_conflict")
        if base_profile is not None:
            return EditionBoundIgdbProfile(
                source_game_id=projected.source_game_id,
                title=projected.title,
                canonical_url=projected.canonical_url,
                retrieved_at=projected.retrieved_at,
                content_text=projected.content_text,
                structured_projection=projected.structured_projection,
                limitation_events=projected.limitation_events,
                release_assessment=projected.release_assessment,
                steam_app_id=projected.steam_app_id,
                base_profile=base_profile,
                website_relations=websites,
            )
        return replace(projected, website_relations=websites) if websites else projected
