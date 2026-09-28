"""Closed configuration and zero credential access before exact visual admission."""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.publication.visual_configuration import (
    VISUAL_KEY,
    SavedReportVisualConfiguration,
    load_visual_configuration,
)

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
    from test_render_entry import render_inputs
else:
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_render_entry import render_inputs

NOW = datetime(2026, 9, 28, 7, 0, tzinfo=UTC)


def visual_config() -> SavedReportVisualConfiguration:
    return SavedReportVisualConfiguration(
        "saved-report-visual-v1",
        UUID(int=91),
        UUID(int=92),
        "report-0123456789ab",
        "a" * 64,
        14593,
        NOW,
        NOW + timedelta(minutes=45),
        1,
        1,
        8388608,
        "private-owner",
        "synthetic:private-web-and-author-pdf",
    )


class NoImageSecrets(Mapping[str, str]):
    def __init__(self, values: dict[str, str]) -> None:
        self._data = values

    def __getitem__(self, key: str) -> str:
        if key in {"GMI_BFF_IGDB_CLIENT_ID", "GMI_BFF_IGDB_CLIENT_SECRET"}:
            raise AssertionError("Image credentials read before exact permission")
        return self._data[key]

    def __contains__(self, key: object) -> bool:
        return key in self._data

    def __iter__(self) -> Iterator[str]:
        return iter(self._data.keys())

    def __len__(self) -> int:
        return len(self._data)


@pytest.mark.parametrize("configured", [None, "disabled", "active", "expired"])
def test_closed_research_config_never_reads_image_credentials(
    configured: str | None,
) -> None:
    values = synthetic_configuration() | {"GMI_BFF_RESEARCH_MODE": "closed"}
    if configured in {"active", "expired"}:
        values[VISUAL_KEY] = json.dumps(visual_config().document())
    elif configured is not None:
        values[VISUAL_KEY] = configured
    result = load_bff_application_configuration(NoImageSecrets(values))
    assert result is not None
    assert (result.saved_visual is not None) == (configured in {"active", "expired"})
    assert result.research.igdb_client_id is None
    assert result.research.igdb_client_secret is None


def test_web_and_render_snapshots_do_not_eagerly_read_image_keys(
    tmp_path: Path,
) -> None:
    from game_market_intel.api.protected_web_app import create_protected_web_app
    from game_market_intel.api.render_entry import prepare_render_app

    values = render_inputs(tmp_path)
    values["GMI_BFF_RESEARCH_MODE"] = "closed"
    prepare_render_app(NoImageSecrets(values))
    create_protected_web_app(NoImageSecrets(values))
    for key in ("GMI_BFF_IGDB_CLIENT_ID", "GMI_BFF_IGDB_CLIENT_SECRET"):
        values.pop(key)
    prepare_render_app(NoImageSecrets(values))


@pytest.mark.parametrize(
    "field,value",
    (
        ("version", "other"),
        ("owner_user_id", "guessed"),
        ("report_id", "other"),
        ("canonical_sha256", "a" * 63),
        ("game_id", True),
        ("game_id", 0),
        ("game_id", "14593"),
        ("web_preparations", 2),
        ("pdf_preparations", False),
        ("bytes_per_preparation", 8388609),
        ("delivery", "public"),
        ("starts_at", "2026-09-28T07:00:00+00:00"),
        ("ends_at", "2026-09-28T09:00:00Z"),
        ("use_basis", ""),
        ("use_basis", "x" * 501),
        ("extra", "url"),
    ),
)
def test_illegal_visual_configuration_is_closed(field: str, value: object) -> None:
    document = visual_config().document() | {field: value}
    with pytest.raises(ValueError, match="configuration is invalid"):
        load_visual_configuration({VISUAL_KEY: json.dumps(document)})


@pytest.mark.parametrize(
    "raw", ["", "null", "[]", "{}", "x" * 2049, '{"version":"a","version":"b"}']
)
def test_malformed_visual_configuration_is_closed(raw: str) -> None:
    with pytest.raises(ValueError, match="configuration is invalid"):
        load_visual_configuration({VISUAL_KEY: raw})


def test_exact_owner_report_hash_game_use_and_window() -> None:
    c = visual_config()
    loaded = load_visual_configuration({VISUAL_KEY: json.dumps(c.document())})
    assert loaded == c
    for use in ("web", "pdf"):
        assert c.permits(
            c.owner_user_id, c.report_id, c.canonical_sha256, c.game_id, use, NOW
        )
    for owner, report, digest, game, now in (
        (UUID(int=93), c.report_id, c.canonical_sha256, c.game_id, NOW),
        (c.owner_user_id, "report-aaaaaaaaaaaa", c.canonical_sha256, c.game_id, NOW),
        (c.owner_user_id, c.report_id, "b" * 64, c.game_id, NOW),
        (c.owner_user_id, c.report_id, c.canonical_sha256, 1, NOW),
        (
            c.owner_user_id,
            c.report_id,
            c.canonical_sha256,
            c.game_id,
            NOW - timedelta(seconds=1),
        ),
        (c.owner_user_id, c.report_id, c.canonical_sha256, c.game_id, c.ends_at),
    ):
        assert not c.permits(owner, report, digest, game, "web", now)
