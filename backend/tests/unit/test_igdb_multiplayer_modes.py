"""Play structure preserves source uncertainty and isolates optional-field faults."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from game_market_intel.sources.igdb_multiplayer_modes import (
    MULTIPLAYER_PROJECTION_BYTES,
    IgdbMultiplayerModes,
    project_igdb_multiplayer,
)

NOW = datetime(2026, 10, 29, tzinfo=UTC)


def row(**changes: Any) -> dict[str, Any]:
    return {"id": 7, "game": 42, "platform": {"id": 6, "name": "PC"}, **changes}


def project(*rows: object) -> IgdbMultiplayerModes:
    return project_igdb_multiplayer({"multiplayer_modes": list(rows)}, 42, NOW)


@pytest.mark.parametrize(
    ("payload", "reason", "count"),
    [
        ({}, "not_returned", None),
        ({"multiplayer_modes": None}, "null", None),
        ({"multiplayer_modes": []}, "empty", 0),
        ({"multiplayer_modes": {}}, "invalid_shape", None),
        ({"multiplayer_modes": "7"}, "invalid_shape", None),
        ({"multiplayer_modes": [row()] * 65}, "too_many_relations", None),
    ],
)
def test_absent_is_unknown_not_single_player(
    payload: dict[str, object], reason: str, count: int | None
) -> None:
    result = project_igdb_multiplayer(payload, 42, NOW)
    assert result.state == "unavailable" and result.reason == reason
    assert result.returned_count == count and not result.rows
    assert result.absence == "unknown_not_unsupported"


def test_platforms_and_each_explicit_mode_remain_distinct() -> None:
    result = project(
        row(offlinecoop=True, offlinecoopmax=4, offlinemax=4, splitscreen=True),
        row(
            id=8,
            platform={"id": 48, "name": "Console"},
            onlinecoop=True,
            onlinecoopmax=2,
            onlinemax=8,
            campaigncoop=True,
            dropin=False,
            splitscreenonline=False,
            lancoop=None,
        ),
    )
    assert result.state == "available" and result.returned_count == 2
    pc, console = result.rows
    assert pc.platform and pc.platform.id == 6
    assert pc.features.offlinecoop is True and pc.features.onlinecoop is None
    assert pc.features.offlinecoopmax == 4 and pc.features.splitscreen is True
    assert console.platform and console.platform.id == 48
    assert console.features.onlinecoopmax == 2 and console.features.onlinemax == 8
    assert console.features.campaigncoop is True
    assert console.features.dropin is False and console.features.lancoop is None
    assert console.locator == "/multiplayer_modes/1"
    assert IgdbMultiplayerModes.model_validate_json(result.model_dump_json()) == result


def test_missing_platform_and_zero_are_not_invented_scope_or_player_limit() -> None:
    result = project(row(platform=None, onlinecoop=False, onlinecoopmax=0, onlinemax=0))
    assert result.rows[0].platform is None
    assert result.rows[0].features.onlinecoop is False
    assert result.rows[0].features.onlinecoopmax == 0
    assert result.zero_ceiling == "retained_not_a_known_player_limit"
    assert result.rows[0].features.offlinecoopmax is None
    assert project(row(platform=6)).rows[0].platform is not None


@pytest.mark.parametrize(
    "bad",
    [
        row(id=True),
        row(game="42"),
        row(platform=False),
        row(platform="6"),
        row(platform={"id": 6, "name": " PC"}),
        row(platform={"id": 6, "name": "P" + chr(0x202E) + "C"}),
        row(offlinecoop=1),
        row(onlinecoop="false"),
        row(onlinemax=True),
        row(onlinecoopmax=-1),
        row(onlinemax=2_147_483_648),
        row(offlinecoop=False, offlinecoopmax=4),
        row(onlinecoop=True, onlinecoopmax=4, onlinemax=2),
        row(unrequested_private_field="must not retain"),
        {"id": 7},
        7,
    ],
)
def test_bad_optional_row_does_not_remove_valid_other_platform(bad: object) -> None:
    result = project(bad, row(id=9, platform=48, onlinecoop=True))
    assert result.state == "partial"
    assert [value.source_index for value in result.rows] == [1]
    assert result.omissions[0].source_index == 0
    assert result.omissions[0].reason == "invalid_row"
    assert "must not retain" not in result.model_dump_json()


def test_foreign_game_and_duplicate_ids_are_explicit_omissions() -> None:
    result = project(
        row(), row(id=7, platform=48), row(id=8, game=43), row(id=9, platform=49)
    )
    assert [value.id for value in result.rows] == [9]
    assert [value.reason for value in result.omissions] == [
        "duplicate_id",
        "duplicate_id",
        "foreign_game",
    ]


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ({"onlinecoop": True}, {"onlinecoop": False}),
        ({"onlinecoopmax": 2}, {"onlinecoopmax": 4}),
        ({"onlinecoop": False}, {"onlinecoopmax": 2}),
        ({"offlinecoopmax": 4}, {"offlinemax": 2}),
        (
            {"platform": {"id": 6, "name": "PC"}},
            {"platform": {"id": 6, "name": "Other"}},
        ),
    ],
)
def test_same_platform_conflicts_exclude_all_sides(
    left: dict[str, object], right: dict[str, object]
) -> None:
    result = project(row(**left), row(id=8, **right), row(id=9, platform=48))
    assert [value.id for value in result.rows] == [9]
    assert {value.reason for value in result.omissions} == {"conflicting_platform"}


def test_complementary_unknowns_keep_separate_platforms() -> None:
    result = project(
        row(onlinecoop=None, onlinecoopmax=0),
        row(id=8, onlinecoop=True, onlinecoopmax=2),
        row(id=9, platform=48, onlinecoop=False),
        row(id=10, platform=None, onlinecoop=True),
    )
    assert result.state == "available" and len(result.rows) == 4
    assert result.rows[0].features.onlinecoop is None
    assert result.rows[2].features.onlinecoop is False
    assert result.rows[3].platform is None


def test_invalid_only_records_exact_count_without_fabricated_absence() -> None:
    result = project(row(onlinecoop="yes"))
    assert result.state == "unavailable" and result.reason == "no_valid_rows"
    assert result.returned_count == 1 and len(result.omissions) == 1


def test_maximum_valid_projection_is_bounded_without_silent_trimming() -> None:
    result = project(
        *[
            row(
                id=2_147_483_584 + i,
                platform={"id": 2_147_483_584 + i, "name": chr(0x1F3AE) * 96},
                campaigncoop=True,
                dropin=False,
                lancoop=True,
                offlinecoop=True,
                onlinecoop=True,
                splitscreen=True,
                splitscreenonline=True,
                offlinecoopmax=2_147_483_647,
                offlinemax=2_147_483_647,
                onlinecoopmax=2_147_483_647,
                onlinemax=2_147_483_647,
            )
            for i in range(64)
        ]
    )
    assert result.state == "available" and len(result.rows) == 64
    assert len(result.model_dump_json().encode("utf-8")) <= MULTIPLAYER_PROJECTION_BYTES


@pytest.mark.parametrize(
    "kind", ["foreign", "position", "count", "state", "gap", "duplicate"]
)
def test_saved_contract_rejects_tampered_binding_and_coverage(kind: str) -> None:
    data = project(row()).model_dump()
    if kind == "foreign":
        data["rows"][0]["game"] = 43
    elif kind == "position":
        data["rows"][0]["source_index"] = 1
    elif kind == "count":
        data["returned_count"] = None
    elif kind == "state":
        data["state"] = "partial"
    elif kind == "gap":
        data["reason"] = "empty"
    else:
        data["rows"] = (data["rows"][0], deepcopy(data["rows"][0]))
        data["returned_count"] = 2
    with pytest.raises(ValidationError):
        IgdbMultiplayerModes.model_validate(data)


def test_source_unchanged_and_retrieval_is_not_update_time() -> None:
    payload = {
        "id": 42,
        "summary": "Independent evidence.",
        "multiplayer_modes": [row()],
    }
    before = deepcopy(payload)
    result = project_igdb_multiplayer(payload, 42, NOW)
    assert payload == before
    assert result.retrieved_at == NOW and "updated_at" not in result.model_dump()
