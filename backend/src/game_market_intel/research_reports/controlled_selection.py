"""Project an existing validated selection into a server-owned execution binding."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

if TYPE_CHECKING:
    from game_market_intel.research_reports.controlled_research import (
        ControlledResearchConfiguration,
    )


def controlled_selection(
    config: ControlledResearchConfiguration, family: str, request: object
) -> tuple[int, str]:
    from game_market_intel.services.selected_igdb_research_report import (
        SelectedIgdbResearchReportRequest,
    )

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
    raise ResearchCostUnavailable()
