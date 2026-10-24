"""Compose C with the existing product, source and model owners after admission.

This is not a schema validator or feature enrollment. The application calls it
only for a separately admitted news-product capability; predecessor profiles
cannot obtain that capability from configuration.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.research_reports.model_queue import ModelQueue
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_news_phase import OwnedNewsPhase
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.owned_product_report_phases import (
    OwnedProductReportPhases,
)
from game_market_intel.services.owned_product_source_phases import (
    OwnedProductSourcePhases,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.storage.postgresql.news_model_admission import NewsModelAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from game_market_intel.api.bff_application_config import BffApplicationConfiguration
    from game_market_intel.api.bff_application_resources import BffApplicationFactories


def build_news_report_phases(
    config: BffApplicationConfiguration,
    factories: BffApplicationFactories,
    factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
    jobs: OwnedProductJobService | None,
    completion: OwnedProductCompletionService,
    competition: OwnedCompetitionProduct | None,
    queue: ModelQueue | None,
    gate: SourceAcquisitionGate,
    *,
    on_change: Callable[[], None],
) -> OwnedProductReportPhases | None:
    controlled = config.controlled_research
    if (
        controlled is None
        or controlled.mode != "joint_trial"
        or not config.product_queue_enabled
    ):
        return None
    transport = factories.news_transport
    if (
        jobs is None
        or competition is None
        or queue is None
        or not gate.scheduled
        or factories.joint_synthetic != (transport is not None)
    ):
        raise RuntimeError("News application resources are unavailable.")
    executor = BffWorkerExecutor()
    models = NewsModelAdmission(
        factory, queue, clock=factories.utc_clock, on_change=on_change
    )
    news = OwnedNewsPhase(
        factory,
        executor,
        gate,
        models,
        transport=transport() if transport is not None else None,
        clock=factories.utc_clock,
    )
    sources = OwnedProductSourcePhases(jobs.phases, competition, news, executor)
    return OwnedProductReportPhases(
        jobs.phases, sources, competition, completion, executor
    )
