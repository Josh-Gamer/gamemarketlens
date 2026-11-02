"""Platform identity retained inside every indivisible player-ceiling marker."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from game_market_intel.sources.igdb_multiplayer_modes import MultiplayerPlatform
from game_market_intel.sources.itad_projection import Closed


class PlayNumericContext(Closed):
    source_index: int = Field(ge=0, lt=64)
    platform: MultiplayerPlatform | None

    def label(self, language: Literal["en", "zh-CN", "zh-TW"]) -> str:
        index = ("en", "zh-CN", "zh-TW").index(language)
        platform = self.platform
        if platform is None:
            return ("platform unspecified", "平台未注明", "平台未註明")[index]
        return platform.name or f"IGDB platform {platform.id}"
