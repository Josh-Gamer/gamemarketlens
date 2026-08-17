"""Side-effect-free descriptor builders from already validated report requests."""

from __future__ import annotations

from game_market_intel.research_reports.regeneration_descriptors import (
    IgdbGameProfileRegenerationDescriptor,
    IgdbMemberSourceReferenceDescriptor,
    IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor,
    IgdbSteamPlayerFeedbackRegenerationDescriptor,
    IgdbSteamStoreBrowserRegenerationDescriptor,
    IgdbSteamStoreRegenerationDescriptor,
    IgdbWikidataGameProfileRegenerationDescriptor,
    WikidataGameProfileRegenerationDescriptor,
    WikidataMemberSourceReferenceDescriptor,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportRequest,
)
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    SelectedIgdbWikidataResearchReportRequest,
)
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchReportRequest,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserResearchComposite,
)


def build_igdb_game_profile_descriptor(
    request: SelectedIgdbResearchReportRequest,
) -> IgdbGameProfileRegenerationDescriptor:
    return IgdbGameProfileRegenerationDescriptor(
        igdb_id=request.igdb_id,
        selected_title=request.selected_title,
        research_object_revision=request.research_object_revision,
    )


def build_wikidata_game_profile_descriptor(
    request: SelectedWikidataResearchReportRequest,
) -> WikidataGameProfileRegenerationDescriptor:
    return WikidataGameProfileRegenerationDescriptor(
        wikidata_qid=request.wikidata_qid,
        selected_title=request.selected_title,
        selected_match_id=request.selected_match_id,
        aggregation_revision=request.aggregation_revision,
        selection_revision=request.selection_revision,
        requested_language=request.requested_language,
    )


def build_igdb_wikidata_game_profile_descriptor(
    request: SelectedIgdbWikidataResearchReportRequest,
) -> IgdbWikidataGameProfileRegenerationDescriptor:
    return IgdbWikidataGameProfileRegenerationDescriptor(
        selected_match_id=request.selected_match_id,
        selected_title=request.selected_title,
        match_classification=request.match_classification,
        aggregation_revision=request.aggregation_revision,
        selection_revision=request.selection_revision,
        member_source_references=(
            WikidataMemberSourceReferenceDescriptor(
                provider=request.wikidata_member.provider,
                record_id=request.wikidata_member.record_id,
                provider_record_id=request.wikidata_member.provider_record_id,
                selected_record_title=(request.wikidata_member.selected_record_title),
            ),
            IgdbMemberSourceReferenceDescriptor(
                provider=request.igdb_member.provider,
                record_id=request.igdb_member.record_id,
                provider_record_id=request.igdb_member.provider_record_id,
                selected_record_title=request.igdb_member.selected_record_title,
            ),
        ),
        requested_language=request.requested_language,
    )


def build_igdb_steam_store_descriptor(
    request: SelectedIgdbSteamResearchReportRequest,
) -> IgdbSteamStoreRegenerationDescriptor:
    return IgdbSteamStoreRegenerationDescriptor(
        igdb_id=request.igdb_id,
        selected_title=request.selected_title,
        steam_app_id=request.steam_app_id,
        steam_expected_title=request.steam_expected_title,
        research_object_revision=request.research_object_revision,
    )


def build_igdb_steam_store_browser_descriptor(
    composite: SteamBrowserResearchComposite,
) -> IgdbSteamStoreBrowserRegenerationDescriptor:
    return IgdbSteamStoreBrowserRegenerationDescriptor(
        igdb_id=composite.igdb_id,
        selected_title=composite.selected_title,
        steam_app_id=composite.steam_app_id,
        steam_expected_title=composite.steam_expected_title,
        research_object_revision=composite.research_object_revision,
    )


def build_igdb_steam_player_feedback_descriptor(
    request: SelectedIgdbSteamResearchReportRequest,
) -> IgdbSteamPlayerFeedbackRegenerationDescriptor:
    return IgdbSteamPlayerFeedbackRegenerationDescriptor(
        igdb_id=request.igdb_id,
        selected_title=request.selected_title,
        steam_app_id=request.steam_app_id,
        steam_expected_title=request.steam_expected_title,
        research_object_revision=request.research_object_revision,
    )


def build_igdb_steam_player_feedback_browser_descriptor(
    composite: SteamBrowserResearchComposite,
) -> IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor:
    return IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor(
        igdb_id=composite.igdb_id,
        selected_title=composite.selected_title,
        steam_app_id=composite.steam_app_id,
        steam_expected_title=composite.steam_expected_title,
        research_object_revision=composite.research_object_revision,
    )
