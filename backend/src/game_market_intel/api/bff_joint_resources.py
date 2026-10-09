"""Joint-only resource composition without constructing excluded source clients."""

from __future__ import annotations

import asyncio
import copy
from collections.abc import Callable
from dataclasses import fields
from datetime import datetime

from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.api.bff_joint_runtime import BffJointResearch
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_research_admission import BffResearchAdmission
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.config import AppSettings
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
)
from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.services.joint_steam_supplement import (
    JointSteamSupplementRegistry,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.storage.postgresql.joint_sources import JointSourceAdmission
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission


def build_joint_direct_runtime(
    history: BffReportHistoryRuntime,
    *,
    settings: AppSettings,
    controlled: ControlledResearchAdmission,
    cost: ResearchCostAdmission,
    sources: JointSourceAdmission,
    resources: JointCollectorResources,
    client: OpenAIClient,
    utc_clock: Callable[[], datetime],
    monotonic_clock: Callable[[], float],
    observation: BffResearchObservation | None,
    supplements: JointSteamSupplementRegistry | None = None,
    source_gate: SourceAcquisitionGate | None = None,
) -> BffDirectResearchRuntime:
    history.require_available()
    config = controlled.config
    if (
        config.mode != "joint_selected"
        or config.joint is None
        or settings.research_report_openai_model != LUNA_MODEL
        or settings.research_report_provider != "openai"
    ):
        raise ResearchCostUnavailable()
    executor = BffWorkerExecutor()
    joint = BffJointResearch(
        config.joint,
        sources,
        JointGameEvidenceService(
            sources,
            resources,
            clock=utc_clock,
            executor=executor,
            one_root=config.joint.one_root,
            auxiliary_conflicts=bool(
                config.joint.trial_window and config.joint.trial_window.private_access
            ),
            source_stop=observation.joint_source_stop if observation else None,
            source_failure=observation.joint_source_failure if observation else None,
            source_gate=source_gate,
        ),
        None
        if config.joint.one_root is not None
        or (
            config.joint.trial_window is not None
            and not config.joint.trial_window.private_access
        )
        else supplements or JointSteamSupplementRegistry(utc_clock, monotonic_clock),
    )
    # Legacy source slots are inactive; the closed joint mode rejects those
    # families before any collector call. No placeholder transport performs IO.
    values = {
        "history": history,
        "identity": None,
        "_joint": joint,
        "_trial": None,
        "_cost_operation": None,
        "continuations": None,
        "admission": BffResearchAdmission(
            monotonic_clock,
            scheduled=cost.scheduled,
            source_scheduled=source_gate is not None and source_gate.scheduled,
        ),
        "controlled_research": controlled,
        "_observation": observation,
        "_settings": copy.deepcopy(settings),
        "_client": client,
        "_execution": None,
        "_cost_admission": cost,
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
        "_executor": executor,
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
