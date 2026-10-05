"""Finite IGDB reverse membership; never a Steam purchase-product identity."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, field_validator

from game_market_intel.sources.itad_projection import Closed

_BASE_TYPES = frozenset({"main game", "remake", "remaster", "port", "expanded game"})
_ADDON_TYPES = frozenset(
    {"dlc addon", "dlc add-on", "dlc", "expansion", "episode", "pack", "pack / addon"}
)
BUNDLE_DIAGNOSTIC_TYPES = (
    _BASE_TYPES
    | _ADDON_TYPES
    | frozenset(
        {
            "game",
            "bundle",
            "soundtrack",
            "invalid",
            "overflow",
            "missing",
            "unrecognized",
        }
    )
)


def bundle_kind_diagnostics(payload: Any) -> tuple[str, ...]:
    """Only finite categories; never retain IDs, titles or arbitrary provider text."""
    if type(payload) is not list:
        return ("invalid",)
    if len(payload) > 6:
        return ("overflow",)
    kinds: list[str] = []
    for row in payload:
        value = row.get("game_type") if type(row) is dict else None
        value = value.get("type") if type(value) is dict else None
        kind = (
            value.casefold() if type(value) is str and len(value) <= 80 else "missing"
        )
        kinds.append(kind if kind in BUNDLE_DIAGNOSTIC_TYPES else "unrecognized")
    return tuple(kinds)


class EditionBundleMember(Closed):
    igdb_id: int = Field(strict=True, ge=1, le=9_007_199_254_740_991)
    title: str = Field(min_length=1, max_length=180)
    game_type: Literal[
        "main game",
        "remake",
        "remaster",
        "port",
        "expanded game",
        "dlc addon",
        "dlc add-on",
        "dlc",
        "expansion",
        "episode",
        "pack",
        "pack / addon",
    ]
    parent_igdb_id: int | None = Field(
        default=None, strict=True, ge=1, le=9_007_199_254_740_991
    )

    @field_validator("title")
    @classmethod
    def safe_title(cls, value: str) -> str:
        if value != value.strip() or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Invalid bundle member title.")
        return value


def bundle_base(
    selected_id: int, members: tuple[EditionBundleMember, ...]
) -> EditionBundleMember:
    ids = tuple(row.igdb_id for row in members)
    bases = [row for row in members if row.game_type in _BASE_TYPES]
    if (
        not 1 <= len(members) <= 5
        or ids != tuple(sorted(set(ids)))
        or selected_id in ids
        or len(bases) != 1
        or bases[0].parent_igdb_id is not None
        or any(
            row.game_type not in _ADDON_TYPES or row.parent_igdb_id != bases[0].igdb_id
            for row in members
            if row is not bases[0]
        )
    ):
        raise ValueError("Bundle must have one base and only its own recorded add-ons.")
    return bases[0]


def project_bundle_members(
    payload: Any, selected_id: int
) -> tuple[EditionBundleMember, ...]:
    """All returned reverse rows count; overflow or uncertain types fail closed."""
    if type(payload) is not list or not 1 <= len(payload) <= 5:
        raise ValueError("Bundle membership is absent or exceeds the bound.")
    members: list[EditionBundleMember] = []
    for row in payload:
        if type(row) is not dict:
            raise ValueError("Invalid bundle membership row.")
        links, kind, parent = (
            row.get("bundles"),
            row.get("game_type"),
            row.get("parent_game"),
        )
        if (
            type(links) is not list
            or not 1 <= len(links) <= 32
            or any(type(key) is not int or key <= 0 for key in links)
            or len(set(links)) != len(links)
            or selected_id not in links
            or type(kind) is not dict
            or type(kind.get("type")) is not str
            or row.get("version_parent") is not None
            or row.get("version_title") is not None
            or parent is not None
            and (type(parent) is not dict or type(parent.get("id")) is not int)
        ):
            raise ValueError("Unverified bundle relationship.")
        members.append(
            EditionBundleMember.model_validate(
                {
                    "igdb_id": row.get("id"),
                    "title": row.get("name"),
                    "game_type": kind["type"].casefold(),
                    "parent_igdb_id": parent["id"] if parent is not None else None,
                }
            )
        )
    result = tuple(sorted(members, key=lambda item: item.igdb_id))
    bundle_base(selected_id, result)
    return result
