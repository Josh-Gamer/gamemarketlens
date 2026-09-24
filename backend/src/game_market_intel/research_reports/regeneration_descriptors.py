"""Private, backend-owned descriptors for exact same-scope report regeneration."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import ConfigDict, Field, TypeAdapter, field_validator

from game_market_intel.identity.models import (
    normalize_bounded_text,
    validate_canonical_language_tag,
)
from game_market_intel.models import ContractModel
from game_market_intel.research_reports.joint_contract import JointDescriptor
from game_market_intel.sources.itad_projection import ItadBinding
from game_market_intel.sources.opencritic_critic import OpenCriticBinding

if TYPE_CHECKING:
    from game_market_intel.research_reports.published_results import (
        AutomaticReportFamily,
        EligibleAutomaticReportOperation,
    )


class _DescriptorModel(ContractModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, str_strip_whitespace=False
    )


class _SelectedTitleDescriptor(_DescriptorModel):
    selected_title: str

    @field_validator("selected_title")
    @classmethod
    def validate_selected_title(cls, value: str) -> str:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=180,
            maximum_bytes=720,
        )


class _SteamBindingDescriptor(_SelectedTitleDescriptor):
    igdb_id: int = Field(gt=0)
    steam_app_id: int = Field(gt=0, le=4_294_967_295)
    steam_expected_title: str
    research_object_revision: int = Field(gt=0)

    @field_validator("steam_expected_title")
    @classmethod
    def validate_steam_expected_title(cls, value: str) -> str:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=180,
            maximum_bytes=720,
        )


class IgdbGameProfileRegenerationDescriptor(_SelectedTitleDescriptor):
    descriptor_version: Literal[1] = 1
    operation: Literal["research_report_igdb_game_profile_run"] = (
        "research_report_igdb_game_profile_run"
    )
    report_family: Literal["igdb_game_profile"] = "igdb_game_profile"
    igdb_id: int = Field(gt=0)
    research_object_revision: int = Field(gt=0)


class WikidataGameProfileRegenerationDescriptor(_SelectedTitleDescriptor):
    descriptor_version: Literal[1] = 1
    operation: Literal["research_report_wikidata_game_profile_run"] = (
        "research_report_wikidata_game_profile_run"
    )
    report_family: Literal["wikidata_game_profile"] = "wikidata_game_profile"
    wikidata_qid: str = Field(pattern=r"^Q[1-9][0-9]{0,19}$")
    selected_match_id: str = Field(pattern=r"^gim-[0-9a-f]{12}$")
    aggregation_revision: str = Field(pattern=r"^agr-[0-9a-f]{12}$")
    selection_revision: int = Field(gt=0)
    requested_language: str

    @field_validator("requested_language")
    @classmethod
    def validate_requested_language(cls, value: str) -> str:
        return validate_canonical_language_tag(value)


class WikidataMemberSourceReferenceDescriptor(_DescriptorModel):
    provider: Literal["wikidata"] = "wikidata"
    record_id: str = Field(pattern=r"^pir-[0-9a-f]{12}$")
    provider_record_id: str = Field(pattern=r"^Q[1-9][0-9]{0,19}$")
    selected_record_title: str

    @field_validator("selected_record_title")
    @classmethod
    def validate_selected_record_title(cls, value: str) -> str:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=300,
            maximum_bytes=1_200,
        )


class IgdbMemberSourceReferenceDescriptor(_DescriptorModel):
    provider: Literal["igdb"] = "igdb"
    record_id: str = Field(pattern=r"^pir-[0-9a-f]{12}$")
    provider_record_id: int = Field(gt=0)
    selected_record_title: str

    @field_validator("selected_record_title")
    @classmethod
    def validate_selected_record_title(cls, value: str) -> str:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=300,
            maximum_bytes=1_200,
        )


class IgdbWikidataGameProfileRegenerationDescriptor(_SelectedTitleDescriptor):
    descriptor_version: Literal[1] = 1
    operation: Literal["research_report_igdb_wikidata_game_profile_run"] = (
        "research_report_igdb_wikidata_game_profile_run"
    )
    report_family: Literal["igdb_wikidata_game_profile"] = "igdb_wikidata_game_profile"
    selected_match_id: str = Field(pattern=r"^gim-[0-9a-f]{12}$")
    match_classification: Literal["strong_match", "possible_match"]
    aggregation_revision: str = Field(pattern=r"^agr-[0-9a-f]{12}$")
    selection_revision: int = Field(gt=0)
    member_source_references: tuple[
        WikidataMemberSourceReferenceDescriptor,
        IgdbMemberSourceReferenceDescriptor,
    ]
    requested_language: str

    @field_validator("requested_language")
    @classmethod
    def validate_requested_language(cls, value: str) -> str:
        return validate_canonical_language_tag(value)


class IgdbSteamStoreRegenerationDescriptor(_SteamBindingDescriptor):
    descriptor_version: Literal[1] = 1
    operation: Literal["research_report_igdb_steam_store_profile_run"] = (
        "research_report_igdb_steam_store_profile_run"
    )
    report_family: Literal["igdb_steam_store_profile"] = "igdb_steam_store_profile"


class IgdbSteamStoreBrowserRegenerationDescriptor(_SteamBindingDescriptor):
    descriptor_version: Literal[1] = 1
    operation: Literal["research_report_igdb_steam_store_browser_page_run"] = (
        "research_report_igdb_steam_store_browser_page_run"
    )
    report_family: Literal["igdb_steam_store_browser_profile"] = (
        "igdb_steam_store_browser_profile"
    )


class IgdbSteamPlayerFeedbackRegenerationDescriptor(_SteamBindingDescriptor):
    descriptor_version: Literal[1] = 1
    operation: Literal["research_report_igdb_steam_store_player_feedback_run"] = (
        "research_report_igdb_steam_store_player_feedback_run"
    )
    report_family: Literal["igdb_steam_player_feedback"] = "igdb_steam_player_feedback"


class IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor(_SteamBindingDescriptor):
    descriptor_version: Literal[1] = 1
    operation: Literal[
        "research_report_igdb_steam_store_player_feedback_browser_page_run"
    ] = "research_report_igdb_steam_store_player_feedback_browser_page_run"
    report_family: Literal["igdb_steam_player_feedback_browser"] = (
        "igdb_steam_player_feedback_browser"
    )


class IgdbItadPriceSnapshotDescriptor(_SelectedTitleDescriptor):
    descriptor_version: Literal[1] = 1
    operation: Literal["research_report_igdb_itad_price_snapshot_run"] = (
        "research_report_igdb_itad_price_snapshot_run"
    )
    report_family: Literal["igdb_itad_price_snapshot"] = "igdb_itad_price_snapshot"
    binding: ItadBinding


class IgdbOpenCriticDescriptor(_SelectedTitleDescriptor):
    descriptor_version: Literal[1] = 1
    operation: Literal["research_report_igdb_opencritic_critic_evidence_run"] = (
        "research_report_igdb_opencritic_critic_evidence_run"
    )
    report_family: Literal["igdb_opencritic_critic_evidence"] = (
        "igdb_opencritic_critic_evidence"
    )
    binding: OpenCriticBinding


type AutomaticReportRegenerationDescriptor = Annotated[
    JointDescriptor
    | IgdbGameProfileRegenerationDescriptor
    | IgdbItadPriceSnapshotDescriptor
    | IgdbOpenCriticDescriptor
    | WikidataGameProfileRegenerationDescriptor
    | IgdbWikidataGameProfileRegenerationDescriptor
    | IgdbSteamStoreRegenerationDescriptor
    | IgdbSteamStoreBrowserRegenerationDescriptor
    | IgdbSteamPlayerFeedbackRegenerationDescriptor
    | IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor,
    Field(discriminator="operation"),
]

AUTOMATIC_REPORT_REGENERATION_DESCRIPTOR_ADAPTER: TypeAdapter[
    AutomaticReportRegenerationDescriptor
] = TypeAdapter(AutomaticReportRegenerationDescriptor)


def regeneration_scope_sha256(
    descriptor: AutomaticReportRegenerationDescriptor,
) -> str:
    """Return the exact metadata-v2 same-scope digest."""

    canonical = json.dumps(
        {
            "scope_version": 2,
            "regeneration_descriptor": descriptor.model_dump(mode="json"),
        },
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8", "strict")
    return hashlib.sha256(canonical).hexdigest()


def descriptor_operation_and_family(
    descriptor: AutomaticReportRegenerationDescriptor,
) -> tuple[EligibleAutomaticReportOperation, AutomaticReportFamily]:
    return descriptor.operation, descriptor.report_family
