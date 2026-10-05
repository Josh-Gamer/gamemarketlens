"""Revalidate the complete bounded reverse relationship in the profile response."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from game_market_intel.research_reports.edition_base import EditionBase
from game_market_intel.research_reports.edition_bundle import project_bundle_members
from game_market_intel.sources.igdb_critic_identity import (
    CriticBoundIgdbProfile,
    IgdbCriticGameProfileAdapter,
)
from game_market_intel.sources.igdb_edition_profile import _BaseProfileAdapter
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionError


def bundle_profile_query(selected_id: int) -> str:
    query = IgdbCriticGameProfileAdapter().build_query(selected_id)
    # Selected row plus five reverse members, with one overflow sentinel.
    return (
        query.replace(
            f"where id = {selected_id};",
            f"where id = {selected_id} | bundles = ({selected_id});",
            1,
        )
        .replace("fields ", "fields bundles,", 1)
        .replace("limit 1;", "limit 7;", 1)
    )


def split_bundle_profile(
    payload: Any,
    selected_id: int,
    base: EditionBase,
    *,
    retrieved_at: datetime,
) -> tuple[list[dict[str, Any]], CriticBoundIgdbProfile]:
    if (
        not base.bundle_members
        or selected_id != base.selected_igdb_id
        or type(payload) is not list
        or not 2 <= len(payload) <= 6
        or any(
            type(row) is not dict or type(row.get("id")) is not int for row in payload
        )
    ):
        raise IgdbGameProfileProjectionError
    selected = [row for row in payload if row["id"] == selected_id]
    others = [row for row in payload if row["id"] != selected_id]
    try:
        members = project_bundle_members(others, selected_id)
    except ValueError:
        raise IgdbGameProfileProjectionError from None
    if len(selected) != 1 or members != base.bundle_members:
        raise IgdbGameProfileProjectionError
    parent = next(row for row in others if row["id"] == base.igdb_id)
    projected = _BaseProfileAdapter(base).project(
        [{key: value for key, value in parent.items() if key != "bundles"}],
        base.igdb_id,
        retrieved_at=retrieved_at,
    )
    primary = {key: value for key, value in selected[0].items() if key != "bundles"}
    return [primary], projected
