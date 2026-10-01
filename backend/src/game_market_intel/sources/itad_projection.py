"""Strict deterministic ITAD whitelist; exact decimal strings on wire."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Literal, Self, cast
from urllib.parse import unquote, urlsplit
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from game_market_intel.sources.joint_native_bindings import NativePriceBinding


def invalid() -> ValueError:
    return ValueError("Invalid bounded ITAD projection.")


class Closed(BaseModel):
    model_config = ConfigDict(
        strict=True, frozen=True, extra="forbid", hide_input_in_errors=True
    )


def safe_url(value: str) -> str:
    if type(value) is not str or not 1 <= len(value) <= 2048:
        raise invalid()
    decoded = unquote(value)
    if any(ord(c) <= 32 or 127 <= ord(c) <= 159 for c in decoded):
        raise invalid()
    if any(c in decoded for c in ("\\", "<", ">", '"')):
        raise invalid()
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port not in (None, 443)
            or not re.fullmatch(r"[A-Za-z0-9.-]{1,253}", parsed.hostname)
            or "." not in parsed.hostname
        ):
            raise invalid()
    except ValueError:
        raise invalid() from None
    return value


def valid_uuid(value: Any) -> str:
    if type(value) is not str or str(UUID(value)) != value:
        raise invalid()
    return value


class ItadMoney(Closed):
    amount: Decimal
    amountInt: int = Field(ge=0, le=9_007_199_254_740_991)
    currency: str = Field(pattern=r"^[A-Z]{3}$")

    @field_validator("amount", mode="before")
    @classmethod
    def exact_amount(cls, value: Any) -> Decimal:
        if type(value) is int:
            value = Decimal(value)
        if type(value) is str and re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,12})?", value):
            value = Decimal(value)
        if (
            type(value) is not Decimal
            or not value.is_finite()
            or value < 0
            or value > Decimal("1000000000")
            or len(value.as_tuple().digits) > 32
            or not -12 <= int(value.as_tuple().exponent) <= 9
        ):
            raise invalid()
        return value

    @field_serializer("amount")
    def decimal_wire(self, value: Decimal) -> str:
        return format(value, "f")


class ItadNamedId(Closed):
    id: int = Field(ge=0, le=2_147_483_647)
    name: str = Field(min_length=1, max_length=180)

    @field_validator("name")
    @classmethod
    def plain_text(cls, value: str) -> str:
        if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value):
            raise invalid()
        return value


class ItadOffer(Closed):
    shop: ItadNamedId
    price: ItadMoney
    regular: ItadMoney
    cut: int = Field(ge=0, le=100)
    voucher: None
    platforms: tuple[ItadNamedId, ...] = Field(min_length=1, max_length=16)
    drm: tuple[ItadNamedId, ...] = Field(max_length=16)
    timestamp: datetime
    expiry: datetime | None
    url: str

    @field_validator("url")
    @classmethod
    def url_valid(cls, value: str) -> str:
        return safe_url(value)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if (
            self.shop.id not in (61, 35)
            or self.price.currency != self.regular.currency
            or not any(p.id == 1 and p.name == "Windows" for p in self.platforms)
            or self.timestamp.tzinfo is None
            or (self.expiry is not None and self.expiry.tzinfo is None)
        ):
            raise invalid()
        return self


class ItadBinding(Closed):
    igdb_id: int = Field(gt=0)
    steam_app_id: int = Field(gt=0, le=4_294_967_295)
    itad_id: str
    selection_revision: int = Field(gt=0)
    country: Literal["US"] = "US"
    shops: tuple[Literal[61], Literal[35]] = (61, 35)
    platform: Literal["Windows"] = "Windows"
    vouchers: Literal[False] = False
    contract: Literal["selected_igdb_itad_price_snapshot_v1"] = (
        "selected_igdb_itad_price_snapshot_v1"
    )

    @field_validator("itad_id")
    @classmethod
    def uuid_valid(cls, value: str) -> str:
        return valid_uuid(value)


type OmissionReason = Literal[
    "voucher_condition",
    "windows_unconfirmed",
    "expired",
    "future_timestamp",
    "stale_timestamp",
]


class ItadOmission(Closed):
    shop_id: Literal[61, 35]
    reason: OmissionReason


class ItadSnapshot(Closed):
    binding: ItadBinding | NativePriceBinding
    title: str = Field(min_length=1, max_length=180)
    canonical_url: str
    retrieved_at: datetime
    offers: tuple[ItadOffer, ...] = Field(min_length=1, max_length=2)
    omissions: tuple[ItadOmission, ...] = Field(max_length=2)
    coverage: Literal["complete", "partial"]

    @field_validator("canonical_url")
    @classmethod
    def url_valid(cls, value: str) -> str:
        return safe_url(value)

    @model_validator(mode="after")
    def valid_snapshot(self) -> Self:
        if self.retrieved_at.utcoffset() != timedelta(0):
            raise invalid()
        shops = [o.shop.id for o in self.offers]
        omitted: list[int] = [o.shop_id for o in self.omissions]
        if (
            len(set(shops + omitted)) != len(shops + omitted)
            or len(set(o.price.currency for o in self.offers)) != 1
            or self.coverage != ("complete" if len(shops) == 2 else "partial")
            or any(
                time_omission(o.timestamp, o.expiry, self.retrieved_at)
                for o in self.offers
            )
        ):
            raise invalid()
        return self


def time_omission(
    timestamp: datetime, expiry: datetime | None, now: datetime
) -> OmissionReason | None:
    if timestamp.tzinfo is None or (expiry is not None and expiry.tzinfo is None):
        raise invalid()
    if timestamp > now + timedelta(minutes=5):
        return "future_timestamp"
    # ITAD does not define timestamp age as quote expiry. Preserve old dates
    # with an explicit presentation warning; only an actual expiry excludes.
    if expiry is not None and expiry <= now:
        return "expired"
    return None


def as_object(value: Any) -> dict[str, Any]:
    if type(value) is not dict:
        raise invalid()
    return cast(dict[str, Any], value)


def _date(value: Any) -> datetime:
    if type(value) is not str or len(value) > 40:
        raise invalid()
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise invalid()
    return result


def _named(value: Any) -> ItadNamedId:
    obj = as_object(value)
    return ItadNamedId(id=obj["id"], name=obj["name"])


def _money(value: Any) -> ItadMoney:
    obj = as_object(value)
    # A supplier string is rejected; only canonical project wire uses strings.
    if type(obj["amount"]) not in (int, Decimal):
        raise invalid()
    return ItadMoney(
        amount=obj["amount"], amountInt=obj["amountInt"], currency=obj["currency"]
    )


def project_offer(value: Any, now: datetime) -> ItadOffer | ItadOmission:
    obj = as_object(value)
    shop = _named(obj["shop"])
    if shop.id not in (61, 35):
        raise invalid()
    price, regular = _money(obj["price"]), _money(obj["regular"])
    cut, voucher = obj["cut"], obj["voucher"]
    if type(cut) is not int or not 0 <= cut <= 100:
        raise invalid()
    if voucher is not None and (type(voucher) is not str or len(voucher) > 512):
        raise invalid()
    for key in ("platforms", "drm"):
        if type(obj[key]) is not list or len(obj[key]) > 16:
            raise invalid()
    platforms = tuple(_named(p) for p in obj["platforms"])
    drm = tuple(_named(p) for p in obj["drm"])
    timestamp = _date(obj["timestamp"])
    expiry = None if obj["expiry"] is None else _date(obj["expiry"])
    url = safe_url(obj["url"])
    if price.currency != regular.currency:
        raise invalid()
    reason: OmissionReason | None = None
    if voucher is not None:
        reason = "voucher_condition"
    elif not any(p.id == 1 and p.name == "Windows" for p in platforms):
        reason = "windows_unconfirmed"
    else:
        reason = time_omission(timestamp, expiry, now)
    if reason is not None:
        return ItadOmission(shop_id=cast(Literal[61, 35], shop.id), reason=reason)
    return ItadOffer(
        shop=shop,
        price=price,
        regular=regular,
        cut=cut,
        voucher=None,
        platforms=platforms,
        drm=drm,
        timestamp=timestamp,
        expiry=expiry,
        url=url,
    )
