"""Compose B owners once per application; defer credentials and all external IO."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.research_reports.model_execution import ModelExecutionFactory
from game_market_intel.research_reports.model_queue import ModelQueue
from game_market_intel.services.owned_competition_collection import (
    OwnedCompetitionCollection,
)
from game_market_intel.services.owned_competition_models import OwnedCompetitionModels
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_strategy import StrategyUnitOfWork
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competition_profile_source import (
    CompetitiveProfileSource,
    ReviewedProfiles,
)

if TYPE_CHECKING:
    from game_market_intel.api.bff_application_config import BffApplicationConfiguration
    from game_market_intel.api.bff_application_resources import BffApplicationFactories


def build_competition_product(
    config: BffApplicationConfiguration,
    factories: BffApplicationFactories,
    factory: Callable[[UUID], StrategyUnitOfWork],
    execution_factory: ModelExecutionFactory | None,
    queue: ModelQueue | None,
    source_gate: SourceAcquisitionGate,
    reviewed: ReviewedProfiles | None = None,
) -> OwnedCompetitionProduct | None:
    controlled = config.controlled_research
    if controlled is None or controlled.mode != "joint_trial":
        return None
    keys, transport = config.joint_key_source, factories.joint_transport
    if (
        keys is None
        or execution_factory is None
        or queue is None
        or not source_gate.scheduled
        or factories.joint_synthetic != (transport is not None)
    ):
        raise RuntimeError("Competition application resources are unavailable.")
    executor = BffWorkerExecutor()
    # The profile owner must survive every request so uncertain token cleanup
    # remains latched. Constructing these owners neither reads keys nor calls IO.
    profiles = CompetitiveProfileSource(
        keys.igdb,
        reviewed=reviewed,
        transport=transport("igdb") if transport is not None else None,
        utc_clock=factories.utc_clock,
        clock=factories.monotonic_clock,
    )
    history = CompetitiveHistorySource(
        keys.itad,
        transport=transport("itad") if transport is not None else None,
        utc_clock=factories.utc_clock,
        clock=factories.monotonic_clock,
    )
    collection = OwnedCompetitionCollection(
        factory,
        executor,
        source_gate,
        profiles=profiles,
        history=history,
        clock=factories.utc_clock,
    )
    models = OwnedCompetitionModels(factory, executor, queue, clock=factories.utc_clock)
    return OwnedCompetitionProduct(
        factory,
        executor,
        collection,
        models,
        execution_factory,
        clock=factories.utc_clock,
    )
