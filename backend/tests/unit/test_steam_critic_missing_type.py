"""Exact independently verified Steam identity can survive an absent critic type."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.critic_cross_id import (
    steam_critic_cross_id,
    verified_base_steam_cross_id,
)
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.sources.opencritic_critic import (
    OpenCriticCriticSource,
    OpenCriticSourceError,
)
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.opencritic_fixtures import KEY, CriticFixture

if TYPE_CHECKING:
    import test_private_source_failures as service
else:
    from tests.unit import test_private_source_failures as service


def exact_scope() -> JointScope:
    scope = service.Admission().scope
    references = {
        "igdb": ("igdb:1950",),
        "steam_store": ("igdb:1950/steam:123456",),
        "steam_reviews": ("igdb:1950/steam:123456",),
        "opencritic": ("steam:123456/opencritic:42",),
    }
    bindings = tuple(
        row.model_copy(
            update={
                "evidence_references": references.get(
                    row.stream, row.evidence_references
                )
            }
        )
        for row in scope.bindings
    )
    return JointScope.model_validate({**scope.model_dump(), "bindings": bindings})


@pytest.mark.parametrize("absent", [False, True])
def test_missing_type_uses_exact_cross_id_without_review_discovery(
    absent: bool,
) -> None:
    fixture = CriticFixture()
    fixture.detail["type"] = None
    if absent:
        fixture.detail.pop("type")

    def reply(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/game/search":
            fixture.requests.append(request)
            return httpx.Response(
                200, json=[{"id": fixture.game_id, "name": fixture.title}]
            )
        return fixture.handle(request)

    source = OpenCriticCriticSource(
        SecretStr(KEY), transport=httpx.MockTransport(reply)
    )
    binding = asyncio.run(
        source.discover_binding(
            igdb_id=fixture.igdb_id,
            steam_app_id=fixture.app_id,
            title=fixture.title,
            revision=1,
            verified_steam_base=True,
        )
    )
    assert binding.steam_app_id == fixture.app_id
    assert binding.opencritic_game_id == fixture.game_id
    assert [row.url.path for row in fixture.requests] == ["/game/search", "/game/42"]


@pytest.mark.parametrize(
    "change",
    [
        {"steamId": None},
        {"steamId": "999"},
        {"steamId": 123456},
        {"steamId": "0123456"},
        {"type": "DLC"},
        {"type": "REMAKE"},
        {"type": False},
        {"id": 99},
        {"name": "Other Edition"},
    ],
)
def test_independent_base_proof_never_hides_supplier_conflicts(
    change: dict[str, Any],
) -> None:
    fixture = CriticFixture()
    fixture.detail["type"] = None
    fixture.detail.update(change)
    source = OpenCriticCriticSource(
        SecretStr(KEY), transport=httpx.MockTransport(fixture.handle)
    )
    with pytest.raises(OpenCriticSourceError):
        asyncio.run(
            source.acquire(
                igdb_id=fixture.igdb_id,
                steam_app_id=fixture.app_id,
                title=fixture.title,
                revision=1,
                expected_id=fixture.game_id,
                verified_steam_base=True,
            )
        )
    assert len(fixture.requests) == 1


@pytest.mark.parametrize(
    "kind",
    [
        "unknown",
        "dlc",
        "expansion",
        "remake",
        "remaster",
        "port",
        "version",
        "single_game_bundle",
    ],
)
def test_ambiguous_or_other_selected_types_never_gain_base_exception(kind: str) -> None:
    scope = exact_scope()
    bindings = tuple(
        row.model_copy(update={"game_type": kind}) if row.stream == "igdb" else row
        for row in scope.bindings
    )
    assert not verified_base_steam_cross_id(
        scope.model_copy(update={"bindings": bindings})
    )
    fixture = CriticFixture()
    source = OpenCriticCriticSource(
        SecretStr(KEY), transport=httpx.MockTransport(fixture.handle)
    )
    with pytest.raises(OpenCriticSourceError):
        asyncio.run(
            source.acquire(
                igdb_id=fixture.igdb_id,
                steam_app_id=fixture.app_id,
                title=fixture.title,
                revision=1,
                expected_id=fixture.game_id,
                selected_game_type=kind,
                verified_steam_base=True,
            )
        )
    assert fixture.requests == []


@pytest.mark.parametrize(
    "stream", ["igdb", "steam_store", "steam_reviews", "opencritic"]
)
def test_missing_cross_id_evidence_is_not_replaced_by_title(stream: str) -> None:
    scope = exact_scope()
    assert steam_critic_cross_id(scope)
    bindings = tuple(
        row.model_copy(update={"evidence_references": ("name:match",)})
        if row.stream == stream
        else row
        for row in scope.bindings
    )
    assert not steam_critic_cross_id(scope.model_copy(update={"bindings": bindings}))


@pytest.mark.parametrize("critic_failure", [False, True])
def test_joint_flow_roundtrip_retains_unknown_type_or_other_valid_sources(
    critic_failure: bool,
) -> None:
    fixtures, admission = JointFixtures(), service.Admission()
    admission.scope = exact_scope()
    fixtures.critic.detail["type"] = None
    if critic_failure:
        fixtures.failures["opencritic"] = 503
    result, _, model = service.run(fixtures, admission)
    assert isinstance(result, JointReportExport)
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
    assert len(model.calls) == 2 and admission.actions[-1] == "close"
    assert {"igdb", "steam_store", "steam_reviews"}.issubset(
        row.stream for row in result.report.source_records
    )
    if critic_failure:
        assert "opencritic" in admission.excluded and result.critic_evidence is None
    else:
        assert "opencritic" not in admission.excluded
        assert result.critic_evidence is not None
        projection = result.critic_evidence.projection
        assert projection.limitation == "opencritic_game_type_not_supplied"
        assert projection.coverage == "partial"
        assert projection.binding.selection_method == "official_steam_cross_id"
        assert "Game type is unknown." in result.markdown
