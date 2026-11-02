"""Compose the admitted commercial phase without reading keys or doing IO."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.services.owned_commercial_phase import OwnedCommercialPhase
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from game_market_intel.api.bff_application_config import BffApplicationConfiguration
    from game_market_intel.api.bff_application_resources import BffApplicationFactories


def build_commercial_phase(
    config: BffApplicationConfiguration,
    factories: BffApplicationFactories,
    factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
    executor: ResearchReportSyncExecutor,
    gate: SourceAcquisitionGate,
) -> OwnedCommercialPhase:
    keys, transport = config.joint_key_source, factories.gamalytic_transport
    if (
        keys is None
        or not gate.scheduled
        or factories.joint_synthetic != (transport is not None)
    ):
        raise RuntimeError("Commercial application resources are unavailable.")
    return OwnedCommercialPhase(
        factory,
        executor,
        gate,
        api_key=keys.gamalytic,
        transport=transport() if transport is not None else None,
        clock=factories.utc_clock,
    )
