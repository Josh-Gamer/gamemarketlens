"""Compose the library price update with the existing ITAD key and durable scheduler."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.services.owned_price_refresh import OwnedPriceRefresh
from game_market_intel.services.owned_strategy import OwnedStrategyService
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.itad_history import ItadHistorySource
from game_market_intel.sources.itad_history_contract import HistoryRequest
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from game_market_intel.api.bff_application_config import BffApplicationConfiguration
    from game_market_intel.api.bff_application_resources import BffApplicationFactories


def build_price_refresh(
    config: BffApplicationConfiguration,
    factories: BffApplicationFactories,
    factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
    strategy: OwnedStrategyService,
    gate: SourceAcquisitionGate,
    changed: Callable[[], None],
    *,
    library_enabled: bool,
) -> OwnedPriceRefresh | None:
    controlled = config.controlled_research
    if controlled is None or controlled.mode != "joint_trial":
        return None
    keys, transport = config.joint_key_source, factories.joint_transport
    if (
        keys is None
        or not gate.scheduled
        or factories.joint_synthetic != (transport is not None)
    ):
        raise RuntimeError("Library price update resources unavailable.")

    def source(claim: Callable[[HistoryRequest], Awaitable[None]]) -> ItadHistorySource:
        return ItadHistorySource(
            keys.itad(),
            before_dispatch=claim,
            transport=transport("itad") if transport is not None else None,
            utc_clock=factories.utc_clock,
            clock=factories.monotonic_clock,
        )

    return OwnedPriceRefresh(
        factory,
        strategy,
        gate,
        BffWorkerExecutor(),
        source,
        loop=asyncio.get_running_loop(),
        clock=factories.utc_clock,
        expiry_changed=changed,
        library_enabled=library_enabled,
    )
