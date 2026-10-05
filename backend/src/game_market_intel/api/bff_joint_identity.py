"""A durable identity selection, explicitly distinct from fresh provider search."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import (
    Field,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer,
)

from game_market_intel.research_reports.edition_base import EditionBase
from game_market_intel.research_reports.joint_contract import (
    BindingExclusion,
    JointBinding,
    Stream,
    utc,
)
from game_market_intel.research_reports.joint_selection import JointSelection
from game_market_intel.research_reports.purchase_selection import SteamPurchaseSelection
from game_market_intel.research_reports.steam_edition import SteamEdition
from game_market_intel.sources.itad_projection import Closed, safe_url


class JointSteamCandidate(Closed):
    title: str = Field(min_length=1, max_length=180)
    binding: JointBinding
    source_url: str

    _url = field_validator("source_url")(safe_url)


class JointIdentityData(Closed):
    operation: Literal["joint_game_identity_manifest"] = "joint_game_identity_manifest"
    selection: JointSelection
    requested_streams: tuple[Stream, ...] = Field(min_length=1, max_length=6)
    verified_at: datetime
    expires_at: datetime
    fresh_source_requests: int = Field(default=0, strict=True, ge=0, le=32)
    bound_streams: tuple[Stream, ...] | None = Field(default=None, max_length=6)
    trial_ends_at: datetime | None = None
    private_access: bool = False
    binding_exclusions: tuple[BindingExclusion, ...] = Field(default=(), max_length=5)
    report_generated: Literal[False] = False
    steam_candidate: JointSteamCandidate | None = None
    steam_edition: SteamEdition | None = None
    edition_base: EditionBase | None = None
    purchase_selection: SteamPurchaseSelection | None = None

    _utc = field_validator("verified_at", "expires_at")(utc)

    @model_serializer(mode="wrap")
    def stable_original(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, object]:
        value: dict[str, object] = handler(self)
        if self.steam_edition is None:
            value.pop("steam_edition", None)
        if self.edition_base is None:
            value.pop("edition_base", None)
        if self.purchase_selection is None:
            value.pop("purchase_selection", None)
        return value
