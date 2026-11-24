"""Retained official-site declarations from one admitted, server-fetched game record."""

from __future__ import annotations

import re
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import (
    JointDescriptor,
    JointSourceRecord,
    SourceOutcome,
    digest,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_site_metadata import (
    https_candidate,
    official_host,
)

STEAM_SITE_LOCATOR = "appDetailsUnderlinedLinks/Visit the website/@href"


class OfficialSiteValue(Closed):
    locator: str = Field(min_length=1, max_length=100)
    url: str = Field(min_length=1, max_length=2048)

    @field_validator("url")
    @classmethod
    def safe_declaration(cls, value: str) -> str:
        if official_host(value) is None and https_candidate(value) is None:
            raise ValueError("Invalid official site declaration URL.")
        return value


class OfficialSiteRecord(Closed):
    """Identity metadata only. Search and each retained page need separate grants."""

    stream: Literal["igdb", "steam_store"]
    provider_source_id: str = Field(pattern=r"^[1-9][0-9]{0,9}$")
    source_id: str = Field(pattern=r"^src-[0-9a-f]{12}$")
    values: tuple[OfficialSiteValue, ...] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def source_positions(self) -> Self:
        if self.stream == "steam_store":
            if len(self.values) != 1 or self.values[0].locator != STEAM_SITE_LOCATOR:
                raise ValueError("Expected the selected Steam app's website control.")
        else:
            indices: list[int] = []
            for row in self.values:
                match = re.fullmatch(
                    r"/websites/(0|[1-9]|[12][0-9]|3[01])/url", row.locator
                )
                if match is None:
                    raise ValueError("Invalid IGDB official website locator.")
                indices.append(int(match[1]))
            if indices != sorted(set(indices)):
                raise ValueError("IGDB website records must preserve source positions.")
        return self

    def require_source(
        self,
        descriptor: JointDescriptor,
        sources: tuple[JointSourceRecord, ...],
        outcomes: tuple[SourceOutcome, ...],
    ) -> None:
        scope = descriptor.scope
        source = next((row for row in sources if row.stream == self.stream), None)
        outcome = next((row for row in outcomes if row.stream == self.stream), None)
        binding = next(
            (row for row in scope.bindings if row.stream == self.stream), None
        )
        if (
            binding is None
            or binding.provider_id != self.provider_source_id
            or scope.base_for(self.stream) is not None
            or (
                self.stream == "steam_store" and descriptor.steam_supplement is not None
            )
            or source is None
            or source.source_id != self.source_id
            or source.provider_source_id != self.provider_source_id
            or self.source_id
            != "src-" + digest([scope.sha256, self.stream, source.content_sha256])[:12]
            or outcome is None
            or not outcome.requested
            or outcome.disposition != "acquired"
            or outcome.authorized_dispatch_count < 1
            or outcome.observed_response_count < 1
        ):
            raise ValueError(
                "Official website metadata differs from its acquired game."
            )
