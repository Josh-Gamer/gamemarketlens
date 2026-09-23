"""Synthetic missing-type acceptance for the one explicitly approved base-game scope."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from game_market_intel.api.igdb_opencritic_report import (
    opencritic_run_data,
    opencritic_save_request,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistoryLineageRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.research_reports.selected_igdb_opencritic_export import (
    SelectedIgdbOpenCriticExport,
)
from game_market_intel.sources.opencritic_critic import (
    OpenCriticCriticSource,
    OpenCriticInitialScope,
    OpenCriticSnapshot,
    OpenCriticSourceError,
)

if TYPE_CHECKING:
    from test_opencritic_report import selected, service
else:
    from tests.unit.test_opencritic_report import (
        selected,
        service,
    )
from tools.verification.opencritic_fixtures import KEY, NOW, CriticFixture, CriticModel


def confirmed_fixture() -> CriticFixture:
    fixture = CriticFixture()
    fixture.igdb_id, fixture.game_id, fixture.app_id = 14593, 4002, 367520
    fixture.title = "Hollow Knight"
    fixture.detail.update(
        id=4002,
        name=fixture.title,
        steamId="367520",
        type=None,
        url="https://opencritic.com/game/4002/hollow-knight",
    )
    for row in fixture.high + fixture.low:
        row["game"] = {"id": 4002}
    return fixture


def initial_scope() -> OpenCriticInitialScope:
    return OpenCriticInitialScope(
        igdb_id=14593,
        steam_app_id=367520,
        opencritic_game_id=4002,
        selection_method="resolve_from_detail",
        allow_missing_game_type=True,
    )


def acquire(fixture: CriticFixture, *, allowed: bool = True) -> OpenCriticSnapshot:
    return asyncio.run(
        OpenCriticCriticSource(
            SecretStr(KEY),
            transport=httpx.MockTransport(fixture.handle),
            utc_clock=lambda: NOW,
        ).acquire(
            igdb_id=fixture.igdb_id,
            steam_app_id=fixture.app_id,
            title=fixture.title,
            revision=1,
            expected_id=fixture.game_id,
            selection_method="resolve_from_detail",
            allow_missing_game_type=allowed,
        )
    )


@pytest.mark.parametrize("missing", [False, True])
def test_explicit_scope_preserves_unknown_type_and_request_bound(missing: bool) -> None:
    fixture = confirmed_fixture()
    if missing:
        del fixture.detail["type"]
    snapshot = acquire(fixture)
    assert snapshot.limitation == "opencritic_game_type_not_supplied"
    assert snapshot.coverage == "partial"
    assert snapshot.binding.selection_method == "official_steam_cross_id"
    assert len(fixture.requests) == 3
    assert "BASE" not in snapshot.model_dump_json()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("type", "DLC"),
        ("type", "REMAKE"),
        ("type", "REMASTER"),
        ("type", ""),
        ("type", False),
        ("id", 4003),
        ("name", "Hollow Knight: Silksong"),
        ("steamId", "999999"),
    ],
)
def test_confirmed_missing_type_never_overrides_conflicts(
    field: str, value: object
) -> None:
    fixture = confirmed_fixture()
    fixture.detail[field] = value
    with pytest.raises(OpenCriticSourceError):
        acquire(fixture)
    assert len(fixture.requests) == 1


def test_default_and_other_game_remain_closed() -> None:
    fixture = confirmed_fixture()
    with pytest.raises(OpenCriticSourceError):
        acquire(fixture, allowed=False)
    assert len(fixture.requests) == 1
    other = CriticFixture()
    other.detail["type"] = None
    with pytest.raises(OpenCriticSourceError):
        acquire(other)
    assert other.requests == []
    with pytest.raises(ValidationError):
        OpenCriticInitialScope.model_validate_json(
            json.dumps(
                {**initial_scope().model_dump(mode="json"), "opencritic_game_id": 43}
            )
        )


def test_missing_type_and_review_failure_both_survive() -> None:
    fixture = confirmed_fixture()
    original = fixture.handle

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path.startswith("/review/"):
            fixture.requests.append(request)
            return httpx.Response(429)
        return original(request)

    snapshot = asyncio.run(
        OpenCriticCriticSource(
            SecretStr(KEY), transport=httpx.MockTransport(handle), utc_clock=lambda: NOW
        ).acquire(
            igdb_id=14593,
            steam_app_id=367520,
            title="Hollow Knight",
            revision=1,
            expected_id=4002,
            selection_method="resolve_from_detail",
            allow_missing_game_type=True,
        )
    )
    assert (
        snapshot.limitation
        == "opencritic_game_type_not_supplied; opencritic_rate_limited"
    )
    assert len(fixture.requests) == 2
    assert not snapshot.reviews


def missing_type_report() -> dict[str, Any]:
    fixture, model = confirmed_fixture(), CriticModel()
    result = asyncio.run(
        service(fixture, model, confirmed=initial_scope()).run(selected(fixture))
    )
    data, descriptor = opencritic_run_data(selected(fixture), result)
    prepared = prepare_automatic_report_publication(
        opencritic_save_request(
            data, descriptor, AutomaticReportHistoryLineageRequest()
        )
    )
    assert model.calls == ["extraction", "selection"]
    assert len(fixture.queries) == 1 and len(fixture.requests) == 3
    outer = SelectedIgdbOpenCriticExport.model_validate_json(
        prepared.report_json_bytes, strict=True
    )
    assert outer.markdown.encode() == prepared.report_markdown_bytes
    assert (
        outer.critic_evidence.source.projection.limitation
        == "opencritic_game_type_not_supplied"
    )
    assert b"opencritic" in prepared.report_markdown_bytes
    return data


def test_real_report_and_canonical_originals_preserve_type_limitation() -> None:
    missing_type_report()
