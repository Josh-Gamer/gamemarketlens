"""Project an existing validated selection into a server-owned execution binding."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.sources.opencritic_critic import OpenCriticBinding

if TYPE_CHECKING:
    from game_market_intel.research_reports.controlled_research import (
        ControlledResearchConfiguration,
    )


def controlled_selection(
    config: ControlledResearchConfiguration, family: str, request: object
) -> tuple[int, str]:
    # Local imports keep domain configuration independent of service construction.
    from game_market_intel.services.selected_igdb_research_report import (
        SelectedIgdbResearchReportRequest,
    )
    from game_market_intel.services.selected_igdb_wikidata_research_report import (
        SelectedIgdbWikidataResearchReportRequest,
    )
    from game_market_intel.services.selected_wikidata_research_report import (
        SelectedWikidataResearchReportRequest,
    )

    legacy = config.mode == "igdb_only"
    if config.mode == "joint_selected":
        from game_market_intel.research_reports.joint_selection import (
            SelectedNeutralResearchRequest,
            selection_matches_scope,
        )

        joint = config.joint
        if (
            joint is None
            or family != "joint_game_evidence"
            or not isinstance(
                request,
                (SelectedIgdbResearchReportRequest, SelectedNeutralResearchRequest),
            )
            or not selection_matches_scope(request, joint.scope)
        ):
            raise ResearchCostUnavailable()
        return request.research_object_revision, request.model_dump_json()
    if config.mode == "opencritic_selected":
        critic = config.opencritic
        if (
            critic is None
            or family != "igdb_opencritic_critic_evidence"
            or type(request) is not SelectedIgdbResearchReportRequest
            or request.igdb_id != critic.binding.igdb_id
            or request.selected_title != config.igdb_title
            or (
                isinstance(critic.binding, OpenCriticBinding)
                and request.research_object_revision
                != critic.binding.selection_revision
            )
        ):
            raise ResearchCostUnavailable()
        return request.research_object_revision, request.model_dump_json()
    if config.mode == "itad_price_selected":
        if (
            family != "igdb_itad_price_snapshot"
            or type(request) is not SelectedIgdbResearchReportRequest
            or request.igdb_id != config.igdb_id
            or request.selected_title != config.igdb_title
            or request.research_object_revision != config.itad_revision
        ):
            raise ResearchCostUnavailable()
        return request.research_object_revision, request.model_dump_json()
    if config.mode in {"steam_store_selected", "steam_feedback_selected"}:
        from game_market_intel.services.selected_igdb_steam_research_report import (
            SelectedIgdbSteamResearchReportRequest,
        )
        from game_market_intel.services.steam_browser_handoff import (
            SteamBrowserResearchComposite,
        )

        if family not in config.families:
            raise ResearchCostUnavailable()
        if (
            family in {"steam_browser", "feedback_browser"}
            and type(request) is SteamBrowserResearchComposite
        ):
            try:
                request = SelectedIgdbSteamResearchReportRequest.model_validate(
                    request.ordered_dict(), strict=True
                )
            except ValueError:
                raise ResearchCostUnavailable() from None
        if type(request) is not SelectedIgdbSteamResearchReportRequest or (
            request.igdb_id != config.igdb_id
            or request.selected_title != config.igdb_title
            or request.steam_app_id != config.steam_app_id
            or request.steam_expected_title != config.steam_title
        ):
            raise ResearchCostUnavailable()
        return request.research_object_revision, request.model_dump_json()
    if not legacy and (
        config.mode != "metadata_selected" or family not in config.families
    ):
        raise ResearchCostUnavailable()
    if family == "igdb" and type(request) is SelectedIgdbResearchReportRequest:
        if request.igdb_id != config.igdb_id or request.selected_title != (
            "Hades" if legacy else config.igdb_title
        ):
            raise ResearchCostUnavailable()
        return request.research_object_revision, request.model_dump_json()
    if legacy:
        raise ResearchCostUnavailable()
    if family == "wikidata" and type(request) is SelectedWikidataResearchReportRequest:
        if (
            request.wikidata_qid != config.wikidata_qid
            or request.selected_title != config.wikidata_title
            or request.requested_language != config.language
        ):
            raise ResearchCostUnavailable()
        return request.selection_revision, request.model_dump_json()
    if (
        family == "combined"
        and type(request) is SelectedIgdbWikidataResearchReportRequest
    ):
        if (
            request.igdb_member.provider_record_id != config.igdb_id
            or request.igdb_member.selected_record_title != config.igdb_title
            or request.wikidata_member.provider_record_id != config.wikidata_qid
            or request.wikidata_member.selected_record_title != config.wikidata_title
            or request.selected_title not in (config.igdb_title, config.wikidata_title)
            or request.requested_language != config.language
        ):
            raise ResearchCostUnavailable()
        return request.selection_revision, request.model_dump_json()
    raise ResearchCostUnavailable()
