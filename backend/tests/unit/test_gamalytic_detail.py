"""Synthetic commercial projection tests; never call Gamalytic."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from game_market_intel.sources.gamalytic_detail import (
    GAMALYTIC_DETAIL_BYTES,
    GamalyticDetailInvalid,
    GamalyticDetailRequest,
    GamalyticDetailSnapshot,
    project_gamalytic_detail,
)

NOW = datetime(2026, 10, 24, tzinfo=UTC)
REQUEST = GamalyticDetailRequest(subject_id="subject-0", steam_app_id=12345)


def payload(**changes: object) -> bytes:
    data: dict[str, object] = {
        "steamId": "12345",
        "itemType": "game",
        "name": "Synthetic Climber",
        "description": "A short first-party-style product description.",
        "copiesSold": 120,
        "players": 180,
        "owners": 240,
        "avgPlaytime": 18.92472121776178,
        "revenue": 1200,
        "totalRevenue": 1500.25,
    }
    data.update(changes)
    return json.dumps(data, ensure_ascii=False).encode()


def test_exact_projection_round_trip_and_metric_meanings() -> None:
    body = payload()
    result = project_gamalytic_detail(body, REQUEST, NOW)
    assert result.response_sha256 == hashlib.sha256(body).hexdigest()
    assert result.response_bytes == len(body)
    assert result.retrieved_at == NOW
    assert result.provider_as_of == "not_supplied"
    assert result.platform == "Steam"
    assert result.description_extent == "short_description"
    assert not result.omissions
    rows = {item.field: item for item in result.estimates}
    assert rows["copiesSold"].value == Decimal(120)
    assert rows["players"].value == Decimal(180)
    assert rows["owners"].value == Decimal(240)
    assert rows["avgPlaytime"].value == Decimal("18.92472121776178")
    assert rows["avgPlaytime"].qualified_unit == "hours"
    assert rows["copiesSold"].qualified_unit == "copies"
    assert rows["players"].qualified_unit == "players"
    assert rows["owners"].qualified_unit == "owners"
    assert rows["revenue"].qualified_unit is None
    assert rows["totalRevenue"].qualified_unit is None
    assert rows["revenue"].locator == "/revenue"
    assert result.monetary_currency == "unverified"
    saved = result.model_dump_json()
    assert GamalyticDetailSnapshot.model_validate_json(saved) == result
    assert '"value":"18.92472121776178"' in saved


def test_absent_null_invalid_and_genuine_zero_remain_distinct() -> None:
    data = json.loads(payload(copiesSold=0, players=None, owners=True))
    del data["revenue"]
    result = project_gamalytic_detail(json.dumps(data).encode(), REQUEST, NOW)
    rows = {item.field: item.value for item in result.estimates}
    assert rows["copiesSold"] == 0
    assert rows["totalRevenue"] == Decimal("1500.25")
    assert not {"players", "owners", "revenue"} & rows.keys()
    assert {item.field: item.reason for item in result.omissions} == {
        "players": "null",
        "owners": "invalid",
        "revenue": "not_returned",
    }


@pytest.mark.parametrize("value", [True, "123", [], {}, -1, 10**16])
def test_one_invalid_metric_preserves_independent_values(value: object) -> None:
    result = project_gamalytic_detail(payload(players=value), REQUEST, NOW)
    assert len(result.estimates) == 5
    assert result.omissions[0].field == "players"
    assert result.omissions[0].reason == "invalid"
    assert result.description is not None


@pytest.mark.parametrize("value", ["", " ", "x" * 1025, "\u0000", "\u0085", 7])
def test_invalid_description_does_not_discard_metrics(value: object) -> None:
    result = project_gamalytic_detail(payload(description=value), REQUEST, NOW)
    assert result.description is None
    assert len(result.estimates) == 6
    assert result.omissions[0].field == "description"
    assert result.omissions[0].reason == "invalid"


def test_identity_alone_produces_no_substantive_content() -> None:
    body = b'{"steamId":"12345","name":"Synthetic","itemType":"game"}'
    result = project_gamalytic_detail(body, REQUEST, NOW)
    assert not result.estimates
    assert result.description is None
    assert len(result.omissions) == 7
    assert all(item.reason == "not_returned" for item in result.omissions)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("steamId", "12346"),
        ("steamId", 12345),
        ("steamId", "012345"),
        ("steamId", True),
        ("steamId", None),
        ("itemType", "dlc"),
        ("itemType", None),
        ("name", ""),
        ("name", "x" * 301),
    ],
)
def test_identity_or_catalog_type_mismatch_is_not_projected(
    field: str,
    value: object,
) -> None:
    with pytest.raises(GamalyticDetailInvalid) as captured:
        project_gamalytic_detail(payload(**{field: value}), REQUEST, NOW)
    assert str(captured.value) == "Invalid bounded Gamalytic detail response."


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"[]",
        b"null",
        b'{"steamId":"12345","steamId":"12345"}',
        b'{"bad":NaN}',
        b'{"bad":Infinity}',
        b'{"bad":1e99}',
        b'{"bad":1e-19}',
        b"[" * 17 + b"0" + b"]" * 17,
        b"\xff",
        b" " * (GAMALYTIC_DETAIL_BYTES + 1),
    ],
    ids=[
        "empty",
        "array",
        "null",
        "duplicate-key",
        "nan",
        "infinity",
        "huge-number",
        "excess-precision",
        "deep-nesting",
        "invalid-utf8",
        "byte-overflow",
    ],
)
def test_malformed_or_unbounded_responses_fail_safely(body: bytes) -> None:
    with pytest.raises(GamalyticDetailInvalid):
        project_gamalytic_detail(body, REQUEST, NOW)


def test_unrequested_content_is_not_retained_or_promoted() -> None:
    result = project_gamalytic_detail(
        payload(
            apiKey="synthetic-never-retain",
            audienceOverlap=[{"steamId": "999", "percent": 87}],
            countryData={"us": 25},
            headerImageUrl="https://example.invalid/private-image",
            updatedAt="2026-10-01",
        ),
        REQUEST,
        NOW,
    )
    saved = result.model_dump_json()
    for forbidden in (
        "synthetic-never-retain",
        "audienceOverlap",
        "countryData",
        "private-image",
        "updatedAt",
    ):
        assert forbidden not in saved
    assert result.provider_as_of == "not_supplied"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("platform", "all"),
        ("monetary_currency", "USD"),
        ("provider_as_of", "2026-10-01"),
        ("description_extent", "full_about"),
        ("grant", True),
        ("estimates", []),
    ],
)
def test_saved_projection_rejects_unproven_meaning_or_lost_outcomes(
    field: str,
    value: object,
) -> None:
    saved = json.loads(
        project_gamalytic_detail(payload(), REQUEST, NOW).model_dump_json()
    )
    saved[field] = value
    with pytest.raises(ValidationError):
        GamalyticDetailSnapshot.model_validate_json(json.dumps(saved))


def test_duplicate_saved_field_cannot_hide_missing_evidence() -> None:
    saved = json.loads(
        project_gamalytic_detail(payload(), REQUEST, NOW).model_dump_json()
    )
    saved["estimates"][1] = saved["estimates"][0]
    with pytest.raises(ValidationError):
        GamalyticDetailSnapshot.model_validate_json(json.dumps(saved))


@pytest.mark.parametrize("value", [True, "12345", 0, -1, 4_294_967_296])
def test_request_requires_exact_bounded_app_id(value: object) -> None:
    with pytest.raises(ValidationError):
        GamalyticDetailRequest.model_validate(
            {"subject_id": "subject-0", "steam_app_id": value}
        )


def test_detail_request_selects_only_frozen_fields() -> None:
    assert REQUEST.fields == (
        "steamId,name,itemType,description,copiesSold,players,owners,"
        "avgPlaytime,revenue,totalRevenue"
    )
    assert "history" not in REQUEST.fields
    with pytest.raises(ValidationError):
        GamalyticDetailRequest.model_validate(
            {"subject_id": "subject-0", "steam_app_id": 12345, "fields": "all"}
        )
