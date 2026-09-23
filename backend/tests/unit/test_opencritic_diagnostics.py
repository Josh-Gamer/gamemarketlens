"""Safe critic rejection receipts; synthetic inputs only."""

from __future__ import annotations

import asyncio
import json
from decimal import Decimal
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.sources.opencritic_critic import (
    OpenCriticCriticSource,
    OpenCriticSourceError,
    _read_json,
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
        (httpx.Response(200, content=b"{PRIVATE_SENTINEL"), "json_syntax"),
        (httpx.Response(200, content=bytes([255])), "json_encoding"),
        (httpx.Response(200, content=b'{"score":1e-33}'), "json_number"),
        (httpx.Response(200, content=b'{"id":123456789012345678901}'), "json_number"),
        (httpx.Response(200, content=b'{"id":1,"id":2}'), "json_duplicate"),
        (httpx.Response(200, content=b'{"score":NaN}'), "json_constant"),
        (httpx.Response(200, json={"unused": ["x"] * 129}), "json_bounds"),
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


def test_supplier_documented_precision_is_preserved_only_for_critic() -> None:
    from game_market_intel.sources.itad_prices import bounded_json

    body = b'{"averageScore":78.07692307692308,"percentRecommended":92.857142857124}'
    parsed = _read_json(body)
    assert parsed["averageScore"] == Decimal("78.07692307692308")
    assert parsed["percentRecommended"] == Decimal("92.857142857124")
    with pytest.raises(ValueError):
        bounded_json(body)
    fixture = CriticFixture()
    fixture.detail.update(averageScore=78.07692307692308)
    source = OpenCriticCriticSource(
        SecretStr(KEY),
        transport=httpx.MockTransport(fixture.handle),
        utc_clock=lambda: NOW,
    )
    snapshot = asyncio.run(
        source.acquire(
            igdb_id=fixture.igdb_id,
            steam_app_id=fixture.app_id,
            title=fixture.title,
            revision=1,
            expected_id=fixture.game_id,
            selection_method="resolve_from_detail",
        )
    )
    assert snapshot.all_numeric_review_average == Decimal("78.07692307692308")
    assert len(fixture.requests) == 3


@pytest.mark.parametrize(
    ("field", "value", "kind"),
    [
        ("id", 99, "integer"),
        ("type", None, "null"),
        ("type", "DLC", "string"),
        ("type", "PRIVATE_VALUE_SENTINEL", "string"),
        ("name", "PRIVATE_VALUE_SENTINEL", "string"),
        ("steamId", "654321", "string"),
    ],
)
def test_identity_conflict_retains_field_reason_and_stops_after_detail(
    field: str, value: Any, kind: str
) -> None:
    fixture = CriticFixture()
    fixture.detail[field] = value
    lines: list[str] = []
    source = OpenCriticCriticSource(
        SecretStr(KEY),
        transport=httpx.MockTransport(fixture.handle),
        on_rejection=BffResearchObservation(lines.append).opencritic_rejected,
        utc_clock=lambda: NOW,
    )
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
    assert caught.value.category == "opencritic_identity_mismatch"
    assert len(fixture.requests) == 1 and len(lines) == 1
    receipt = json.loads(lines[0])
    assert (receipt["stage"], receipt["code"], receipt["value_kind"]) == (
        "detail",
        field,
        kind,
    )
    assert all(
        excluded not in lines[0] + str(caught.value)
        for excluded in (KEY, SENTINEL, "PRIVATE_", fixture.title, "654321")
    )


def test_identity_method_and_review_conflicts_keep_distinct_reasons() -> None:
    from game_market_intel.sources.opencritic_critic import project_opencritic

    fixture = CriticFixture()
    arguments: dict[str, Any] = {
        "igdb_id": fixture.igdb_id,
        "steam_app_id": fixture.app_id,
        "title": fixture.title,
        "revision": 1,
        "expected_id": fixture.game_id,
        "retrieved_at": NOW,
    }
    with pytest.raises(OpenCriticSourceError) as method:
        project_opencritic(
            fixture.detail,
            [],
            selection_method="author_confirmed_candidate",
            **arguments,
        )
    assert method.value.category == "opencritic_identity_mismatch"
    assert method.value.diagnostic == "selection_method"
    review = fixture.review(1, 80, "A synthetic review.")
    review["game"] = {"id": 99}
    with pytest.raises(OpenCriticSourceError) as wrong_review:
        project_opencritic(fixture.detail, [review], **arguments)
    assert wrong_review.value.category == "opencritic_identity_mismatch"
    assert wrong_review.value.diagnostic == "review_game_id"
    assert wrong_review.value.value_kind == "integer"


@pytest.mark.parametrize("position", [0, 1, 2])
def test_observer_rejects_untrusted_labels(position: int) -> None:
    lines: list[str] = []
    values = ["detail", "steamId", "integer"]
    values[position] = "PRIVATE_SENTINEL"
    with pytest.raises(ValueError, match="Invalid critic rejection observation"):
        BffResearchObservation(lines.append).opencritic_rejected(*values)
    assert not lines
