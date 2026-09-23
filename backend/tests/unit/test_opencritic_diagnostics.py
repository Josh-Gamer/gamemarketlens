"""Safe critic rejection receipts; synthetic inputs only."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.sources.opencritic_critic import (
    OpenCriticCriticSource,
    OpenCriticSourceError,
)
from tools.verification.opencritic_fixtures import KEY, NOW, SENTINEL, CriticFixture


@pytest.mark.parametrize(
    ("field", "value", "kind"),
    [
        ("steamId", 123456, "integer"),
        ("id", "PRIVATE_VALUE_SENTINEL", "string"),
        ("name", "<PRIVATE_VALUE_SENTINEL>", "string"),
        ("url", "http://PRIVATE_VALUE_SENTINEL.invalid", "string"),
        ("updatedAt", "PRIVATE_VALUE_SENTINEL", "string"),
        ("Platforms", "PRIVATE_VALUE_SENTINEL", "string"),
        ("topCriticScore", "PRIVATE_VALUE_SENTINEL", "string"),
        ("averageScore", True, "boolean"),
        ("percentRecommended", 101, "integer"),
        ("numReviews", -1, "integer"),
        ("numTopCriticReviews", 1.5, "number"),
    ],
)
def test_detail_rejection_names_only_fixed_field_and_type(
    field: str,
    value: Any,
    kind: str,
) -> None:
    fixture = CriticFixture()
    fixture.detail[field] = value
    lines: list[str] = []
    observation = BffResearchObservation(lines.append)
    admitted: list[bool] = []

    async def authorize() -> None:
        admitted.append(True)

    source = OpenCriticCriticSource(
        SecretStr(KEY),
        transport=httpx.MockTransport(fixture.handle),
        on_rejection=observation.opencritic_rejected,
        utc_clock=lambda: NOW,
    ).for_execution(authorize)
    with pytest.raises(OpenCriticSourceError) as caught:
        asyncio.run(
            source.acquire(
                igdb_id=fixture.igdb_id,
                steam_app_id=fixture.app_id,
                title=fixture.title,
                revision=1,
                expected_id=fixture.game_id,
                selection_method="resolve_from_detail",
            )
        )
    assert len(fixture.requests) == 1 and admitted == [True]
    receipt = json.loads(lines[0])
    assert len(lines) == 1
    assert {key: receipt[key] for key in ("event", "stage", "code", "value_kind")} == {
        "event": "opencritic_rejected",
        "stage": "detail",
        "code": field,
        "value_kind": kind,
    }
    assert set(receipt) == {
        "receipt",
        "boot",
        "sequence",
        "utc",
        "event",
        "stage",
        "code",
        "value_kind",
    }
    combined = "".join(lines) + str(caught.value) + repr(caught.value) + repr(source)
    assert (
        "PRIVATE_" not in combined and SENTINEL not in combined and KEY not in combined
    )
    assert fixture.title not in combined
    assert caught.value.category in {
        "opencritic_response_invalid",
        "opencritic_identity_mismatch",
    }


@pytest.mark.parametrize(
    ("response", "code"),
    [
        (
            httpx.Response(
                302, headers={"Location": "https://PRIVATE_SENTINEL.invalid"}
            ),
            "http_status",
        ),
        (httpx.Response(200, content=b"{PRIVATE_SENTINEL"), "json"),
        (httpx.Response(200, content=b"x" * 262145), "response_bytes"),
        (httpx.Response(200, json=["PRIVATE_SENTINEL"]), "detail_shape"),
    ],
)
def test_transport_diagnostic_is_finite_without_extra_request(
    response: httpx.Response,
    code: str,
) -> None:
    lines: list[str] = []
    calls: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return response

    source = OpenCriticCriticSource(
        SecretStr("PRIVATE_KEY_SENTINEL"),
        transport=httpx.MockTransport(handle),
        on_rejection=BffResearchObservation(lines.append).opencritic_rejected,
    )
    with pytest.raises(OpenCriticSourceError):
        asyncio.run(
            source.acquire(
                igdb_id=11,
                steam_app_id=123456,
                title="Invented Game",
                revision=1,
                expected_id=42,
                selection_method="resolve_from_detail",
            )
        )
    assert calls == ["/game/42"] and len(lines) == 1
    assert json.loads(lines[0])["code"] == code
    assert "PRIVATE_" not in "".join(lines)


@pytest.mark.parametrize("position", [0, 1, 2])
def test_observer_refuses_arbitrary_labels(position: int) -> None:
    lines: list[str] = []
    values = ["detail", "steamId", "integer"]
    values[position] = "PRIVATE_SENTINEL"
    with pytest.raises(ValueError, match="Invalid critic rejection observation"):
        BffResearchObservation(lines.append).opencritic_rejected(*values)
    assert not lines
