"""Compose C with the existing product, source and model owners after admission.

This is not a schema validator or feature enrollment. The application calls it
only for a separately admitted news-product capability; predecessor profiles
cannot obtain that capability from configuration.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.api.bff_commercial_runtime import build_commercial_phase
from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.research_reports.model_queue import ModelQueue
from game_market_intel.services.official_web_accounting_handoff import (
    OwnedOfficialWebAccounting,
)
from game_market_intel.services.official_web_runtime_receipts import (
    BoundedOfficialWebReceipts,
)
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_event_accounting_wait import (
    OwnedEventAccountingWait,
)
from game_market_intel.services.owned_news_phase import OwnedNewsPhase
from game_market_intel.services.owned_official_site import OwnedOfficialSite, observe
from game_market_intel.services.owned_official_web_phase import OwnedOfficialWebPhase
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
    commercial_enabled: bool = False,
    official_web_enabled: bool = False,
    accounting_wait_enabled: bool = False,
    interrupted_event_review: bool = False,
    request_site_refresh: bool = False,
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
    keys, web_transport = config.joint_key_source, factories.official_web_transport
    if official_web_enabled and (
        not commercial_enabled
        or keys is None
        or factories.joint_synthetic != (web_transport is not None)
    ):
        raise RuntimeError("Official-web application resources are unavailable.")
    if accounting_wait_enabled and (
        not official_web_enabled or config.official_web_log_account_sha256 is None
    ):
        raise RuntimeError("Web accounting wait resources are unavailable.")
    executor = BffWorkerExecutor()
    commercial = (
        build_commercial_phase(config, factories, factory, executor, gate)
        if commercial_enabled
        else None
    )
    models = NewsModelAdmission(
        factory, queue, clock=factories.utc_clock, on_change=on_change
    )
    web = None
    if official_web_enabled:
        assert keys is not None
        receipts = factories.official_web_receipts
        if receipts is None and config.official_web_log_account_sha256 is not None:
            receipts = BoundedOfficialWebReceipts(
                account_sha256=config.official_web_log_account_sha256,
                api_key=keys.official_web,
                transport=web_transport,
                clock=factories.monotonic_clock,
                utc_clock=factories.utc_clock,
            )
        web = OwnedOfficialWebPhase(
            factory,
            executor,
            gate,
            api_key=keys.official_web,
            transport=web_transport() if web_transport is not None else None,
            accounting=(
                OwnedOfficialWebAccounting(
                    factory,
                    executor,
                    receipts,
                    clock=factories.utc_clock,
                )
                if receipts is not None
                else None
            ),
            clock=factories.utc_clock,
        )
    news = OwnedNewsPhase(
        factory,
        executor,
        gate,
        models,
        transport=transport() if transport is not None else None,
        clock=factories.utc_clock,
        web=web,
        accounting_wait=(
            OwnedEventAccountingWait(factory, executor, clock=factories.utc_clock)
            if accounting_wait_enabled
            else None
        ),
    )
    observer = (
        factories.official_site_observer if factories.joint_synthetic else observe
    )
    origin = (
        OwnedOfficialSite(factory, executor, gate, factories.utc_clock, observer)
        if request_site_refresh and official_web_enabled and observer is not None
        else None
    )
    sources = OwnedProductSourcePhases(
        jobs.phases,
        competition,
        news,
        executor,
        commercial=commercial,
        interrupted_event_review=interrupted_event_review,
        refresh_site=origin.run if origin is not None else None,
    )
    return OwnedProductReportPhases(
        jobs.phases, sources, competition, completion, executor
    )
