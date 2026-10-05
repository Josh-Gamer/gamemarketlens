"""Typed Steam originals for exact saved purchase evidence revalidation."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_purchase import (
    SteamPurchaseCatalog,
    SteamPurchaseProduct,
)
from game_market_intel.sources.steam_store_html import (
    STEAM_STORE_PROJECTION_SCHEMA,
    SteamStoreProductPageProjectionV1,
    SteamStoreProjectionLimitationEvent,
)


class SteamPurchaseTextLimit(Closed):
    field: Literal["short_description", "about_text"]
    available_scalars: int = Field(strict=True, ge=1, le=1_048_576)
    represented_scalars: int = Field(strict=True, ge=1, le=3500)
    available_bytes: int = Field(strict=True, ge=1, le=4_194_304)
    represented_bytes: int = Field(strict=True, ge=1, le=14_000)
    maximum_scalars: Literal[500, 3500]
    maximum_bytes: Literal[2000, 14000]


class SteamPurchaseEvidence(Closed):
    """Public text and purchase projection only; never raw HTML or account state."""

    catalog: SteamPurchaseCatalog
    validated_title: str = Field(min_length=1, max_length=180)
    canonical_source_url: str = Field(min_length=1, max_length=500)
    observed_language: str = Field(min_length=2, max_length=35)
    short_description: str = Field(min_length=1, max_length=500)
    about_text: str = Field(min_length=1, max_length=3500)
    text_limits: tuple[SteamPurchaseTextLimit, ...] = Field(default=(), max_length=2)

    @model_validator(mode="after")
    def valid_original(self) -> Self:
        if self.observed_language.split("-", 1)[0].lower() != "en":
            raise ValueError("Purchase evidence requires an admitted English page.")
        product = SteamPurchaseProduct.from_url(self.canonical_source_url)
        if product.kind != "app" or product.product_id != self.catalog.base_app_id:
            raise ValueError("Purchase page belongs to another application.")
        if (
            any(ord(c) < 32 or ord(c) == 127 for c in self.validated_title)
            or self.validated_title != self.validated_title.strip()
        ):
            raise ValueError("Invalid purchase source title.")
        seen: set[str] = set()
        for event in self.text_limits:
            text = getattr(self, event.field)
            ceiling = 500 if event.field == "short_description" else 3500
            if (
                event.field in seen
                or event.maximum_scalars != ceiling
                or event.maximum_bytes != ceiling * 4
                or event.represented_scalars != len(text)
                or event.represented_bytes != len(text.encode("utf-8"))
                or event.available_scalars < event.represented_scalars
                or event.available_bytes < event.represented_bytes
                or (
                    event.available_scalars <= event.maximum_scalars
                    and event.available_bytes <= event.maximum_bytes
                )
            ):
                raise ValueError("Purchase text limitation differs from its original.")
            seen.add(event.field)
        self.projection().canonical_content_text()
        return self

    @classmethod
    def from_projection(cls, value: SteamStoreProductPageProjectionV1) -> Self:
        if value.purchase_options is None or (
            value.steam_app_id != value.purchase_options.base_app_id
            or value.retrieved_at != value.purchase_options.observed_at
        ):
            raise ValueError("Purchase originals differ from the collected page.")
        return cls(
            catalog=value.purchase_options,
            validated_title=value.validated_title,
            canonical_source_url=value.canonical_source_url,
            observed_language=value.observed_language,
            short_description=value.short_description,
            about_text=value.about_text,
            text_limits=tuple(
                SteamPurchaseTextLimit.model_validate(row.canonical_dict())
                for row in value.projection_limitation_events
            ),
        )

    def projection(self) -> SteamStoreProductPageProjectionV1:
        return SteamStoreProductPageProjectionV1(
            schema_version=STEAM_STORE_PROJECTION_SCHEMA,
            steam_app_id=self.catalog.base_app_id,
            validated_title=self.validated_title,
            canonical_source_url=self.canonical_source_url,
            observed_language=self.observed_language,
            short_description=self.short_description,
            about_text=self.about_text,
            projection_limitation_events=tuple(
                SteamStoreProjectionLimitationEvent(**row.model_dump())
                for row in self.text_limits
            ),
            retrieved_at=self.catalog.observed_at,
            purchase_options=self.catalog,
        )
