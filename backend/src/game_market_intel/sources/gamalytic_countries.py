"""Bounded country field for explicitly versioned Gamalytic detail requests.

Input is an already bounded, identity-checked JSON object with Decimal numbers.
This component grants no collection or release authority. Historical v1 requests
and snapshots exclude this field; only a bound v2 request can retain its outcome.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.sources.itad_projection import Closed

GAMALYTIC_COUNTRIES = 10
type CountryGap = Literal[
    "not_returned",
    "null",
    "empty",
    "invalid_shape",
    "too_many_countries",
    "duplicate_country",
    "inconsistent_total",
    "no_valid_countries",
]


class GamalyticCountry(Closed):
    source_index: int = Field(ge=0, lt=GAMALYTIC_COUNTRIES)
    source_code: str = Field(pattern=r"^[a-zA-Z]{2}$")
    percentage: Decimal = Field(ge=0, le=100, max_digits=21, decimal_places=18)

    @property
    def locator(self) -> str:
        return f"/countryData/{self.source_code}"


class GamalyticCountryOmission(Closed):
    source_index: int = Field(ge=0, lt=GAMALYTIC_COUNTRIES)
    reason: Literal["invalid_code", "invalid_percentage"]


class GamalyticCountries(Closed):
    """Exact provider percentages; no reweighting or inferred remainder."""

    version: Literal["gamalytic-countries-v1"] = "gamalytic-countries-v1"
    field: Literal["countryData"] = "countryData"
    unit: Literal["percent"] = "percent"
    basis: Literal["supplier_estimate"] = "supplier_estimate"
    population: Literal["supplier_player_estimate"] = "supplier_player_estimate"
    sample_denominator: Literal["not_supplied"] = "not_supplied"
    measurement_period: Literal["not_supplied"] = "not_supplied"
    code_standard: Literal["supplier_declared_iso3166_alpha2"] = (
        "supplier_declared_iso3166_alpha2"
    )
    list_extent: Literal["bounded_supplier_list"] = "bounded_supplier_list"
    state: Literal["available", "partial", "unavailable"]
    rows: tuple[GamalyticCountry, ...] = Field(
        default=(), max_length=GAMALYTIC_COUNTRIES
    )
    omissions: tuple[GamalyticCountryOmission, ...] = Field(
        default=(), max_length=GAMALYTIC_COUNTRIES
    )
    reason: CountryGap | None = None
    returned_count: int | None = Field(default=None, ge=0, le=GAMALYTIC_COUNTRIES)

    @model_validator(mode="after")
    def coherent_outcome(self) -> Self:
        codes = [row.source_code.casefold() for row in self.rows]
        indices = [row.source_index for row in self.rows] + [
            omission.source_index for omission in self.omissions
        ]
        if len(codes) != len(set(codes)) or len(indices) != len(set(indices)):
            raise ValueError("Country outcomes must be unique.")
        if sum((row.percentage for row in self.rows), Decimal(0)) > 100:
            raise ValueError("Country percentages exceed their total.")
        if self.state == "unavailable":
            if self.rows or self.reason is None:
                raise ValueError("Unavailable countries cannot publish estimates.")
            if self.reason == "no_valid_countries":
                if not self.omissions or self.returned_count != len(self.omissions):
                    raise ValueError("Invalid country outcomes need exact coverage.")
            elif self.omissions:
                raise ValueError("Whole-field gaps cannot invent item outcomes.")
            uncounted = ("not_returned", "null", "invalid_shape", "too_many_countries")
            if self.reason in uncounted:
                if self.returned_count is not None:
                    raise ValueError("Uncounted fields cannot invent a row count.")
            elif self.reason == "empty":
                if self.returned_count != 0:
                    raise ValueError("Empty fields need an explicit zero row count.")
            elif self.returned_count is None or self.returned_count == 0:
                raise ValueError("Rejected nonempty fields need their bounded count.")
        else:
            if (
                not self.rows
                or self.reason is not None
                or self.returned_count != len(self.rows) + len(self.omissions)
                or (self.state == "partial") != bool(self.omissions)
            ):
                raise ValueError("Country rows and omissions must explain the outcome.")
        if indices and (
            self.returned_count is None
            or sorted(indices) != list(range(self.returned_count))
        ):
            raise ValueError("Country outcome positions must cover the source field.")
        return self


def _code(value: object) -> bool:
    # Preserve the provider's spelling; do not invent a country-name lookup.
    return (
        type(value) is str
        and len(value) == 2
        and all("a" <= char <= "z" or "A" <= char <= "Z" for char in value)
    )


def project_gamalytic_countries(payload: Mapping[str, object]) -> GamalyticCountries:
    """Project only countryData, leaving other independently valid fields intact."""
    if "countryData" not in payload:
        return GamalyticCountries(state="unavailable", reason="not_returned")
    value = payload["countryData"]
    if value is None:
        return GamalyticCountries(state="unavailable", reason="null")
    if not isinstance(value, dict):
        return GamalyticCountries(state="unavailable", reason="invalid_shape")
    if len(value) > GAMALYTIC_COUNTRIES:
        return GamalyticCountries(state="unavailable", reason="too_many_countries")
    count = len(value)
    if not count:
        return GamalyticCountries(state="unavailable", reason="empty", returned_count=0)
    codes = [key.casefold() for key in value if _code(key)]
    if len(codes) != len(set(codes)):
        return GamalyticCountries(
            state="unavailable", reason="duplicate_country", returned_count=count
        )
    rows: list[GamalyticCountry] = []
    omissions: list[GamalyticCountryOmission] = []
    for index, (code, number) in enumerate(value.items()):
        if not _code(code):
            omissions.append(
                GamalyticCountryOmission(source_index=index, reason="invalid_code")
            )
            continue
        try:
            if type(number) not in (int, Decimal):
                raise ValueError("Country percentages must be JSON numbers.")
            rows.append(
                GamalyticCountry(
                    source_index=index, source_code=code, percentage=Decimal(number)
                )
            )
        except (ValueError, TypeError, OverflowError):
            omissions.append(
                GamalyticCountryOmission(
                    source_index=index, reason="invalid_percentage"
                )
            )
    if sum((row.percentage for row in rows), Decimal(0)) > 100:
        return GamalyticCountries(
            state="unavailable", reason="inconsistent_total", returned_count=count
        )
    return GamalyticCountries(
        state=("partial" if omissions else "available") if rows else "unavailable",
        rows=tuple(rows),
        omissions=tuple(omissions),
        reason=None if rows else "no_valid_countries",
        returned_count=count,
    )
