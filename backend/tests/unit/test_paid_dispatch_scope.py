"""Disconnect preservation stays request-local and distinct from task cancellation."""

from __future__ import annotations

import asyncio
from threading import Event
from types import SimpleNamespace
from typing import Any, cast

import pytest
from starlette.responses import Response

from game_market_intel.api import bff_http_common, bff_report_translation, bff_strategy
from game_market_intel.research_reports.model_dispatch_scope import (
    begin_dispatch_scope,
    end_dispatch_scope,
    mark_model_dispatched,
)


@pytest.mark.parametrize("surface", ["translation", "strategy"])
@pytest.mark.parametrize("case", ["paid", "before_dispatch", "explicit_cancel"])
def test_owned_worker_network_loss_does_not_cancel_paid_result(
    monkeypatch: pytest.MonkeyPatch, surface: str, case: str
) -> None:
    async def run() -> None:
        loop = asyncio.get_running_loop()
        started, observed, release = asyncio.Event(), asyncio.Event(), Event()
        cancellation: list[bool] = []

        def worker(*args: Any, product_request_id: object = None) -> Response:
            assert product_request_id is None
            cancelled = args[5 if surface == "translation" else 4]
            if case != "before_dispatch":
                mark_model_dispatched()
            loop.call_soon_threadsafe(started.set)
            assert release.wait(10)
            cancellation.append(cancelled.is_set())
            return Response(status_code=200)

        class Disconnected:
            scope: dict[str, list[tuple[bytes, bytes]]] = {"headers": []}

            async def is_disconnected(self) -> bool:
                await started.wait()
                observed.set()
                return case != "explicit_cancel"

        async def bounded_body(*args: Any, **kwargs: Any) -> dict[str, str]:
            return {}

        monkeypatch.setattr(bff_report_translation, "_translation", worker)
        monkeypatch.setattr(bff_strategy, "_strategy", worker)
        monkeypatch.setattr(bff_http_common, "bounded_body", bounded_body)
        request = cast(Any, Disconnected())
        runtime = cast(Any, SimpleNamespace(products=None))
        if surface == "translation":
            call = bff_report_translation.translation_request(
                request,
                runtime,
                cast(Any, None),
                "report-test",
                execute=True,
                prior_attempt=None,
            )
        else:
            call = bff_strategy.strategy_request(
                request,
                runtime,
                cast(Any, None),
                "report-test",
                None,
                execute=False,
            )
        task = asyncio.create_task(call)
        try:
            await asyncio.wait_for(observed.wait(), 5)
            if case == "explicit_cancel":
                task.cancel()
            await asyncio.sleep(0)
            assert not task.done()
        finally:
            release.set()
        if case == "explicit_cancel":
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            assert (await task).status_code == 200
        assert cancellation == [case != "paid"]

    asyncio.run(run())


def test_concurrent_dispatch_scopes_do_not_transfer_authority() -> None:
    async def run() -> None:
        a_ready, b_ready = asyncio.Event(), asyncio.Event()

        async def owner_a() -> None:
            dispatched, token = begin_dispatch_scope()
            try:
                mark_model_dispatched()
                a_ready.set()
                await b_ready.wait()
                assert dispatched.is_set()
            finally:
                end_dispatch_scope(token)

        async def owner_b() -> None:
            await a_ready.wait()
            dispatched, token = begin_dispatch_scope()
            try:
                assert not dispatched.is_set()
                b_ready.set()
            finally:
                end_dispatch_scope(token)

        await asyncio.gather(owner_a(), owner_b())
        mark_model_dispatched()  # A call outside an owned request grants nothing.
        fresh, token = begin_dispatch_scope()
        try:
            assert not fresh.is_set()
        finally:
            end_dispatch_scope(token)

    asyncio.run(run())
