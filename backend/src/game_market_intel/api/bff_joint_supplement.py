"""C17 control work before the existing generation/cost boundary."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.services.joint_steam_supplement import (
    JointSupplementAction,
    JointSupplementCancelled,
    JointSupplementPairing,
    PreparedSteamSupplement,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)

if TYPE_CHECKING:
    from game_market_intel.api.bff_direct_research_runtime import (
        BffDirectResearchRuntime,
    )


async def prepare_supplement(
    runtime: BffDirectResearchRuntime,
    owner: UUID,
    selection: SelectedIgdbResearchReportRequest,
    action: JointSupplementAction,
) -> JointSupplementPairing | JointSupplementCancelled | PreparedSteamSupplement:
    trial = runtime._trial
    if trial is not None:
        if trial.configuration.version != "private-research-v2":
            raise ResearchCostUnavailable()
        child = await trial.direct(owner, selection)
        try:
            return await prepare_supplement(child, owner, selection, action)
        finally:
            # Preserve both the shared pairing and frozen domain exceptions.
            await child.aclose(clear_supplements=False)
    gate, joint = runtime.controlled_research, runtime._joint
    if (
        joint is None
        or joint.supplements is None
        or gate is None
        or gate.config.mode != "joint_selected"
    ):
        raise ResearchCostUnavailable()
    gate.select(owner, "joint_game_evidence", selection)
    identity = await joint.identity(owner)
    if identity.selection != selection:
        raise JointStop("identity_conflict")
    scope = joint.configuration.scope
    previous = action.previous_report_id
    if previous is not None:
        detail = await await_worker(
            partial(runtime.history.reports.read, owner, previous)
        )
        if (
            detail.report.report_family != "joint_game_evidence"
            or detail.report.research_object_id
            != scope.research_object.research_object_id
        ):
            raise JointStop("identity_conflict")
    return await await_worker(partial(joint.supplements.act, scope, action))
