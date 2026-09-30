"""A verified Steam edition retains its own product identity beside the main game."""

from __future__ import annotations

from typing import Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.product_bundle import SingleGameBundleProof
from game_market_intel.sources.itad_projection import Closed


class SteamEdition(Closed):
    igdb_id: str = Field(pattern=r"^[1-9][0-9]{0,15}$")
    title: str = Field(min_length=1, max_length=180)
    steam_app_id: int = Field(strict=True, ge=1, le=4_294_967_295)
    evidence_references: tuple[str, ...] = Field(min_length=4, max_length=7)

    @property
    def proof(self) -> SingleGameBundleProof:
        return SingleGameBundleProof.from_references(
            self.igdb_id, self.evidence_references
        )

    @model_validator(mode="after")
    def verified_product(self) -> Self:
        if (
            self.proof.steam_id != self.steam_app_id
            or self.title != self.title.strip()
            or any(ord(c) < 32 or ord(c) == 127 for c in self.title)
        ):
            raise ValueError("Invalid verified Steam edition.")
        return self
