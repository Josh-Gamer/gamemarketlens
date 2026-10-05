"""Closed preparation review of products observed on the bound Steam page."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import model_validator

from game_market_intel.research_reports.joint_selection import JointSelection
from game_market_intel.research_reports.purchase_selection import SteamPurchaseSelection
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_purchase import (
    SteamPurchaseCatalog,
    SteamPurchaseProduct,
)


class PurchaseReviewRequest(Closed):
    action: Literal["review_purchase"]
    stage: Literal["inspect", "confirm"]
    selection: JointSelection
    product: SteamPurchaseProduct | None = None
    reviewed: SteamPurchaseSelection | None = None

    @model_validator(mode="after")
    def exact_review(self) -> Self:
        if self.stage == "inspect":
            if self.reviewed is not None:
                raise ValueError("Inspection cannot confirm a purchase.")
        elif (
            self.product is None
            or self.reviewed is None
            or self.reviewed.product != self.product
        ):
            raise ValueError("Confirmation requires the reviewed purchase identity.")
        return self


class PurchaseReview(Closed):
    operation: Literal["steam_purchase_review"] = "steam_purchase_review"
    selection: JointSelection
    catalog: SteamPurchaseCatalog
    requested_product: SteamPurchaseProduct | None
    reviewed: SteamPurchaseSelection | None
    report_generated: Literal[False] = False
