"""Offline country-field semantics; no provider calls or historical rewrites."""

from __future__ import annotations

import json
from decimal import Decimal

import pytest
from pydantic import ValidationError
from test_gamalytic_detail import NOW, REQUEST, payload

from game_market_intel.sources.gamalytic_countries import (
    GamalyticCountries,
    project_gamalytic_countries,
)
from game_market_intel.sources.gamalytic_detail import (
    GamalyticDetailSnapshot,
    project_gamalytic_detail,
)


def test_exact_partial_list_preserves_zero_units_and_source_locators() -> None:
    result = project_gamalytic_countries(
        {"countryData": {"cn": Decimal("34.812345678901234567"), "US": 15, "gb": 0}}
    )
    assert result.state == "available"
    assert result.returned_count == 3
    assert [row.source_code for row in result.rows] == ["cn", "US", "gb"]
    assert [row.locator for row in result.rows] == [
        "/countryData/cn",
        "/countryData/US",
        "/countryData/gb",
    ]
    assert result.rows[0].percentage == Decimal("34.812345678901234567")
    assert result.rows[2].percentage == 0
    assert sum(row.percentage for row in result.rows) < 100
    assert result.unit == "percent"
    assert result.measurement_period == "not_supplied"
    assert result.sample_denominator == "not_supplied"
    saved = result.model_dump_json()
    assert GamalyticCountries.model_validate_json(saved) == result
    assert "Other" not in saved and "49.187" not in saved


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        ({}, "not_returned"),
        ({"countryData": None}, "null"),
        ({"countryData": {}}, "empty"),
        ({"countryData": []}, "invalid_shape"),
        ({"countryData": True}, "invalid_shape"),
        ({"countryData": "redacted-private-input"}, "invalid_shape"),
        (
            {"countryData": {f"a{chr(97 + n)}": 1 for n in range(11)}},
            "too_many_countries",
        ),
        ({"countryData": {"us": 10, "US": 20}}, "duplicate_country"),
        ({"countryData": {"us": 70, "gb": 31}}, "inconsistent_total"),
    ],
)
def test_whole_field_gaps_are_distinct_and_do_not_imply_zero(
    data: dict[str, object], reason: str
) -> None:
    result = project_gamalytic_countries(data)
    assert result.state == "unavailable" and result.reason == reason
    assert not result.rows
    assert "redacted-private-input" not in result.model_dump_json()
    assert GamalyticCountries.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(
    "invalid",
    [
        True,
        "12.5",
        12.5,
        -1,
        101,
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("1e-19"),
        {},
        [],
    ],
)
def test_invalid_item_preserves_independent_country(invalid: object) -> None:
    result = project_gamalytic_countries({"countryData": {"cn": 30, "us": invalid}})
    assert result.state == "partial" and result.reason is None
    assert [(row.source_code, row.percentage) for row in result.rows] == [
        ("cn", Decimal(30))
    ]
    assert result.omissions[0].source_index == 1
    assert result.omissions[0].reason == "invalid_percentage"
    assert result.returned_count == 2


def test_all_invalid_is_no_evidence_and_bad_codes_are_not_retained() -> None:
    result = project_gamalytic_countries(
        {"countryData": {"private-token/xyz": 25, "us": False}}
    )
    assert result.state == "unavailable"
    assert result.reason == "no_valid_countries"
    assert not result.rows and len(result.omissions) == 2
    assert "private-token" not in result.model_dump_json()
    assert result.returned_count == 2


def test_ten_rows_are_not_trimmed_and_metadata_is_not_promoted() -> None:
    codes = ("cn", "us", "br", "ca", "gb", "ru", "fr", "tr", "ar", "de")
    result = project_gamalytic_countries(
        {
            "countryData": dict.fromkeys(codes, 10),
            "audienceOverlap": [{"steamId": 123, "percentage": 99}],
            "sampleDenominator": 1000,
            "asOf": "2026-01-01",
            "apiKey": "synthetic-do-not-retain",
        }
    )
    assert result.state == "available" and len(result.rows) == 10
    saved = result.model_dump_json()
    for value in ("synthetic-do-not-retain", "audienceOverlap", "2026-01-01", "1000"):
        assert value not in saved


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("unit", "fraction"),
        ("basis", "observed"),
        ("measurement_period", "last_month"),
        ("sample_denominator", 1000),
        ("list_extent", "complete_population"),
        ("state", "partial"),
        ("returned_count", 0),
        ("returned_count", None),
        ("reason", "null"),
        ("rows", []),
    ],
)
def test_saved_outcomes_reject_unproven_meaning_or_incoherent_state(
    field: str, value: object
) -> None:
    saved = json.loads(
        project_gamalytic_countries({"countryData": {"us": 20}}).model_dump_json()
    )
    saved[field] = value
    with pytest.raises(ValidationError):
        GamalyticCountries.model_validate_json(json.dumps(saved))


def test_country_component_cannot_widen_or_rewrite_v1_detail_contract() -> None:
    body = payload(countryData={"us": 25}, audienceOverlap=[{"steamId": 234}])
    result = project_gamalytic_detail(body, REQUEST, NOW)
    saved = result.model_dump_json()
    assert "countryData" not in REQUEST.fields
    assert "countryData" not in saved and "audienceOverlap" not in saved
    assert GamalyticDetailSnapshot.model_validate_json(saved) == result
    assert result.version == "gamalytic-detail-snapshot-v1"
    assert len(result.estimates) == 6 and result.description is not None
