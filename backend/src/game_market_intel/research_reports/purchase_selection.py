"""User-selected purchase product, separate from game and edition identities."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_purchase import (
    SteamAppId,
    SteamPurchaseCatalog,
    SteamPurchaseProduct,
)


class SteamPurchaseSelection(Closed):
    base_app_id: SteamAppId
    product: SteamPurchaseProduct
    title: str = Field(min_length=1, max_length=180)
    included_app_ids: tuple[SteamAppId, ...] = Field(min_length=1, max_length=8)
    own_addon_app_ids: tuple[SteamAppId, ...] = Field(default=(), max_length=12)
    verified_at: datetime
    relationship: Literal["author_selected_purchase_option"] = (
        "author_selected_purchase_option"
    )

    @model_validator(mode="after")
    def verified_contents(self) -> Self:
        # Reuse the same closed contents/title/time validation as source evidence.
        SteamPurchaseCatalog.model_validate(
            {
                "base_app_id": self.base_app_id,
                "observed_at": self.verified_at,
                "own_addon_app_ids": self.own_addon_app_ids,
                "status": "available",
                "offers": (
                    {
                        "product": self.product,
                        "title": self.title,
                        "included_app_ids": self.included_app_ids,
                        "membership": (
                            "base_only"
                            if self.included_app_ids == (self.base_app_id,)
                            else "base_and_own_addons"
                        ),
                        "price_status": "unavailable",
                        "purchase_mode": "unknown",
                    },
                ),
            }
        )
        return self

    @classmethod
    def from_catalog(
        cls, catalog: SteamPurchaseCatalog, product: SteamPurchaseProduct
    ) -> Self:
        offer = next((o for o in catalog.offers if o.product == product), None)
        if offer is None or offer.membership == "unverified":
            raise ValueError("Purchase contents are not verified for this game.")
        return cls(
            base_app_id=catalog.base_app_id,
            product=product,
            title=offer.title,
            included_app_ids=offer.included_app_ids,
            own_addon_app_ids=catalog.own_addon_app_ids,
            verified_at=catalog.observed_at,
        )

    def matches_catalog(self, catalog: SteamPurchaseCatalog) -> bool:
        try:
            current = self.from_catalog(catalog, self.product)
        except ValueError:
            return False
        return (
            current.base_app_id == self.base_app_id
            and current.title == self.title
            and current.included_app_ids == self.included_app_ids
        )
