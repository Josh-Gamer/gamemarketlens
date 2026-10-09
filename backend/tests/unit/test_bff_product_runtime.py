"""Bounded product ownership, replay and status with explicit offline service seams."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock

import pytest
from pydantic import BaseModel
from starlette.responses import Response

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
