"""Bounded product ownership, replay and status with explicit offline service seams."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from functools import partial
from threading import Event, Lock
from typing import TYPE_CHECKING, Literal, cast
from unittest.mock import MagicMock, patch

import pytest
from pydantic import BaseModel
from starlette.responses import Response

from game_market_intel.api import bff_direct_research_http, bff_research_http_common
from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_product_runtime import (
    BffProductRuntime,
    product_request_context,
    product_status,
    product_status_response,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    current_product_execution,
)
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.owned_product_request import (
    OwnedProductRequestService,
    ProductStart,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    from test_daily_product_usage import NOW, OWNER, attempt, successful
else:
    from tests.unit.test_daily_product_usage import NOW, OWNER, attempt, successful


def runtime(
    replayed: bool = False,
) -> tuple[BffProductRuntime, MagicMock, ProductStart]:
    start = ProductStart(attempt(), replayed, None)
    requests = MagicMock(spec=OwnedProductRequestService)
    requests.begin.return_value = start
    requests.close_unfinished.return_value = start.attempt.fail_after_fencing(NOW)
    return (
        BffProductRuntime(requests, MagicMock(spec=OwnedProductCompletionService)),
        requests,
        start,
    )


@pytest.mark.parametrize("closed", [False, True])
def test_replay_is_read_only_and_never_reenters_execution(closed: bool) -> None:
    async def run() -> None:
        product, requests, start = runtime(True)
        if closed:
            requests.begin.return_value = ProductStart(
                successful(start.attempt), True, None
            )

        async def forbidden(_: ProductStart) -> Response:
            raise AssertionError("Replay dispatched work.")

        response = await product.execute(
            start.context, language="en", strategy_enabled=False, operation=forbidden
        )
        assert response.status_code == (200 if closed else 202)
        data = json.loads(bytes(response.body))["data"]
        assert data["state"] == ("completed" if closed else "running")
        requests.close_unfinished.assert_not_called()
        cast(MagicMock, product.completion).finish.assert_not_called()
        assert current_product_execution(OWNER) is None

    asyncio.run(run())


@pytest.mark.parametrize("failure", [False, True])
def test_one_request_scope_and_close_after_workers_exit(failure: bool) -> None:
    async def run() -> None:
        product, requests, start = runtime()
        events: list[str] = []
        closed = start.attempt.fail_after_fencing(NOW)

        def close(context: ProductExecutionContext) -> ProductAttempt:
            assert context == start.context
            assert events == ["worker_exited"]
            assert current_product_execution(OWNER) == start.context
            return closed

        requests.close_unfinished.side_effect = close

        async def execute(received: ProductStart) -> Response:
            assert received is start
            assert current_product_execution(OWNER) == start.context
            events.append("worker_exited")
            if failure:
                raise ValueError("synthetic phase failure")
            return Response("{}", media_type="application/json")

        if failure:
            with pytest.raises(ValueError, match="synthetic phase failure"):
                await product.execute(
                    start.context,
                    language="en",
                    strategy_enabled=False,
                    operation=execute,
                )
        else:
            response = await product.execute(
                start.context,
                language="en",
                strategy_enabled=False,
                operation=execute,
            )
            assert response.headers["X-GML-Product-State"] == "failed"
            assert response.headers["X-GML-Product-Request"] == str(
                start.attempt.attempt_id
            )
        requests.close_unfinished.assert_called_once()
        assert current_product_execution(OWNER) is None

    asyncio.run(run())


def test_unfenced_operation_cannot_be_reported_as_closed() -> None:
    async def run() -> None:
        product, requests, start = runtime()
        requests.close_unfinished.side_effect = PersistenceConflictError()

        async def execute(_: ProductStart) -> Response:
            return Response("{}")

        with pytest.raises(PersistenceConflictError):
            await product.execute(
                start.context, language=None, strategy_enabled=False, operation=execute
            )
        requests.begin.assert_called_once()
        requests.close_unfinished.assert_called_once()

    asyncio.run(run())


def test_private_payload_is_not_in_public_status_or_request_journal() -> None:
    class Request(BaseModel):
        title: str

    first = Request(title="synthetic private title")
    identity = attempt().attempt_id
    context = product_request_context(OWNER, identity, "available", first)
    changed = product_request_context(
        OWNER, identity, "available", Request(title="another synthetic title")
    )
    other_route = product_request_context(OWNER, identity, "regeneration", first)
    assert (
        len(
            {context.request_sha256, changed.request_sha256, other_route.request_sha256}
        )
        == 3
    )
    assert context == product_request_context(OWNER, identity, "available", first)
    data = product_status(attempt()).model_dump(mode="json")
    assert set(data) == {
        "request_id",
        "state",
        "report_id",
        "created_at",
        "closed_at",
        "stages",
    }
    assert "private" not in bytes(product_status_response(attempt()).body).decode()


def test_saved_original_and_unfinished_language_is_partial_not_completed() -> None:
    value = attempt()
    for stage in ("extraction", "synthesis"):
        value = value.dispatch(stage, NOW).settle(stage, 1, NOW)
    value = value.bind_original("report-000000000001", "a" * 64, NOW)
    value = value.fail_after_fencing(NOW + timedelta(seconds=1))
    status = product_status(value)
    assert status.state == "partial"
    assert status.report_id == "report-000000000001"
    assert [row.state for row in status.stages] == [
        "output_received",
        "output_received",
        "failed",
    ]


@pytest.mark.parametrize("closed", [False, True])
def test_settled_fees_alone_do_not_mark_content_as_complete(closed: bool) -> None:
    value = attempt(expanded=True)
    for row in value.stages:
        value = value.dispatch(row.stage, NOW).settle(row.stage, 1, NOW)
    value = value.bind_original("report-000000000001", "a" * 64, NOW)
    if closed:
        value = value.fail_after_fencing(NOW + timedelta(seconds=1))
    status = product_status(value)
    assert status.state == ("partial" if closed else "running")
    assert all(row.state == "output_received" for row in status.stages)
    verified = product_status(successful(attempt(expanded=True)))
    assert verified.state == "completed"
    assert all(row.state == "complete" for row in verified.stages)


@pytest.mark.parametrize("cancel_active", [False, True])
@pytest.mark.parametrize("whole_submission", [False, True])
def test_submission_slots_drain_workers_and_do_not_block_reads(
    cancel_active: bool,
    whole_submission: bool,
) -> None:
    async def run() -> None:
        product, _, _ = runtime()
        product = replace(product, jobs=MagicMock(spec=OwnedProductJobService))
        loop = asyncio.get_running_loop()
        started = asyncio.Event()
        release, lock = Event(), Lock()
        entered: list[int] = []
        active = peak = 0

        def operation(index: int) -> int:
            nonlocal active, peak
            with lock:
                entered.append(index)
                active += 1
                peak = max(peak, active)
                if active == 2:
                    loop.call_soon_threadsafe(started.set)
            try:
                assert release.wait(5), "Test worker was not released."
                if index == 3:
                    raise PersistenceConflictError()
                return index
            finally:
                with lock:
                    active -= 1

        tasks = [
            asyncio.create_task(
                product.submit(partial(product.admit, partial(operation, index)))
                if whole_submission
                else product.admit(partial(operation, index))
            )
            for index in range(6)
        ]
        try:
            await asyncio.wait_for(started.wait(), timeout=5)
            assert set(entered) == {0, 1}
            # An unrelated read still obtains a thread while submission slots fill.
            assert await asyncio.wait_for(await_worker(lambda: "read"), 5) == "read"
            tasks[5].cancel()
            with pytest.raises(asyncio.CancelledError):
                await tasks[5]
            if cancel_active:
                tasks[0].cancel()
                await asyncio.sleep(0)
                await asyncio.sleep(0)
                assert not tasks[0].done()
            assert set(entered) == {0, 1}
        finally:
            release.set()
            results = await asyncio.gather(*tasks, return_exceptions=True)
        assert peak == 2 and active == 0 and set(entered) == {0, 1, 2, 3, 4}
        assert isinstance(results[3], PersistenceConflictError)
        assert isinstance(results[5], asyncio.CancelledError)
        assert results[1] == 1 and results[2] == 2 and results[4] == 4
        if cancel_active:
            assert isinstance(results[0], asyncio.CancelledError)
        else:
            assert results[0] == 0
        assert await product.admit(lambda: "next") == "next"

    asyncio.run(run())


@pytest.mark.parametrize("phase", ["initial", "release"])
def test_submission_authentication_waits_before_taking_worker_threads(
    phase: Literal["initial", "release"],
) -> None:
    async def run() -> None:
        product, _, _ = runtime()
        jobs = MagicMock(spec=OwnedProductJobService)
        product = replace(product, jobs=jobs)
        direct, value = MagicMock(), MagicMock()
        direct.history.products = product
        loop = asyncio.get_running_loop()
        started, release, lock = asyncio.Event(), Event(), Lock()
        active = peak = calls = 0

        def authorize(*_args: object, **_kwargs: object) -> Response:
            nonlocal active, peak, calls
            with lock:
                active += 1
                calls += 1
                peak = max(peak, active)
                if active == 2:
                    loop.call_soon_threadsafe(started.set)
            try:
                assert release.wait(5), "Authentication test was not released."
                return Response(status_code=403)
            finally:
                with lock:
                    active -= 1

        module = (
            bff_direct_research_http if phase == "initial" else bff_research_http_common
        )
        with patch.object(module, "_authorization", authorize):
            tasks = [
                asyncio.create_task(
                    bff_direct_research_http._operation(
                        direct, value, "available", MagicMock()
                    )
                    if phase == "initial"
                    else bff_research_http_common.completion_authorization(
                        direct, value.metadata, MagicMock(), queued_submission=True
                    )
                )
                for _ in range(6)
            ]
            try:
                await asyncio.wait_for(started.wait(), timeout=5)
                assert calls == active == 2
                assert await asyncio.wait_for(await_worker(lambda: "read"), 5) == "read"
                assert calls == 2
            finally:
                release.set()
                results = await asyncio.gather(*tasks)
        assert calls == 6 and active == 0 and peak == 2
        assert all(
            isinstance(response, Response) and response.status_code == 403
            for response in results
        )
        jobs.accept_report_request.assert_not_called()

    asyncio.run(run())


def test_report_submission_finishes_all_phases_before_later_requests_enter() -> None:
    async def run() -> None:
        product, _, _ = runtime()
        product = replace(product, jobs=MagicMock(spec=OwnedProductJobService))
        direct = MagicMock()
        direct.history.products = product
        phases: list[tuple[int, str]] = []
        started, release = asyncio.Event(), asyncio.Event()
        entered = 0

        async def operation(
            _runtime: object,
            value: MagicMock,
            _kind: object,
            _request: object,
            *,
            control: bool,
        ) -> Response:
            nonlocal entered
            if control:
                return Response(status_code=204)
            index = value.index
            phases.append((index, "initial"))
            entered += 1
            if entered == 2:
                started.set()
            await release.wait()
            for phase in ("admit", "release"):
                await product.admit(lambda: None)
                phases.append((index, phase))
            return Response(status_code=202)

        with patch.object(bff_direct_research_http, "_submission_operation", operation):
            values = [MagicMock() for _ in range(6)]
            for index, value in enumerate(values):
                value.index = index

            async def submit(index: int) -> Response:
                return await bff_direct_research_http._operation(
                    direct, values[index], "available", MagicMock()
                )

            tasks = [asyncio.create_task(submit(index)) for index in range(6)]
            try:
                await asyncio.wait_for(started.wait(), 5)
                assert phases == [(0, "initial"), (1, "initial")]
                # Identity preparation is not delayed by queued submissions.
                control = await asyncio.wait_for(
                    bff_direct_research_http._operation(
                        direct, MagicMock(), "prepare_trial", MagicMock()
                    ),
                    5,
                )
                assert control.status_code == 204
            finally:
                release.set()
                responses = await asyncio.gather(*tasks)
        active: set[int] = set()
        for index, phase in phases:
            if phase == "initial":
                active.add(index)
                assert len(active) <= 2
            elif phase == "release":
                active.remove(index)
        assert not active
        for index in range(6):
            assert [phase for owner, phase in phases if owner == index] == [
                "initial",
                "admit",
                "release",
            ]
        assert all(row.status_code == 202 for row in responses)
        assert len(phases) == 18

    asyncio.run(run())


@pytest.mark.parametrize("expired", [False, True])
def test_submission_overload_is_explicit_and_never_starts_work(expired: bool) -> None:
    async def run() -> None:
        product, requests, _ = runtime()
        jobs = MagicMock(spec=OwnedProductJobService)
        product = replace(product, jobs=jobs)
        started, release = asyncio.Event(), asyncio.Event()
        entered: list[int] = []

        async def hold(index: int) -> Response:
            entered.append(index)
            if len(entered) == 2:
                started.set()
            await release.wait()
            return Response(status_code=202)

        from game_market_intel.api import bff_product_runtime as module

        with patch.object(module, "SUBMISSION_WAIT_SECONDS", 0.04 if expired else 8):
            # Exercise the actual finite bound; no completed task is discarded.
            count = 2 if expired else module.SUBMISSION_LIMIT
            tasks = [
                asyncio.create_task(product.submit_response(partial(hold, index)))
                for index in range(count)
            ]
            try:
                await asyncio.wait_for(started.wait(), 5)
                response = await product.submit_response(partial(hold, 100))
                assert response.status_code == 429
                assert json.loads(bytes(response.body)) == {
                    "data": {
                        "operation": "research_submission_busy",
                        "processed": False,
                    },
                    "warnings": [],
                    "errors": [{"code": "research_submission_busy"}],
                }
                assert "no-store" in response.headers["Cache-Control"]
                assert entered == [0, 1]
                assert not tasks[0].done() and not tasks[1].done()
                assert (
                    await await_worker(lambda: "independent read") == "independent read"
                )
                jobs.accept_report_request.assert_not_called()
                requests.begin.assert_not_called()
            finally:
                # Cancel waiting inputs; the two started operations still finish.
                for task in tasks[2:]:
                    task.cancel()
                release.set()
                results = await asyncio.gather(*tasks, return_exceptions=True)
            assert all(isinstance(item, Response) for item in results[:2])
            assert not product._submission_pending
            assert (
                await product.submit_response(partial(hold, 101))
            ).status_code == 202
            assert entered == [0, 1, 101]

    asyncio.run(run())


def test_started_submission_timeout_is_not_mislabelled_as_ingress_refusal() -> None:
    async def run() -> None:
        product, _, _ = runtime()
        product = replace(product, jobs=MagicMock(spec=OwnedProductJobService))

        async def fail() -> Response:
            raise TimeoutError("Operation already started.")

        with pytest.raises(TimeoutError, match="already started"):
            await product.submit_response(fail)
        assert not product._submission_pending

    asyncio.run(run())


def test_disabled_queue_cannot_submit_through_local_admission_slots() -> None:
    async def run() -> None:
        product, _, _ = runtime()
        operation = MagicMock()
        with pytest.raises(RuntimeError, match="unavailable"):
            await product.admit(operation)
        with pytest.raises(RuntimeError, match="unavailable"):
            await product.submit(operation)
        operation.assert_not_called()

    asyncio.run(run())
