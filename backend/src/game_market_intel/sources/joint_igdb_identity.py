"""Reuse the exact IGDB identity query, preserving known conflicts as hard stops."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from game_market_intel.research_reports.joint_contract import JointScope, JointStop
from game_market_intel.sources.igdb_critic_identity import (
    CriticBoundIgdbProfile,
    IgdbCriticGameProfileAdapter,
)


class JointIgdbIdentityAdapter(IgdbCriticGameProfileAdapter):
    def __init__(self, scope: JointScope, *, auxiliary_conflicts: bool = False) -> None:
        self.scope = scope
        self.auxiliary_conflicts = auxiliary_conflicts

    def project(
        self,
        payload: Any,
        requested_id: int,
        *,
        retrieved_at: datetime,
    ) -> CriticBoundIgdbProfile:
        selected = self.scope.research_object
        if type(payload) is list and len(payload) == 1 and type(payload[0]) is dict:
            row = payload[0]
            game_type = row.get("game_type")
            if (
                type(row.get("id")) is int
                and row["id"] != requested_id
                or type(row.get("name")) is str
                and row["name"].casefold() != selected.title.casefold()
                or row.get("parent_game") is not None
                or row.get("version_parent") is not None
                or type(game_type) is dict
                and type(game_type.get("name")) is str
                and game_type["name"].casefold() != "main game"
            ):
                raise JointStop("identity_conflict")
        projected = super().project(payload, requested_id, retrieved_at=retrieved_at)
        steam = next(
            (
                binding
                for binding in self.scope.bindings
                if binding.stream in ("steam_store", "steam_reviews")
            ),
            None,
        )
        if (
            not self.auxiliary_conflicts
            and steam is not None
            and projected.steam_app_id is not None
            and str(projected.steam_app_id) != steam.provider_id
        ):
            raise JointStop("identity_conflict")
        return projected
