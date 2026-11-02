"""Finite Gamalytic detail projection; no transport, grant or evidence promotion.

Source labels and decimals survive serialization. Retrieval time is not a
provider as-of date. Unverified monetary units cannot become qualified metrics.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from decimal import Decimal
from typing import Literal, Self, cast

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash, Key
from game_market_intel.sources.gamalytic_countries import (
    GamalyticCountries,
    project_gamalytic_countries,
)
from game_market_intel.sources.itad_prices import bounded_json
from game_market_intel.sources.itad_projection import Closed

GAMALYTIC_DETAIL_BYTES = 262_144
GAMALYTIC_DESCRIPTION_CHARACTERS = 1024

type GamalyticMetric = Literal[
    "copiesSold", "players", "owners", "avgPlaytime", "revenue", "totalRevenue"
]
type GamalyticField = Literal[
    "copiesSold",
    "players",
    "owners",
    "avgPlaytime",
    "revenue",
    "totalRevenue",
    "description",
]
METRIC_FIELDS: tuple[GamalyticMetric, ...] = (
    "copiesSold",
    "players",
    "owners",
    "avgPlaytime",
    "revenue",
    "totalRevenue",
)
DETAIL_FIELDS = (
    "steamId",
    "name",
    "itemType",
    "description",
    *METRIC_FIELDS,
)


class GamalyticDetailInvalid(ValueError):
    def __init__(self) -> None:
        super().__init__("Invalid bounded Gamalytic detail response.")


class GamalyticDetailRequest(Closed):
    version: Literal["gamalytic-detail-request-v1", "gamalytic-detail-request-v2"] = (
        "gamalytic-detail-request-v1"
    )
    subject_id: Key
    steam_app_id: int = Field(gt=0, le=4_294_967_295)

    @property
    def fields(self) -> str:
        """Exact projection request, not an entitlement or dispatch permit."""
        fields = DETAIL_FIELDS
        if self.version == "gamalytic-detail-request-v2":
            fields = (*fields, "countryData")
        return ",".join(fields)


class GamalyticEstimate(Closed):
    field: GamalyticMetric
    value: Decimal = Field(ge=0, le=Decimal("1e15"), max_digits=34, decimal_places=18)
    basis: Literal["supplier_estimate"] = "supplier_estimate"

    @property
    def locator(self) -> str:
        return f"/{self.field}"

    @property
    def qualified_unit(self) -> Literal["copies", "players", "owners", "hours"] | None:
        # Never infer a monetary currency from the website, country or API account.
        return {
            "copiesSold": "copies",
            "players": "players",
            "owners": "owners",
            "avgPlaytime": "hours",
            "revenue": None,
            "totalRevenue": None,
        }[self.field]


class GamalyticFieldOmission(Closed):
    field: GamalyticField
    reason: Literal["not_returned", "null", "invalid"]


class GamalyticDetailSnapshot(Closed):
    version: Literal["gamalytic-detail-snapshot-v1", "gamalytic-detail-snapshot-v2"] = (
        "gamalytic-detail-snapshot-v1"
    )
    request: GamalyticDetailRequest
    name: str = Field(min_length=1, max_length=300)
    platform: Literal["Steam"] = "Steam"
    retrieved_at: datetime
    provider_as_of: Literal["not_supplied"] = "not_supplied"
    monetary_currency: Literal["unverified"] = "unverified"
    response_sha256: Hash
    response_bytes: int = Field(gt=0, le=GAMALYTIC_DETAIL_BYTES)
    description: str | None = Field(
        default=None, min_length=1, max_length=GAMALYTIC_DESCRIPTION_CHARACTERS
    )
    description_extent: Literal["short_description"] = "short_description"
    estimates: tuple[GamalyticEstimate, ...] = Field(max_length=len(METRIC_FIELDS))
    omissions: tuple[GamalyticFieldOmission, ...] = Field(max_length=7)
    countries: GamalyticCountries | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    _utc = field_validator("retrieved_at")(utc)

    @model_validator(mode="after")
    def exact_field_coverage(self) -> Self:
        audience = self.request.version == "gamalytic-detail-request-v2"
        if audience != (self.version == "gamalytic-detail-snapshot-v2") or audience != (
            self.countries is not None
        ):
            raise ValueError("Saved country coverage differs from the exact request.")
        seen: list[GamalyticField] = [row.field for row in self.estimates]
        if self.description is not None:
            seen.append("description")
        seen.extend(row.field for row in self.omissions)
        if sorted(seen) != sorted((*METRIC_FIELDS, "description")):
            raise ValueError("Each requested content field needs one saved outcome.")
        _text(self.name, 300)
        if self.description is not None:
            _text(self.description, GAMALYTIC_DESCRIPTION_CHARACTERS)
        return self


def _text(value: object, limit: int) -> str:
    if (
        type(value) is not str
        or not value.strip()
        or len(value) > limit
        or len(value.encode("utf-8")) > limit * 4
        or any(
            (ord(char) < 32 and char not in "\n\r\t") or 127 <= ord(char) <= 159
            for char in value
        )
    ):
        raise GamalyticDetailInvalid()
    return value


def _decimal(value: str) -> Decimal:
    if len(value) > 40:
        raise GamalyticDetailInvalid()
    number = Decimal(value)
    if (
        not number.is_finite()
        or abs(number) > Decimal("1e20")
        or not -18 <= int(number.as_tuple().exponent) <= 20
    ):
        raise GamalyticDetailInvalid()
    return number


def project_gamalytic_detail(
    body: bytes, request: GamalyticDetailRequest, retrieved_at: datetime
) -> GamalyticDetailSnapshot:
    """Validate identity first, then retain valid fields and explicit local gaps."""
    try:
        if type(body) is not bytes or not 0 < len(body) <= GAMALYTIC_DETAIL_BYTES:
            raise GamalyticDetailInvalid()
        decoded: object = bounded_json(
            body, decimal_parser=_decimal, maximum_items=64, maximum_nodes=2048
        )
        if type(decoded) is not dict:
            raise GamalyticDetailInvalid()
        payload = cast(dict[str, object], decoded)
        app_id = payload.get("steamId")
        if (
            type(app_id) is not str
            or app_id != str(request.steam_app_id)
            or payload.get("itemType") != "game"
        ):
            raise GamalyticDetailInvalid()
        name = _text(payload.get("name"), 300)
        estimates: list[GamalyticEstimate] = []
        omissions: list[GamalyticFieldOmission] = []
        description = None
        fields: tuple[GamalyticField, ...] = (*METRIC_FIELDS, "description")
        for field in fields:
            reason: Literal["not_returned", "null", "invalid"] | None = None
            if field not in payload:
                reason = "not_returned"
            elif payload[field] is None:
                reason = "null"
            else:
                try:
                    if field == "description":
                        description = _text(
                            payload[field], GAMALYTIC_DESCRIPTION_CHARACTERS
                        )
                    else:
                        value = payload[field]
                        if not isinstance(value, (int, Decimal)) or isinstance(
                            value, bool
                        ):
                            raise GamalyticDetailInvalid()
                        estimates.append(
                            GamalyticEstimate(field=field, value=Decimal(value))
                        )
                except (ValueError, TypeError):
                    reason = "invalid"
            if reason is not None:
                omissions.append(GamalyticFieldOmission(field=field, reason=reason))
        audience = request.version == "gamalytic-detail-request-v2"
        return GamalyticDetailSnapshot(
            version="gamalytic-detail-snapshot-v2"
            if audience
            else "gamalytic-detail-snapshot-v1",
            countries=project_gamalytic_countries(payload) if audience else None,
            request=request,
            name=name,
            retrieved_at=retrieved_at,
            response_sha256=hashlib.sha256(body).hexdigest(),
            response_bytes=len(body),
            description=description,
            estimates=tuple(estimates),
            omissions=tuple(omissions),
        )
    except (ValueError, TypeError, KeyError, OverflowError, OSError):
        raise GamalyticDetailInvalid() from None
