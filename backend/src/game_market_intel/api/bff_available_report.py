"""One protected entry selects existing report families on the server."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from game_market_intel.api.bff_direct_research_models import DirectFamily
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.joint_access import SteamAccessDecision
from game_market_intel.research_reports.joint_selection import (
    SelectedNeutralResearchRequest,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services.joint_steam_supplement import JointSupplementAction
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    SelectedIgdbWikidataResearchReportError,
    SelectedIgdbWikidataResearchReportRequest,
    _expected_match_id,
)
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchReportRequest,
)

type AvailableSelection = (
    SelectedIgdbResearchReportRequest
    | SelectedNeutralResearchRequest
    | SelectedWikidataResearchReportRequest
    | SelectedIgdbWikidataResearchReportRequest
)


class AvailableReportRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, hide_input_in_errors=True
    )
    selection: AvailableSelection
    steam_access_decision: SteamAccessDecision | None = None
    steam_supplement: JointSupplementAction | None = None
    report_language: ReportLanguage | None = None


def available_report_target(
    request: AvailableReportRequest,
    configuration: ControlledResearchConfiguration | None,
) -> tuple[DirectFamily, AvailableSelection]:
    selected = request.selection
    mode = configuration.mode if configuration is not None else None
    # Resolution is deterministic and does not itself grant source permission.
    # The ordinary configured selection, owner, cost and time gates still run.
    if type(selected) is SelectedNeutralResearchRequest:
        return "joint_game_evidence", selected
    if type(selected) is SelectedIgdbWikidataResearchReportRequest:
        if mode in (
            "itad_price_selected",
            "opencritic_selected",
            "igdb_only",
            "joint_selected",
        ):
            if (
                selected.selected_match_id != _expected_match_id(selected)
                or selected.selected_title != selected.igdb_member.selected_record_title
                or configuration is None
                or selected.requested_language != configuration.language
            ):
                raise SelectedIgdbWikidataResearchReportError(
                    "source_identity_mismatch",
                    "Resolve and select the game again before generating a report.",
                    409,
                )
            selected = SelectedIgdbResearchReportRequest(
                igdb_id=selected.igdb_member.provider_record_id,
                selected_title=selected.igdb_member.selected_record_title,
                research_object_revision=selected.selection_revision,
            )
        else:
            return "combined", selected
    if type(selected) is SelectedIgdbResearchReportRequest:
        if mode in {"joint_selected", "joint_trial"}:
            return "joint_game_evidence", selected
        if mode == "opencritic_selected":
            return "igdb_opencritic_critic_evidence", selected
        return (
            "igdb_itad_price_snapshot" if mode == "itad_price_selected" else "igdb",
            selected,
        )
    return "wikidata", selected
