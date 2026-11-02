"""Optional, platform-bound play structure; no collection or inferred mechanics."""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.sources.itad_projection import Closed

MULTIPLAYER_RELATION_LIMIT = 64
MULTIPLAYER_PROJECTION_BYTES = 65_536
Id = Annotated[int, Field(gt=0, le=2_147_483_647)]
PlayerCount = Annotated[int, Field(ge=0, le=2_147_483_647)]
type RowGap = Literal[
    "invalid_row", "foreign_game", "duplicate_id", "conflicting_platform"
]
type FieldGap = Literal[
    "not_returned",
    "null",
    "empty",
    "invalid_shape",
    "too_many_relations",
    "no_valid_rows",
]


class MultiplayerPlatform(Closed):
    id: Id
    name: str | None = Field(default=None, min_length=1, max_length=96)

    @field_validator("name")
    @classmethod
    def safe_name(cls, value: str | None) -> str | None:
        if value is not None and (
            value != value.strip()
            or len(value.encode("utf-8")) > 384
            or any(unicodedata.category(c) in {"Cc", "Cf", "Cs"} for c in value)
        ):
            raise ValueError("Unsafe platform label.")
        return value


class MultiplayerFeatures(Closed):
    campaigncoop: bool | None = None
    dropin: bool | None = None
    lancoop: bool | None = None
    offlinecoop: bool | None = None
    onlinecoop: bool | None = None
    splitscreen: bool | None = None
    splitscreenonline: bool | None = None
    offlinecoopmax: PlayerCount | None = None
    offlinemax: PlayerCount | None = None
    onlinecoopmax: PlayerCount | None = None
    onlinemax: PlayerCount | None = None

    @model_validator(mode="after")
    def compatible_counts(self) -> Self:
        for support, coop, total in (
            (self.offlinecoop, self.offlinecoopmax, self.offlinemax),
            (self.onlinecoop, self.onlinecoopmax, self.onlinemax),
        ):
            # Supplier zero is retained, but supplies no usable player ceiling.
            if coop and (support is False or (total and coop > total)):
                raise ValueError("Contradictory co-op support or player ceiling.")
        return self


class MultiplayerRow(Closed):
    source_index: int = Field(ge=0, lt=MULTIPLAYER_RELATION_LIMIT)
    id: Id
    game: Id
    platform: MultiplayerPlatform | None = None
    features: MultiplayerFeatures

    @property
    def locator(self) -> str:
        return f"/multiplayer_modes/{self.source_index}"


class MultiplayerOmission(Closed):
    source_index: int = Field(ge=0, lt=MULTIPLAYER_RELATION_LIMIT)
    reason: RowGap


def _conflicts(
    rows: list[MultiplayerRow] | tuple[MultiplayerRow, ...],
) -> dict[int, RowGap]:
    ids: dict[int, list[MultiplayerRow]] = {}
    platforms: dict[int, list[MultiplayerRow]] = {}
    for row in rows:
        ids.setdefault(row.id, []).append(row)
        if row.platform is not None:
            platforms.setdefault(row.platform.id, []).append(row)
    result: dict[int, RowGap] = {}
    for same_platform in platforms.values():
        known: dict[str, object] = {}
        conflict = False
        for row in same_platform:
            assert row.platform is not None
            values = {"name": row.platform.name, **row.features.model_dump()}
            for key, value in values.items():
                if value is None or (type(value) is int and value == 0):
                    continue
                if key in known and known[key] != value:
                    conflict = True
                known[key] = value
        try:
            MultiplayerFeatures.model_validate(
                {key: value for key, value in known.items() if key != "name"}
            )
        except ValueError:
            # Separate rows can also disagree across support/count fields.
            conflict = True
        if conflict:
            result.update(
                (row.source_index, "conflicting_platform") for row in same_platform
            )
    for same_id in ids.values():
        if len(same_id) > 1:
            result.update((row.source_index, "duplicate_id") for row in same_id)
    return result


class IgdbMultiplayerModes(Closed):
    version: Literal["igdb-multiplayer-modes-v1"] = "igdb-multiplayer-modes-v1"
    igdb_id: Id
    retrieved_at: datetime
    scope: Literal["exact_igdb_game_record"] = "exact_igdb_game_record"
    completeness: Literal["bounded_supplier_list"] = "bounded_supplier_list"
    absence: Literal["unknown_not_unsupported"] = "unknown_not_unsupported"
    zero_ceiling: Literal["retained_not_a_known_player_limit"] = (
        "retained_not_a_known_player_limit"
    )
    state: Literal["available", "partial", "unavailable"]
    rows: tuple[MultiplayerRow, ...] = Field(
        default=(), max_length=MULTIPLAYER_RELATION_LIMIT
    )
    omissions: tuple[MultiplayerOmission, ...] = Field(
        default=(), max_length=MULTIPLAYER_RELATION_LIMIT
    )
    returned_count: int | None = Field(
        default=None, ge=0, le=MULTIPLAYER_RELATION_LIMIT
    )
    reason: FieldGap | None = None
    _utc = field_validator("retrieved_at")(utc)

    @model_validator(mode="after")
    def coherent(self) -> Self:
        indices = [row.source_index for row in self.rows] + [
            row.source_index for row in self.omissions
        ]
        if any(row.game != self.igdb_id for row in self.rows) or _conflicts(self.rows):
            raise ValueError("Conflicting or foreign multiplayer coverage.")
        if len(self.model_dump_json().encode("utf-8")) > MULTIPLAYER_PROJECTION_BYTES:
            raise ValueError("Multiplayer projection exceeds its byte ceiling.")
        if indices and sorted(indices) != list(range(self.returned_count or 0)):
            raise ValueError("Multiplayer positions do not cover the received list.")
        if self.state != "unavailable":
            if (
                not self.rows
                or self.reason is not None
                or self.returned_count != len(indices)
                or (self.state == "partial") != bool(self.omissions)
            ):
                raise ValueError("Multiplayer outcome differs from retained rows.")
        elif self.rows or self.reason is None:
            raise ValueError("Unavailable multiplayer coverage cannot publish rows.")
        elif self.reason == "no_valid_rows":
            if not self.omissions or self.returned_count != len(self.omissions):
                raise ValueError("Rejected multiplayer rows need exact accounting.")
        elif self.omissions:
            raise ValueError("Whole-field absence cannot invent row omissions.")
        elif self.reason == "empty":
            if self.returned_count != 0:
                raise ValueError("Empty multiplayer list requires zero received rows.")
        elif self.returned_count is not None:
            raise ValueError("Unknown multiplayer count cannot be invented.")
        return self


def project_igdb_multiplayer(
    payload: Mapping[str, object], igdb_id: int, retrieved_at: datetime
) -> IgdbMultiplayerModes:
    """A missing/malformed optional field never removes independent profile data."""

    def absent(reason: FieldGap, count: int | None = None) -> IgdbMultiplayerModes:
        return IgdbMultiplayerModes(
            igdb_id=igdb_id,
            retrieved_at=retrieved_at,
            state="unavailable",
            reason=reason,
            returned_count=count,
        )

    if "multiplayer_modes" not in payload:
        return absent("not_returned")
    raw_rows = payload["multiplayer_modes"]
    if raw_rows is None:
        return absent("null")
    if type(raw_rows) is not list:
        return absent("invalid_shape")
    if len(raw_rows) > MULTIPLAYER_RELATION_LIMIT:
        return absent("too_many_relations")
    if not raw_rows:
        return absent("empty", 0)
    rows: list[MultiplayerRow] = []
    omissions: list[MultiplayerOmission] = []
    for index, raw in enumerate(raw_rows):
        reason: RowGap = "invalid_row"
        try:
            if type(raw) is not dict:
                raise ValueError("Expanded multiplayer row required.")
            data = dict(raw)
            row_id = data.pop("id")
            game_id = data.pop("game")
            platform = data.pop("platform", None)
            if type(platform) is int:
                platform = {"id": platform}
            row = MultiplayerRow(
                source_index=index,
                id=row_id,
                game=game_id,
                platform=platform,
                features=MultiplayerFeatures(**data),
            )
            if row.game != igdb_id:
                reason = "foreign_game"
                raise ValueError("Foreign multiplayer row.")
            rows.append(row)
        except (ValueError, TypeError, KeyError):
            omissions.append(MultiplayerOmission(source_index=index, reason=reason))
    conflicts = _conflicts(rows)
    omissions.extend(
        MultiplayerOmission(source_index=index, reason=reason)
        for index, reason in conflicts.items()
    )
    rows = [row for row in rows if row.source_index not in conflicts]
    return IgdbMultiplayerModes(
        igdb_id=igdb_id,
        retrieved_at=retrieved_at,
        state=("partial" if omissions else "available") if rows else "unavailable",
        rows=tuple(rows),
        omissions=tuple(sorted(omissions, key=lambda row: row.source_index)),
        returned_count=len(raw_rows),
        reason=None if rows else "no_valid_rows",
    )
