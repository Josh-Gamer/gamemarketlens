"""A bounded, freshly read provider record for explicit relationship review."""

from __future__ import annotations

import re
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator

from game_market_intel.identity.models import normalize_bounded_text
from game_market_intel.sources.itad_projection import Closed, safe_url, valid_uuid


class NativeGameRecord(Closed):
    provider: Literal["opencritic", "itad", "steam_store"]
    provider_id: str = Field(min_length=1, max_length=36)
    title: str = Field(min_length=1, max_length=180)
    source_url: str = Field(min_length=1, max_length=2048)
    steam_app_id: int | None = Field(default=None, strict=True, gt=0, le=4_294_967_295)
    game_type: Literal["base_game", "unknown"] = "base_game"

    @field_validator("title")
    @classmethod
    def bounded_title(cls, value: str) -> str:
        return normalize_bounded_text(
            value, minimum_scalars=1, maximum_scalars=180, maximum_bytes=720
        )

    @model_validator(mode="after")
    def own_record(self) -> Self:
        identity = self.provider_id
        url = urlsplit(safe_url(self.source_url))
        if self.provider == "steam_store":
            valid = (
                re.fullmatch(r"[1-9][0-9]{0,9}", identity) is not None
                and int(identity) <= 4_294_967_295
                and self.steam_app_id == int(identity)
                and self.game_type == "unknown"
                and url.hostname == "store.steampowered.com"
                and url.path == f"/app/{identity}/"
            )
        elif self.provider == "itad":
            valid_uuid(identity)
            valid = url.hostname in {"isthereanydeal.com", "www.isthereanydeal.com"}
        else:
            valid = (
                re.fullmatch(r"[1-9][0-9]{0,9}", identity) is not None
                and int(identity) <= 2_147_483_647
                and url.hostname in {"opencritic.com", "www.opencritic.com"}
                and url.path.split("/")[:3] == ["", "game", identity]
            )
        if (
            not valid
            or url.query
            or url.fragment
            or self.provider != "steam_store"
            and self.game_type != "base_game"
        ):
            raise ValueError("Source record identity is invalid.")
        return self
