"""SC49 wait composition and drain order; no provider or database IO."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from itertools import product
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from game_market_intel.api import bff_application_resources as application
from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_joint_config import JointKeySource
from game_market_intel.api.bff_product_job_worker import BffProductJobWorker
from game_market_intel.api.bff_report_continuation_runtime import (
    BffReportContinuationRuntime,
)
from game_market_intel.services.official_web_wait_background import (
    OfficialWebWaitBackground,
)

if TYPE_CHECKING:
    from test_bff_application_resources import ResourceProbe
    from test_bff_competition_runtime import configuration
    from test_strategy_core import NOW
else:
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_bff_competition_runtime import configuration
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize(
    "admitted,configured,enabled,fault",
    [(*case, "") for case in product((False, True), repeat=3)]
    + [(True, True, True, "quiesce"), (True, True, True, "lookup-close")],
)
def test_same_database_gated_lookup_lifecycle_and_thread_notification(
    admitted: bool,
    configured: bool,
    enabled: bool,
    fault: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = ResourceProbe(monkeypatch)
    config = replace(
        configuration(enabled),
        product_queue_enabled=True,
        official_web_log_account_sha256="4" * 64 if configured else None,
    )
    capabilities = {
        "strategy",
        "trial",
        "model_execution",
        "model_queue",
        "daily_product",
        "source_schedule",
        "competition_product",
        "automatic_research",
        "product_queue",
        "news_product",
        "commercial_product",
        "official_web_product",
    }
    if admitted:
        capabilities.add("official_web_accounting_wait")
    monkeypatch.setattr(application, "application_capabilities", lambda _: capabilities)
    keys = Mock(side_effect=AssertionError("Startup read a private key."))
    monkeypatch.setattr(JointKeySource, "_read", keys)
    transport = Mock(
        return_value=httpx.MockTransport(
            lambda _: pytest.fail("Startup sent a source request.")
        )
    )
    factories = replace(
        probe.factories(),
        joint_synthetic=True,
        joint_transport=lambda _: transport(),
        news_transport=transport,
        gamalytic_transport=transport,
        official_web_transport=transport,
        utc_clock=lambda: NOW,
    )
    owner = application.BffApplicationResources(config, factories)
    events: list[str] = []
    monkeypatch.setattr(
        BffProductJobWorker, "start", lambda _: events.append("product-start")
    )
    monkeypatch.setattr(
        OfficialWebWaitBackground, "start", lambda _: events.append("lookup-start")
    )
    changed = Mock()
    monkeypatch.setattr(BffProductJobWorker, "changed", changed)

    async def close_product() -> None:
        events.append("product-close")

    async def quiesce() -> None:
        events.append("quiesce")
        if fault == "quiesce":
            raise RuntimeError("synthetic quiesce failure")

    async def close_lookup() -> None:
        events.append("lookup-close")
        if fault == "lookup-close":
            raise RuntimeError("synthetic lookup close failure")

    monkeypatch.setattr(BffProductJobWorker, "quiesce", AsyncMock(side_effect=quiesce))
    monkeypatch.setattr(
        BffProductJobWorker, "aclose", AsyncMock(side_effect=close_product)
    )
    monkeypatch.setattr(
        OfficialWebWaitBackground, "aclose", AsyncMock(side_effect=close_lookup)
    )

    async def run() -> None:
        async with owner.history() as history:
            products = history.products
            assert products is not None
            assert (owner._web_wait_store is not None) == (admitted and configured)
            phases = products.report_phases
            if not enabled:
                assert phases is None
                return
            assert phases is not None
            waiting = phases._sources._news._accounting_wait
            assert (waiting is not None) == (admitted and configured)
            if waiting is not None:
                assert waiting._factory is products.requests._factory
                assert waiting._executor is phases._sources._news._executor
            direct = Mock(spec=BffDirectResearchRuntime)
            direct.history, direct._trial = history, Mock()
            owner._direct = direct
            owner._continuation = Mock(spec=BffReportContinuationRuntime)

            async def use_worker() -> None:
                async with owner.product_worker(direct):
                    if owner._web_wait_store is not None:
                        notify = owner._web_wait_store._changed
                        assert notify is not None
                        await asyncio.to_thread(notify)
                        await asyncio.sleep(0)
                        changed.assert_called_once()

            if fault:
                with pytest.raises(RuntimeError, match="synthetic"):
                    await use_worker()
            else:
                await use_worker()
            assert owner._queue_worker is None
            owner._direct = owner._continuation = None
            assert events == (
                [
                    "product-start",
                    "lookup-start",
                    "quiesce",
                    "lookup-close",
                    "product-close",
                ]
                if admitted and configured
                else ["product-start", "product-close"]
            )
            keys.assert_not_called()
            assert "acquire:model" not in probe.events
        assert owner._web_wait_store is None
        assert probe.events[-3:] == ["close:db2", "close:db1", "close:db0"]

    asyncio.run(run())
