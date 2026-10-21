"""Real application/dispatcher shutdown with synthetic storage and no providers."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from threading import Event
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI

from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_product_job_worker import BffProductJobWorker
from game_market_intel.api.bff_report_app import create_report_bff_app
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.product_job_claim import ProductJobClaim

if TYPE_CHECKING:
    import test_bff_direct_research_api as direct_fixture
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_runtime import SyntheticModel, SyntheticSources
    from test_bff_product_job_worker import setup
    from test_bff_report_history_api import ORIGIN, SAME_ORIGIN
    from test_bff_report_history_api import key as key
else:
    from tests.integration import test_bff_direct_research_api as direct_fixture
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import ORIGIN, SAME_ORIGIN
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
    )
    from tests.unit.test_bff_product_job_worker import setup


def test_shutdown_refuses_http_before_claim_drain_and_closes_workers_before_resources(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def run() -> None:
        memory = direct_fixture.DirectMemory()
        provider = ProtocolTransport(key, memory)
        sources, model = SyntheticSources(), SyntheticModel()
        worker, store, jobs, requests, operation, claim, _start = setup()
        pending = [claim]
        started, quiescing, release_claim = (
            asyncio.Event(),
            asyncio.Event(),
            asyncio.Event(),
        )
        ready, stop = asyncio.Event(), asyncio.Event()
        drained = Event()

        def take(_worker: UUID) -> ProductJobClaim | None:
            return pending.pop(0) if pending else None

        store.claim.side_effect = take
        original_quiesce = worker.quiesce

        async def quiesce() -> None:
            quiescing.set()
            await release_claim.wait()
            await original_quiesce()

        monkeypatch.setattr(worker, "quiesce", quiesce)

        async def execute(
            _claim: ProductJobClaim, _product: ProductStart, cancelled: Event
        ) -> None:
            started.set()

            def work() -> None:
                assert cancelled.wait(3), "Shutdown must signal the owned operation."
                assert "engines.close" not in memory.lifecycle
                assert "research.close" not in memory.lifecycle
                memory.lifecycle.append("worker.drained")
                drained.set()

            await await_worker(work, on_cancel=cancelled.set)

        def finish(_context: ProductExecutionContext) -> None:
            raise AssertionError("Shutdown must preserve the recoverable journal.")

        operation.side_effect = execute
        requests.close_unfinished.side_effect = finish

        @asynccontextmanager
        async def factory(
            direct: BffDirectResearchRuntime,
        ) -> AsyncIterator[BffProductJobWorker]:
            assert direct is memory.direct
            worker.start()
            try:
                yield worker
            finally:
                await worker.aclose()
                memory.lifecycle.append("worker.closed")

        def configured(*args: Any, **kwargs: Any) -> FastAPI:
            return create_report_bff_app(
                *args, **kwargs, product_worker_factory=factory
            )

        monkeypatch.setattr(direct_fixture, "create_report_bff_app", configured)
        app = memory.direct_app(provider, sources, model)

        async def serve() -> None:
            async with app.router.lifespan_context(app):
                ready.set()
                await stop.wait()

        serving = asyncio.create_task(serve())
        try:
            async with asyncio.timeout(4):
                await ready.wait()
                await started.wait()
                stop.set()
                await quiescing.wait()
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app), base_url=ORIGIN
                ) as client:
                    response = await client.get("/api/v1/reports", headers=SAME_ORIGIN)
                    assert response.status_code == 503
                assert not drained.is_set()
                assert "engines.close" not in memory.lifecycle
                release_claim.set()
                await serving
        finally:
            stop.set()
            release_claim.set()
            await asyncio.wait_for(serving, timeout=4)
        order = memory.lifecycle
        assert order.index("worker.drained") < order.index("worker.closed")
        assert "journal.closed" not in order
        assert order.index("worker.closed") < order.index("research.close")
        assert order.index("research.close") < order.index("engines.close")
        jobs.start_report.assert_called_once()
        operation.assert_awaited_once()
        # A drained deployment does not fail the finite lease/checkpoint; the
        # database recovery path classifies it after the owner stops renewing.
        requests.close_unfinished.assert_not_called()
        store.reject_unstarted.assert_not_called()
        assert not sources.calls and not model.calls and not memory.publications

    asyncio.run(run())
