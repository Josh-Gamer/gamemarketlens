"""C17 explicit browser input provenance; never raw HTML or pairing secrets."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_store_browser_capsule import (
    validate_steam_browser_product_page_url,
)
from game_market_intel.sources.steam_store_html import SteamStoreProductPageProjectionV1


@dataclass(frozen=True, repr=False)
class PreparedSteamSupplement:
    provenance: SteamSupplement
    projection: SteamStoreProductPageProjectionV1


class SteamSupplement(Closed):
    input_version: Literal[1] = 1
    method: Literal["user_supplied_steam_store_capsule"] = (
        "user_supplied_steam_store_capsule"
    )
    relationship: Literal["new_input_scope_root"] = "new_input_scope_root"
    steam_app_id: int = Field(gt=0, le=4_294_967_295)
    page_url: str = Field(max_length=2048)
    received_at: datetime
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    previous_report_id: str | None = Field(
        default=None, pattern=r"^report-[0-9a-f]{12}$"
    )

    @field_validator("received_at")
    @classmethod
    def utc_stamp(cls, value: datetime) -> datetime:
        from game_market_intel.research_reports.joint_contract import utc

        return utc(value)

    @model_validator(mode="after")
    def exact_page(self) -> Self:
        validate_steam_browser_product_page_url(self.page_url, self.steam_app_id)
        return self
