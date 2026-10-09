"""Trial runtime composition inside the existing application's owned lifespan."""

import asyncio
import copy
from dataclasses import fields

from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.api.bff_research_admission import BffResearchAdmission
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable


def build_trial_direct_runtime(
    trial: BffTrialResearch, controlled: ControlledResearchAdmission
) -> BffDirectResearchRuntime:
    if (
        controlled.config.mode != "joint_trial"
        or controlled.config.trial != trial.configuration
    ):
        raise ResearchCostUnavailable()
    values = {
        "history": trial.history,
        "identity": None,
        "_joint": None,
        "_trial": trial,
        "_cost_operation": None,
        "continuations": None,
        "admission": BffResearchAdmission(
            trial.monotonic,
            scheduled=trial.cost.scheduled,
            source_scheduled=trial.source_gate.scheduled,
        ),
        "controlled_research": controlled,
        "_observation": trial.observation,
        "_settings": copy.deepcopy(trial.settings),
        "_client": trial.client,
        "_execution": None,
        "_cost_admission": trial.cost,
        "_igdb": None,
        "_itad_igdb": None,
        "_itad": None,
        "_opencritic": None,
        "_opencritic_igdb": None,
        "_wikidata": None,
        "_steam": None,
        "_reviews": None,
        "_igdb_providers": None,
        "_wikidata_providers": None,
        "_combined_providers": None,
        "_steam_providers": None,
        "_feedback_providers": None,
        "_executor": BffWorkerExecutor(),
        "_loop": asyncio.get_running_loop(),
        "_closed": False,
    }
    if set(values) != {field.name for field in fields(BffDirectResearchRuntime)}:
        raise ResearchCostUnavailable()
    runtime = object.__new__(BffDirectResearchRuntime)
    for name, value in values.items():
        object.__setattr__(runtime, name, value)
    runtime.require_available()
    return runtime
