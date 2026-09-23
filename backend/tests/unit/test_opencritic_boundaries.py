"""Bounded candidate identity and adversarial transport regressions."""

from __future__ import annotations

import asyncio
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from pydantic import SecretStr, ValidationError
from starlette.types import Receive, Scope, Send

from game_market_intel.api.render_entry import RenderFreeIngress, RenderPreparationError
from game_market_intel.sources.igdb_critic_identity import IgdbCriticGameProfileAdapter
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionError
from game_market_intel.sources.opencritic_critic import (
    OpenCriticBinding,
    OpenCriticCriticSource,
    OpenCriticSourceError,
)
from tools.verification.opencritic_fixtures import NOW, CriticFixture, CriticModel

if TYPE_CHECKING:
    from test_opencritic_report import binding, selected, service
else:
    from tests.unit.test_opencritic_report import binding, selected, service


class NoCrossIdFixture(CriticFixture):
    def bound_payload(self) -> list[dict[str, Any]]:
        value = super().bound_payload()
        value[0].pop("external_games")
        return value


@pytest.mark.parametrize("missing", ["igdb", "opencritic", "both"])
def test_explicit_candidate_retains_confirmation_in_original_and_child(
    missing: str,
) -> None:
    fixture = NoCrossIdFixture() if missing in {"igdb", "both"} else CriticFixture()
    if missing in {"opencritic", "both"}:
        fixture.detail.pop("steamId")
    model = CriticModel()
    confirmed = binding(fixture).model_copy(
        update={
            "steam_app_id": None if missing in {"igdb", "both"} else fixture.app_id,
            "selection_method": "author_confirmed_candidate",
        }
    )
    runner = service(fixture, model, confirmed=confirmed)
    result = asyncio.run(runner.run(selected(fixture), expected_binding=confirmed))
    assert result.snapshot.binding == confirmed
    assert len(fixture.requests) == 3 and model.calls == ["extraction", "selection"]
    wrong = confirmed.model_copy(update={"opencritic_game_id": 43})
    with pytest.raises(OpenCriticSourceError, match="identity"):
        asyncio.run(runner.run(selected(fixture), expected_binding=wrong))
    assert len(fixture.requests) == 3 and len(fixture.queries) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"steamId": "999"},
        {"name": "Clockwork Orchard Remastered"},
        {"type": "DLC"},
        {},  # Both cross-IDs exist: use official matching instead of manual override.
    ],
)
def test_confirmation_cannot_override_conflict_or_official_link(
    change: dict[str, Any],
) -> None:
    fixture, model = CriticFixture(), CriticModel()
    fixture.detail.update(change)
    confirmed = binding(fixture).model_copy(
        update={
            "selection_method": "author_confirmed_candidate",
        }
    )
    with pytest.raises(OpenCriticSourceError, match="identity"):
        asyncio.run(service(fixture, model, confirmed=confirmed).run(selected(fixture)))
    assert len(fixture.requests) == 1 and not model.calls


def test_confirmation_needs_exact_id_and_official_needs_cross_id_before_http() -> None:
    calls: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        raise AssertionError("No request permitted")

    source = OpenCriticCriticSource(
        SecretStr("synthetic"), transport=httpx.MockTransport(handle)
    )
    with pytest.raises(OpenCriticSourceError, match="identity"):
        asyncio.run(
            source.acquire(
                igdb_id=11,
                steam_app_id=None,
                title="Clockwork Orchard",
                revision=1,
                expected_id=42,
            )
        )
    with pytest.raises(OpenCriticSourceError, match="identity"):
        asyncio.run(
            source.acquire(
                igdb_id=11,
                steam_app_id=None,
                title="Clockwork Orchard",
                revision=1,
                selection_method="author_confirmed_candidate",
            )
        )
    with pytest.raises(ValidationError):
        OpenCriticBinding(
            igdb_id=11, steam_app_id=None, selection_revision=1, opencritic_game_id=42
        )
    assert not calls


def test_igdb_duplicate_cross_id_and_non_base_game_reject() -> None:
    fixture, adapter = CriticFixture(), IgdbCriticGameProfileAdapter()
    duplicate = fixture.bound_payload()
    duplicate[0]["external_games"] *= 2
    wrong_version = fixture.bound_payload()
    wrong_version[0]["game_type"] = {"id": 8, "type": "Remake"}
    for payload in (duplicate, wrong_version):
        with pytest.raises(IgdbGameProfileProjectionError):
            adapter.project(payload, fixture.igdb_id, retrieved_at=NOW)


@pytest.mark.parametrize("failure", ["timeout", "redirect", "bad_json", "oversize"])
def test_detail_transport_stops_once_and_redacts(failure: str, caplog: Any) -> None:
    calls = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if failure == "timeout":
            raise httpx.ReadTimeout("PRIVATE_ERROR_SENTINEL")
        if failure == "redirect":
            return httpx.Response(302, headers={"Location": "https://evil.example/a"})
        return httpx.Response(
            200, content=b"{bad" if failure == "bad_json" else b"x" * 262145
        )

    source = OpenCriticCriticSource(
        SecretStr("PRIVATE_KEY_SENTINEL"), transport=httpx.MockTransport(handle)
    )
    with pytest.raises(OpenCriticSourceError) as error:
        asyncio.run(
            source.acquire(
                igdb_id=11,
                steam_app_id=123456,
                title="Clockwork Orchard",
                revision=1,
                expected_id=42,
            )
        )
    assert len(calls) == 1
    assert "PRIVATE_" not in str(error.value) + repr(source) + caplog.text


def test_ten_outlets_opposite_pages_scales_and_unscored_do_not_become_zero() -> None:
    fixture, model = CriticFixture(), CriticModel()
    fixture.high = [
        fixture.review(i, 100 - i, "Invented positive excerpt.") for i in range(1, 11)
    ]
    fixture.low = [
        fixture.review(i, i, "Invented negative excerpt.") for i in range(11, 21)
    ]
    fixture.high.reverse()
    fixture.low.reverse()
    fixture.high[0]["npScore"] = -1
    result = asyncio.run(service(fixture, model).run(selected(fixture)))
    rows = result.snapshot.reviews
    assert len(rows) == 10
    assert [r.outlet_id for r in rows] == list(range(1, 6)) + list(range(11, 16))
    assert result.snapshot.returned_review_count == 20
    assert result.snapshot.excluded_review_count == 10
    assert len(fixture.requests) == 3


@pytest.mark.parametrize("base", [1, 10, 20])
def test_scale_division_is_derived_and_nonrecommendation_is_not_a_denominator(
    base: int,
) -> None:
    fixture, model = CriticFixture(), CriticModel()
    fixture.high[0]["ScoreFormat"]["base"] = base
    fixture.high[0]["npScore"] = -1
    row = asyncio.run(service(fixture, model).run(selected(fixture))).snapshot.reviews[
        0
    ]
    assert row.original_numeric_score == Decimal(95) / base
    assert row.recommendation_signal == -1


@pytest.mark.parametrize("families", [(), ("combined",), ("igdb_itad_price_snapshot",)])
def test_ingress_rejects_wrong_critic_family(families: tuple[str, ...]) -> None:
    async def child(scope: Scope, receive: Receive, send: Send) -> None:
        raise AssertionError("Not executed")

    with pytest.raises(RenderPreparationError):
        RenderFreeIngress(
            child,
            host="synthetic.example",
            research_mode="opencritic_selected",
            research_families=families,
        )


def test_ingress_unified_generate_and_same_scope_child_only() -> None:
    async def child(scope: Scope, receive: Receive, send: Send) -> None:
        raise AssertionError("Not executed")

    ingress = RenderFreeIngress(
        child,
        host="synthetic.example",
        research_mode="opencritic_selected",
        research_families=("igdb_opencritic_critic_evidence",),
    )
    for path in [
        "/api/v1/research-reports/available-sources",
        "/api/v1/reports/report-0123456789ab/regeneration-intents",
        "/api/v1/research-reports/regeneration-intents/run",
    ]:
        assert ingress._allows_research({"path": path, "method": "POST"})
    for path in [
        "/api/v1/research-reports/igdb-itad-price-snapshot",
        "/api/v1/research-reports/igdb-wikidata-game-profile",
    ]:
        assert not ingress._allows_research({"path": path, "method": "POST"})
