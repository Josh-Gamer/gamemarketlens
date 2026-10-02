"""Closed native-source supplement hints; shared legacy capture bounds."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, field_validator

from game_market_intel.research_reports.joint_selection import (
    SelectedNeutralResearchRequest,
)
from game_market_intel.services.steam_browser_handoff import (
    BRIDGE_NONCE_PATTERN,
    PAIRING_ID_PATTERN,
    PAIRING_TOKEN_PATTERN,
    SteamBrowserHandoffBeginRequest,
    SteamBrowserHandoffRequest,
    SteamBrowserHandoffSubmitRequest,
)
from game_market_intel.sources.steam_store_html import UINT32_MAX


class NativeSteamSelection(SelectedNeutralResearchRequest):
    steam_app_id: int = Field(gt=0, le=UINT32_MAX)
    steam_expected_title: str

    @field_validator("steam_expected_title")
    @classmethod
    def bounded_steam_title(cls, value: str) -> str:
        return SteamBrowserHandoffBeginRequest.validate_title(value)


class NativeSteamBegin(NativeSteamSelection):
    handoff_stage: Literal["begin"]


class NativeSteamCancel(NativeSteamSelection):
    handoff_stage: Literal["cancel"]
    pairing_id: str = Field(pattern=PAIRING_ID_PATTERN)
    pairing_token: str = Field(pattern=PAIRING_TOKEN_PATTERN, repr=False)
    bridge_nonce: str = Field(pattern=BRIDGE_NONCE_PATTERN)
    cancel_reason: Literal["user_cancelled", "source_age_assurance_unsupported"]


class NativeSteamSubmit(NativeSteamSelection):
    handoff_stage: Literal["submit"]
    pairing_id: str = Field(pattern=PAIRING_ID_PATTERN)
    pairing_token: str = Field(pattern=PAIRING_TOKEN_PATTERN, repr=False)
    bridge_nonce: str = Field(pattern=BRIDGE_NONCE_PATTERN)
    capture_method: Literal["webextension_active_tab"]
    capture_protocol: Literal["steam_store_browser_parser_capsule_v1"]
    page_url: str
    page_html: str = Field(repr=False)

    @field_validator("page_url")
    @classmethod
    def bounded_url(cls, value: str) -> str:
        return SteamBrowserHandoffSubmitRequest.validate_page_url_bound(value)

    @field_validator("page_html")
    @classmethod
    def bounded_capsule(cls, value: str) -> str:
        return SteamBrowserHandoffSubmitRequest.validate_page_html_bound(value)


type NativeSteamRequest = Annotated[
    NativeSteamBegin | NativeSteamCancel | NativeSteamSubmit,
    Field(discriminator="handoff_stage"),
]
type JointSteamRequest = SteamBrowserHandoffRequest | NativeSteamRequest
type JointSteamBegin = SteamBrowserHandoffBeginRequest | NativeSteamBegin
