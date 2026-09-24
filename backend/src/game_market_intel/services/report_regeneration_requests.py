"""Strict inverse reconstruction for persisted same-scope report descriptors."""

from __future__ import annotations

from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
    IgdbGameProfileRegenerationDescriptor,
    IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor,
    IgdbSteamPlayerFeedbackRegenerationDescriptor,
    IgdbSteamStoreBrowserRegenerationDescriptor,
    IgdbSteamStoreRegenerationDescriptor,
    IgdbWikidataGameProfileRegenerationDescriptor,
    WikidataGameProfileRegenerationDescriptor,
)
from game_market_intel.services.report_regeneration_descriptors import (
    build_igdb_game_profile_descriptor,
    build_igdb_steam_player_feedback_browser_descriptor,
    build_igdb_steam_player_feedback_descriptor,
    build_igdb_steam_store_browser_descriptor,
    build_igdb_steam_store_descriptor,
    build_igdb_wikidata_game_profile_descriptor,
    build_wikidata_game_profile_descriptor,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportRequest,
)
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    G11cIgdbMemberSourceReference,
    G11cWikidataMemberSourceReference,
    SelectedIgdbWikidataResearchReportRequest,
)
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchReportRequest,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserResearchComposite,
)

type DirectRegenerationRequest = (
    SelectedIgdbResearchReportRequest
    | SelectedWikidataResearchReportRequest
    | SelectedIgdbWikidataResearchReportRequest
    | SelectedIgdbSteamResearchReportRequest
)
type RegenerationRequest = DirectRegenerationRequest | SteamBrowserResearchComposite


class ReportRegenerationDescriptorError(ValueError):
    """A persisted descriptor could not be reconstructed without changing scope."""


def request_from_regeneration_descriptor(
    descriptor: AutomaticReportRegenerationDescriptor,
) -> RegenerationRequest:
    from game_market_intel.research_reports.joint_contract import JointDescriptor
    from game_market_intel.research_reports.regeneration_descriptors import (
        IgdbItadPriceSnapshotDescriptor,
        IgdbOpenCriticDescriptor,
    )

    if isinstance(descriptor, JointDescriptor):
        selected = descriptor.scope.research_object
        return SelectedIgdbResearchReportRequest(
            igdb_id=int(selected.canonical_source_id),
            selected_title=selected.title,
            research_object_revision=selected.revision,
        )
    if isinstance(
        descriptor, (IgdbItadPriceSnapshotDescriptor, IgdbOpenCriticDescriptor)
    ):
        return SelectedIgdbResearchReportRequest(
            igdb_id=descriptor.binding.igdb_id,
            selected_title=descriptor.selected_title,
            research_object_revision=descriptor.binding.selection_revision,
        )
    if isinstance(descriptor, IgdbGameProfileRegenerationDescriptor):
        request: RegenerationRequest = SelectedIgdbResearchReportRequest(
            igdb_id=descriptor.igdb_id,
            selected_title=descriptor.selected_title,
            research_object_revision=descriptor.research_object_revision,
        )
    elif isinstance(descriptor, WikidataGameProfileRegenerationDescriptor):
        request = SelectedWikidataResearchReportRequest(
            wikidata_qid=descriptor.wikidata_qid,
            selected_title=descriptor.selected_title,
            selected_match_id=descriptor.selected_match_id,
            aggregation_revision=descriptor.aggregation_revision,
            selection_revision=descriptor.selection_revision,
            requested_language=descriptor.requested_language,
        )
    elif isinstance(descriptor, IgdbWikidataGameProfileRegenerationDescriptor):
        wikidata_member, igdb_member = descriptor.member_source_references
        request = SelectedIgdbWikidataResearchReportRequest(
            selected_match_id=descriptor.selected_match_id,
            selected_title=descriptor.selected_title,
            match_classification=descriptor.match_classification,
            aggregation_revision=descriptor.aggregation_revision,
            selection_revision=descriptor.selection_revision,
            member_source_references=(
                G11cWikidataMemberSourceReference(
                    provider=wikidata_member.provider,
                    record_id=wikidata_member.record_id,
                    provider_record_id=wikidata_member.provider_record_id,
                    selected_record_title=wikidata_member.selected_record_title,
                ),
                G11cIgdbMemberSourceReference(
                    provider=igdb_member.provider,
                    record_id=igdb_member.record_id,
                    provider_record_id=igdb_member.provider_record_id,
                    selected_record_title=igdb_member.selected_record_title,
                ),
            ),
            requested_language=descriptor.requested_language,
        )
    elif isinstance(
        descriptor,
        (
            IgdbSteamStoreRegenerationDescriptor,
            IgdbSteamPlayerFeedbackRegenerationDescriptor,
        ),
    ):
        request = SelectedIgdbSteamResearchReportRequest(
            igdb_id=descriptor.igdb_id,
            selected_title=descriptor.selected_title,
            steam_app_id=descriptor.steam_app_id,
            steam_expected_title=descriptor.steam_expected_title,
            research_object_revision=descriptor.research_object_revision,
        )
    elif isinstance(
        descriptor,
        (
            IgdbSteamStoreBrowserRegenerationDescriptor,
            IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor,
        ),
    ):
        request = SteamBrowserResearchComposite(
            igdb_id=descriptor.igdb_id,
            selected_title=descriptor.selected_title,
            steam_app_id=descriptor.steam_app_id,
            steam_expected_title=descriptor.steam_expected_title,
            research_object_revision=descriptor.research_object_revision,
        )
    else:
        raise ReportRegenerationDescriptorError
    if (
        regeneration_descriptor_from_request(request, descriptor.operation)
        != descriptor
    ):
        raise ReportRegenerationDescriptorError
    return request


def regeneration_descriptor_from_request(
    request: RegenerationRequest,
    operation: str,
) -> AutomaticReportRegenerationDescriptor:
    if operation == "research_report_igdb_game_profile_run" and isinstance(
        request, SelectedIgdbResearchReportRequest
    ):
        return build_igdb_game_profile_descriptor(request)
    if operation == "research_report_wikidata_game_profile_run" and isinstance(
        request, SelectedWikidataResearchReportRequest
    ):
        return build_wikidata_game_profile_descriptor(request)
    if operation == "research_report_igdb_wikidata_game_profile_run" and isinstance(
        request, SelectedIgdbWikidataResearchReportRequest
    ):
        return build_igdb_wikidata_game_profile_descriptor(request)
    if isinstance(request, SelectedIgdbSteamResearchReportRequest):
        if operation == "research_report_igdb_steam_store_profile_run":
            return build_igdb_steam_store_descriptor(request)
        if operation == "research_report_igdb_steam_store_player_feedback_run":
            return build_igdb_steam_player_feedback_descriptor(request)
    if isinstance(request, SteamBrowserResearchComposite):
        if operation == "research_report_igdb_steam_store_browser_page_run":
            return build_igdb_steam_store_browser_descriptor(request)
        if operation == (
            "research_report_igdb_steam_store_player_feedback_browser_page_run"
        ):
            return build_igdb_steam_player_feedback_browser_descriptor(request)
    raise ReportRegenerationDescriptorError
