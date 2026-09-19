"""Transport/identity/semantic boundaries with raw synthetic HTTPX responses."""

from __future__ import annotations

import asyncio
import copy
import json
from decimal import Decimal
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.research_reports.itad_price_evidence import (
    ItadPriceEvidence,
    build_price_evidence,
    render_price_evidence,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileProjectionError,
    IgdbGameProfileSourceAdapter,
    IgdbItadGameProfileAdapter,
)
from game_market_intel.sources.itad_prices import (
    ItadPriceSource,
    ItadSourceError,
    bounded_json,
)
from game_market_intel.sources.itad_projection import ItadSnapshot
from tools.verification.itad_fixtures import (
    ITAD_ID,
    KEY,
    NOW,
    SENTINEL,
    ItadFixture,
)


def acquire(fixture: ItadFixture, **kwargs: Any) -> ItadSnapshot:
    source = ItadPriceSource(
        SecretStr(KEY),
        transport=httpx.MockTransport(fixture.handle),
        utc_clock=lambda: NOW,
        **kwargs,
    )
    return asyncio.run(
        source.acquire(
            igdb_id=1942,
            steam_app_id=fixture.app_id,
            title=fixture.title,
            revision=1,
        )
    )


def test_three_exact_requests_decimal_wire_and_safe_observation() -> None:
    fixture = ItadFixture()
    receipts: list[str] = []
    observer = BffResearchObservation(receipts.append)
    result = acquire(
        fixture, on_request=observer.itad_request, on_response=observer.itad_response
    )
    requests = fixture.requests
    assert [(r.method, r.url.path) for r in requests] == [
        ("GET", "/games/lookup/v1"),
        ("GET", "/games/info/v2"),
        ("POST", "/games/prices/v3"),
    ]
    assert dict(requests[0].url.params) == {"appid": "1145360"}
    assert dict(requests[1].url.params) == {"id": ITAD_ID}
    assert dict(requests[2].url.params) == {
        "country": "US",
        "shops": "61,35",
        "capacity": "2",
        "deals": "false",
        "vouchers": "false",
    }
    assert json.loads(requests[2].content) == [ITAD_ID]
    assert requests[0].content == requests[1].content == b""
    assert all(KEY not in str(r.url) for r in requests)
    assert result.coverage == "complete"
    assert result.offers[0].price.amount == Decimal("89.123456789012")
    assert result.offers[0].price.amountInt == 7
    assert result.offers[0].cut == 13
    wire = result.model_dump_json()
    assert '"amount":"89.123456789012"' in wire
    assert ItadSnapshot.model_validate_json(wire) == result
    assert "historyLow" not in wire and "reviews" not in wire
    assert "storeLow" not in wire and "future_extra" not in wire
    assert "affiliate=kept&x=%7C" in wire
    rows = [json.loads(r) for r in receipts]
    assert [r["sequence"] for r in rows] == list(range(1, 7))
    assert len({r["boot"] for r in rows}) == 1
    assert {r["category"] for r in rows} == {"itad.lookup", "itad.info", "itad.prices"}
    assert all("utc" in r for r in rows)
    assert all(
        value not in "".join(receipts) for value in (KEY, SENTINEL, ITAD_ID, "https:")
    )


@pytest.mark.parametrize(
    ("status", "category"),
    [
        (401, "itad_permission"),
        (403, "itad_permission"),
        (404, "itad_unavailable"),
        (429, "itad_rate_limited"),
        (500, "itad_upstream"),
        (503, "itad_upstream"),
        (302, "itad_response_invalid"),
    ],
)
def test_statuses_no_retry_redirect_or_secret(status: int, category: str) -> None:
    calls: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            status, headers={"location": "https://offers.example.invalid/"}
        )

    source = ItadPriceSource(SecretStr(KEY), transport=httpx.MockTransport(handle))
    with pytest.raises(ItadSourceError) as error:
        asyncio.run(
            source.acquire(igdb_id=1, steam_app_id=1, title="Synthetic", revision=1)
        )
    assert error.value.category == category and len(calls) == 1
    assert KEY not in str(error.value) + repr(error.value) + repr(source)


@pytest.mark.parametrize(
    "mutation",
    ["found", "null_appid", "wrong_appid", "wrong_uuid", "dlc", "title", "prices_uuid"],
)
def test_round_trip_identity_refuses_before_success(mutation: str) -> None:
    fixture = ItadFixture()
    if mutation == "found":
        fixture.lookup["found"] = False
    elif mutation == "prices_uuid":
        fixture.prices[0]["id"] = "00000000-0000-4000-8000-000000000035"
    else:
        key, value = {
            "null_appid": ("appid", None),
            "wrong_appid": ("appid", 8),
            "wrong_uuid": ("id", "00000000-0000-4000-8000-000000000035"),
            "dlc": ("type", "dlc"),
            "title": ("title", "Different"),
        }[mutation]
        fixture.info[key] = value
    with pytest.raises(ItadSourceError) as error:
        acquire(fixture)
    assert error.value.category == (
        "itad_unavailable" if mutation == "found" else "itad_identity_mismatch"
    )
    assert len(fixture.requests) == (
        1 if mutation == "found" else 3 if mutation == "prices_uuid" else 2
    )


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("voucher", "ITAD_ONLY_COUPON", "voucher_condition"),
        ("platforms", [], "windows_unconfirmed"),
        ("timestamp", "2026-09-19T06:06:00Z", "future_timestamp"),
        ("timestamp", "2026-09-01T00:00:00Z", "stale_timestamp"),
        ("expiry", "2026-09-19T06:00:00Z", "expired"),
    ],
)
def test_bad_semantics_excluded_partial_then_zero_unavailable(
    field: str, value: Any, reason: str
) -> None:
    fixture = ItadFixture()
    fixture.prices[0]["deals"][0][field] = value
    result = acquire(fixture)
    assert result.coverage == "partial" and result.offers[0].shop.id == 35
    assert result.omissions[0].reason == reason
    fixture.prices[0]["deals"][1][field] = value
    with pytest.raises(ItadSourceError, match="itad_unavailable"):
        acquire(fixture)


@pytest.mark.parametrize(
    "case",
    ["negative", "mismatch", "cross_currency", "duplicate", "third", "url", "schema"],
)
def test_structural_response_failure_is_not_partial(case: str) -> None:
    fixture = ItadFixture()
    deal = fixture.prices[0]["deals"][0]
    if case == "negative":
        deal["price"]["amount"] = -1
    elif case == "mismatch":
        deal["regular"]["currency"] = "EUR"
    elif case == "cross_currency":
        deal["price"]["currency"] = deal["regular"]["currency"] = "EUR"
    elif case == "duplicate":
        fixture.prices[0]["deals"][1] = copy.deepcopy(deal)
    elif case == "third":
        fixture.prices[0]["deals"].append(copy.deepcopy(deal))
    elif case == "url":
        deal["url"] = "https://name:secret@example.invalid/%0a"
    else:
        del deal["price"]["amountInt"]
    with pytest.raises(ItadSourceError, match="itad_response_invalid"):
        acquire(fixture)


@pytest.mark.parametrize("cut", [0, 100])
def test_free_price_unknown_drm_expiry_and_unscaled_integer(cut: int) -> None:
    fixture = ItadFixture()
    fixture.prices[0]["deals"] = fixture.prices[0]["deals"][:1]
    fixture.prices[0]["deals"][0]["price"]["amount"] = 0
    fixture.prices[0]["deals"][0]["cut"] = cut
    result = acquire(fixture)
    assert result.offers[0].price.amount == Decimal(0)
    assert result.offers[0].drm == () and result.offers[0].expiry is None
    assert result.offers[0].price.amountInt == 7
    evidence = build_price_evidence(result, "game-000000000001", "report-000000000001")
    markdown = render_price_evidence(evidence)
    assert (
        "Unspecified" in markdown
        and "Unknown" in markdown
        and "Coverage: partial" in markdown
    )


@pytest.mark.parametrize(
    "raw",
    [
        b"NaN",
        b"Infinity",
        b"-Infinity",
        b"1e999",
        b"0." + b"1" * 40,
        b"[" * 17 + b"0" + b"]" * 17,
        b"[0," + b"0," * 127 + b"0]",
        b'{"id":1,"id":2}',
        b'"' + b"x" * 4097 + b'"',
    ],
)
def test_bounded_json_rejects_drift(raw: bytes) -> None:
    with pytest.raises(ValueError):
        bounded_json(raw)


@pytest.mark.parametrize("stage", [0, 1, 2])
def test_streamed_decoded_byte_caps(stage: int) -> None:
    fixture = ItadFixture()
    calls: list[httpx.Request] = []
    caps = [65536, 262144, 131072]

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == stage + 1:
            return httpx.Response(
                200, stream=httpx.ByteStream(b" " * (caps[stage] + 1))
            )
        return fixture.handle(request)

    source = ItadPriceSource(
        SecretStr(KEY), transport=httpx.MockTransport(handle), utc_clock=lambda: NOW
    )
    with pytest.raises(ItadSourceError, match="itad_response_invalid"):
        asyncio.run(
            source.acquire(
                igdb_id=1942,
                steam_app_id=fixture.app_id,
                title=fixture.title,
                revision=1,
            )
        )
    assert len(calls) == stage + 1


def test_timeout_and_sync_parse_deadline() -> None:
    def timed_out(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout(KEY)

    source = ItadPriceSource(SecretStr(KEY), transport=httpx.MockTransport(timed_out))
    with pytest.raises(ItadSourceError, match="itad_timeout"):
        asyncio.run(
            source.acquire(igdb_id=1, steam_app_id=1, title="Synthetic", revision=1)
        )
    fixture = ItadFixture()
    ticks = iter([0.0, 0.0, 4.1])
    with pytest.raises(ItadSourceError, match="itad_timeout"):
        acquire(fixture, clock=lambda: next(ticks))


def test_binding_opt_in_leaves_old_projection_unchanged() -> None:
    fixture = ItadFixture()
    old = IgdbGameProfileSourceAdapter()
    new = IgdbItadGameProfileAdapter()
    assert "external_games" not in old.build_query(1942)
    assert "external_games.uid" in new.build_query(1942)
    original = old.project(fixture.igdb_payload(), 1942, retrieved_at=NOW)
    bound = new.project(fixture.bound_payload(), 1942, retrieved_at=NOW)
    assert original.content_text == bound.content_text
    assert original.structured_projection == bound.structured_projection
    assert bound.steam_app_id == fixture.app_id


@pytest.mark.parametrize(
    "case",
    ["none", "multiple", "bad_id", "wrong_igdb", "windows", "dlc", "edition", "parent"],
)
def test_igdb_binding_rejects_ambiguity(case: str) -> None:
    fixture = ItadFixture()
    payload = fixture.bound_payload()
    row = payload[0]
    if case == "none":
        row["external_games"] = []
    elif case == "multiple":
        row["external_games"] *= 2
    elif case == "bad_id":
        row["external_games"][0]["uid"] = "0"
    elif case == "wrong_igdb":
        row["id"] += 1
    elif case == "windows":
        row["platforms"] = [{"name": "Linux"}]
    elif case == "dlc":
        row["game_type"] = {"type": "DLC"}
    elif case == "edition":
        row["version_title"] = "Special"
    else:
        row["parent_game"] = {"id": 5, "name": "Parent"}
    with pytest.raises(IgdbGameProfileProjectionError):
        IgdbItadGameProfileAdapter().project(payload, 1942, retrieved_at=NOW)


@pytest.mark.parametrize("case", ["duplicate", "dangling", "value", "hash", "object"])
def test_evidence_closure_rejects_forgery(case: str) -> None:
    result = acquire(ItadFixture())
    evidence = build_price_evidence(result, "game-000000000001", "report-000000000001")
    body = evidence.model_dump(mode="json")
    if case == "duplicate":
        body["facts"][1] = body["facts"][0]
    elif case == "dangling":
        body["claims"][0]["fact_id"] = "price-fact-000000000001"
    elif case == "value":
        body["facts"][0]["observation"]["price"]["amount"] = "1"
    elif case == "hash":
        body["source"]["projection_sha256"] = "0" * 64
    else:
        body["claims"][0]["research_object_id"] = "game-000000000002"
    with pytest.raises(ValueError):
        ItadPriceEvidence.model_validate_json(json.dumps(body))
