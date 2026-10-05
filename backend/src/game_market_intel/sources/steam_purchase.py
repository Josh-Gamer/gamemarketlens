"""Bounded public Steam purchase products, independent of game AppIDs."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator

from game_market_intel.sources.itad_projection import Closed

UINT32_MAX = 4_294_967_295
SteamProductKind = Literal["app", "sub", "bundle"]
SteamAppId = Annotated[int, Field(strict=True, ge=1, le=UINT32_MAX)]


class SteamPurchaseProduct(Closed):
    kind: SteamProductKind
    product_id: int = Field(strict=True, ge=1, le=UINT32_MAX)

    @property
    def canonical_url(self) -> str:
        return f"https://store.steampowered.com/{self.kind}/{self.product_id}/"

    @classmethod
    def from_url(cls, value: str) -> Self:
        """A supplied URL identifies a candidate, never its contents or price."""
        if (
            type(value) is not str
            or len(value) > 500
            or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value)
            or "\\" in value
        ):
            raise ValueError("Invalid Steam purchase URL.")
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or parsed.netloc != "store.steampowered.com"
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Invalid Steam purchase URL.")
        match = re.fullmatch(
            r"/(app|sub|bundle)/([1-9][0-9]{0,9})(?:/[A-Za-z0-9_-]+)?/?",
            parsed.path,
        )
        if match is None:
            raise ValueError("Invalid Steam purchase URL.")
        return cls.model_validate({"kind": match[1], "product_id": int(match[2])})


class SteamPurchaseOffer(Closed):
    """An observed offer; membership and purchaser eligibility stay explicit."""

    product: SteamPurchaseProduct
    title: str = Field(min_length=1, max_length=180)
    included_app_ids: tuple[SteamAppId, ...] = Field(min_length=1, max_length=8)
    membership: Literal["base_only", "base_and_own_addons", "unverified"]
    price_minor: int | None = Field(default=None, strict=True, ge=0, le=100_000_000)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    price_status: Literal["observed", "unavailable"]
    purchase_mode: Literal["standard", "complete_set", "must_buy_set", "unknown"]

    @field_validator("title")
    @classmethod
    def safe_title(cls, value: str) -> str:
        if value != value.strip() or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Invalid purchase title.")
        return value

    @field_validator("included_app_ids")
    @classmethod
    def exact_members(cls, value: tuple[int, ...]) -> tuple[int, ...]:
        if any(
            type(i) is not int or not 0 < i <= UINT32_MAX for i in value
        ) or value != tuple(sorted(set(value))):
            raise ValueError("Invalid purchase membership.")
        return value

    @model_validator(mode="after")
    def coherent_price(self) -> Self:
        complete = self.price_minor is not None and self.currency is not None
        if (self.price_status == "observed") != complete or (
            self.price_status == "unavailable"
            and (self.price_minor is not None or self.currency is not None)
        ):
            raise ValueError("A purchase price requires an explicit currency.")
        if self.product.kind != "bundle" and self.purchase_mode not in {
            "standard",
            "unknown",
        }:
            raise ValueError("Bundle purchase modes require a bundle.")
        if self.product.kind == "app" and self.included_app_ids != (
            self.product.product_id,
        ):
            raise ValueError("Application product differs from its member.")
        return self


class SteamPurchaseCatalog(Closed):
    """One app page's bounded offers; country is unknown unless established."""

    schema_version: Literal["steam_purchase_catalog_v1"] = "steam_purchase_catalog_v1"
    base_app_id: int = Field(strict=True, ge=1, le=UINT32_MAX)
    observed_at: datetime
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    own_addon_app_ids: tuple[SteamAppId, ...] = Field(default=(), max_length=12)
    offers: tuple[SteamPurchaseOffer, ...] = Field(default=(), max_length=5)
    omitted_offers: int = Field(default=0, strict=True, ge=0, le=1000)
    status: Literal["available", "unavailable", "structure_changed"]

    @field_validator("observed_at")
    @classmethod
    def utc_time(cls, value: datetime) -> datetime:
        if value.utcoffset() != timedelta(0):
            raise ValueError("Purchase observation requires aware UTC.")
        return value

    @field_validator("own_addon_app_ids")
    @classmethod
    def exact_addons(cls, value: tuple[int, ...]) -> tuple[int, ...]:
        return SteamPurchaseOffer.exact_members(value)

    @model_validator(mode="after")
    def bounded_membership(self) -> Self:
        if self.base_app_id in self.own_addon_app_ids:
            raise ValueError("Base game cannot be its own add-on.")
        seen: set[tuple[SteamProductKind, int]] = set()
        allowed = {self.base_app_id, *self.own_addon_app_ids}
        for offer in self.offers:
            identity = (offer.product.kind, offer.product.product_id)
            if identity in seen or self.base_app_id not in offer.included_app_ids:
                raise ValueError("Duplicate or unrelated purchase offer.")
            seen.add(identity)
            if offer.membership == "base_only" and offer.included_app_ids != (
                self.base_app_id,
            ):
                raise ValueError("Base-only offer has additional members.")
            if offer.membership == "base_and_own_addons" and (
                len(offer.included_app_ids) < 2
                or not set(offer.included_app_ids).issubset(allowed)
            ):
                raise ValueError("Bundle includes unverified additional games.")
        if (self.status == "available") != bool(self.offers):
            raise ValueError("Purchase catalog status differs from its offers.")
        return self

    @property
    def source_url(self) -> str:
        return f"https://store.steampowered.com/app/{self.base_app_id}/"
