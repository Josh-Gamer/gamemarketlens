"""Unverified optional critic identity stays missing; explicit conflicts still stop."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.sources.opencritic_critic import (
    OpenCriticBinding,
    OpenCriticCriticSource,
    OpenCriticSourceError,
)

if TYPE_CHECKING:
    from test_opencritic_critic import _detail
else:
    from tests.unit.test_opencritic_critic import _detail


def discover(
    detail: dict[str, Any], receipts: list[str], calls: list[str]
) -> OpenCriticBinding:
    def reply(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/game/search":
            return httpx.Response(200, json=[{"id": 42, "name": "Clockwork Orchard"}])
        assert request.url.path == "/game/42"
        return httpx.Response(200, json=detail)

    binding = asyncio.run(
        OpenCriticCriticSource(
            SecretStr("SYNTHETIC_PRIVATE_KEY"),
            transport=httpx.MockTransport(reply),
            on_rejection=BffResearchObservation(receipts.append).opencritic_rejected,
        ).discover_binding(
            igdb_id=11, steam_app_id=123456, title="Clockwork Orchard", revision=3
        )
    )
    assert isinstance(binding, OpenCriticBinding)
    return binding


@pytest.mark.parametrize("field", ["type", "steamId"])
@pytest.mark.parametrize("absent", [True, False])
def test_missing_optional_identity_does_not_claim_a_conflict(
    field: str, absent: bool
) -> None:
    detail = _detail()
    if absent:
        detail.pop(field)
    else:
        detail[field] = None
    receipts: list[str] = []
    calls: list[str] = []
    with pytest.raises(OpenCriticSourceError) as caught:
        discover(detail, receipts, calls)
    assert caught.value.category == "opencritic_unavailable"
    assert (caught.value.diagnostic, caught.value.value_kind) == (field, "null")
    assert calls == ["/game/search", "/game/42"]
    assert len(receipts) == 1
    row = json.loads(receipts[0])
    assert (row["stage"], row["code"], row["value_kind"]) == ("detail", field, "null")
    assert not any(value in receipts[0] for value in ("PRIVATE", "Clockwork", "123456"))


@pytest.mark.parametrize(
    "overrides,diagnostic",
    [
        ({"type": None, "steamId": "654321"}, "steamId"),
        ({"type": None, "id": 43}, "id"),
        ({"type": None, "name": "Other Game"}, "name"),
        ({"type": "DLC", "steamId": None}, "type"),
    ],
)
def test_absence_does_not_hide_provided_identity_conflicts(
    overrides: dict[str, Any], diagnostic: str
) -> None:
    with pytest.raises(OpenCriticSourceError) as caught:
        discover(_detail(**overrides), [], [])
    assert caught.value.category == "opencritic_identity_mismatch"
    assert caught.value.diagnostic == diagnostic


def test_complete_discovery_keeps_the_strict_binding_and_makes_no_review_call() -> None:
    calls: list[str] = []
    receipts: list[str] = []
    binding = discover(_detail(), receipts, calls)
    assert binding.opencritic_game_id == 42 and binding.steam_app_id == 123456
    assert calls == ["/game/search", "/game/42"] and receipts == []
