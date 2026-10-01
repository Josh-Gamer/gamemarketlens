"""Source-native joint bindings; legacy IGDB projections remain unchanged."""

from __future__ import annotations

import re
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class NativeBinding(BaseModel):
    model_config = ConfigDict(
        strict=True, frozen=True, extra="forbid", hide_input_in_errors=True
    )


class NativePriceBinding(NativeBinding):
    native_identity: Literal["steam", "provider"] = "steam"
    steam_app_id: int | None = Field(gt=0, le=4_294_967_295)
    itad_id: str
    selection_revision: int = Field(gt=0)
    country: Literal["US"] = "US"
    shops: tuple[Literal[61], Literal[35]] = (61, 35)
    platform: Literal["Windows"] = "Windows"
    vouchers: Literal[False] = False
    contract: Literal["joint_native_itad_price_snapshot_v1"] = (
        "joint_native_itad_price_snapshot_v1"
    )

    @model_validator(mode="after")
    def exact_provider_id(self) -> Self:
        if str(UUID(self.itad_id)) != self.itad_id:
            raise ValueError("A native price binding requires its exact ITAD ID.")
        if self.native_identity == "steam" and self.steam_app_id is None:
            raise ValueError("The declared Steam cross-ID is missing.")
        return self

    @property
    def igdb_id(self) -> None:
        return None


class NativeCriticBinding(NativeBinding):
    native_identity: Literal["steam", "wikidata", "provider"]
    steam_app_id: int | None = Field(gt=0, le=4_294_967_295)
    wikidata_id: str | None = None
    opencritic_game_id: int = Field(gt=0, le=2_147_483_647)
    selection_revision: int = Field(gt=0)
    contract: Literal["opencritic_rapidapi_swaggerhub_1_0_0"] = (
        "opencritic_rapidapi_swaggerhub_1_0_0"
    )
    selection_method: Literal[
        "official_steam_cross_id", "wikidata_cross_id", "author_confirmed_candidate"
    ]

    @model_validator(mode="after")
    def exact_native_edge(self) -> Self:
        if self.native_identity == "steam":
            if (
                self.steam_app_id is None
                or self.wikidata_id is not None
                or self.selection_method != "official_steam_cross_id"
            ):
                raise ValueError("Native critic evidence requires its Steam cross-ID.")
        elif self.native_identity == "wikidata":
            if (
                self.wikidata_id is None
                or re.fullmatch(r"Q[1-9][0-9]{0,19}", self.wikidata_id) is None
                or self.selection_method != "wikidata_cross_id"
            ):
                raise ValueError(
                    "Native critic evidence requires its Wikidata cross-ID."
                )
        elif (
            self.wikidata_id is not None
            or self.selection_method != "author_confirmed_candidate"
        ):
            raise ValueError(
                "A provider-native critic ID requires explicit confirmation."
            )
        return self

    @property
    def igdb_id(self) -> None:
        return None
