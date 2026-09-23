"""Critic execution inside the existing business-session and paid-operation scope."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Any

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.igdb_opencritic_report import opencritic_run_data
from game_market_intel.config import AppSettings
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.regeneration_descriptors import (
    IgdbOpenCriticDescriptor,
)
from game_market_intel.services.selected_igdb_opencritic_report import (
    SelectedIgdbOpenCriticReportService,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)

if TYPE_CHECKING:
    from game_market_intel.api.bff_direct_research_runtime import (
        BffDirectResearchRuntime,
    )


async def run_opencritic(
    runtime: BffDirectResearchRuntime,
    request: SelectedIgdbResearchReportRequest,
    settings: AppSettings,
) -> tuple[dict[str, Any], IgdbOpenCriticDescriptor]:
    gate, execution, admission = (
        runtime.controlled_research,
        runtime._execution,
        runtime._cost_admission,
    )
    source, igdb = runtime._opencritic, runtime._opencritic_igdb
    if (
        gate is None
        or execution is None
        or admission is None
        or source is None
        or igdb is None
        or gate.config.opencritic is None
    ):
        raise ResearchCostUnavailable()

    async def authorize() -> None:
        gate.check_selection(execution, "igdb_opencritic_critic_evidence", request)
        await await_worker(partial(admission.authorize_source, execution.owner))
        gate.check(execution, execution.owner)

    await authorize()
    service = SelectedIgdbOpenCriticReportService(
        igdb,
        source.for_execution(authorize),
        settings,
        binding=gate.config.opencritic.binding,
        openai_client=runtime._client,
        executor=runtime._executor,
    )
    result = await service.run(request)
    return opencritic_run_data(request, result)
