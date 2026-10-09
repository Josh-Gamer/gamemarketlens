"""Extension workers preserve request identity and revalidate replay release."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi import Request
from starlette.responses import Response

from game_market_intel.api.bff_http_common import RejectedRequest
from game_market_intel.api.bff_product_extension import (
    execute_extension,
    extension_request_id,
)
from game_market_intel.api.bff_product_runtime import BffProductRuntime
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.research_reports.product_execution import (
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


@pytest.mark.parametrize("replay", [False, True])
@pytest.mark.parametrize("changed_session", [False, True])
def test_extension_release_revalidates_even_for_replay(
    replay: bool, changed_session: bool
) -> None:
    started = attempt(kind="translation")
    start = ProductStart(started, replay, None)
    requests = MagicMock(spec=OwnedProductRequestService)
    completion = MagicMock(spec=OwnedProductCompletionService)
    requests.begin_extension.return_value = start
    requests.close_unfinished.return_value = successful(started)
    runtime = BffProductRuntime(requests, completion)
    initial = SafeAuthenticatedSessionContext(
        OWNER,
        "user",
        UUID(int=67),
        NOW,
        NOW,
        NOW + timedelta(minutes=30),
        NOW + timedelta(hours=4),
    )
    current = replace(initial, session_id=UUID(int=68)) if changed_session else initial
    operation = MagicMock(return_value=Response("saved", status_code=200))
    authorize = MagicMock(return_value=current)

    def run(value: ProductStart) -> Response:
        assert current_product_execution(OWNER) == start.context
        response = operation(value)
        assert isinstance(response, Response)
        return response

    result = execute_extension(
        runtime,
        start.context,
        "report-000000000001",
        "translation",
        "zh-TW",
        run,
        initial,
        authorize,
    )
    assert result.status_code == (401 if changed_session else 202 if replay else 200)
    authorize.assert_called_once()
    assert current_product_execution(OWNER) is None
    if replay:
        operation.assert_not_called()
        completion.finish.assert_not_called()
        requests.close_unfinished.assert_not_called()
    else:
        operation.assert_called_once_with(start)
        completion.finish.assert_called_once_with(start.context, "zh-TW")
        requests.close_unfinished.assert_called_once_with(start.context)
        if not changed_session:
            assert result.headers["X-GML-Product-State"] == "completed"


def test_failed_completion_still_fences_request_without_false_success() -> None:
    started = attempt(kind="translation")
    start = ProductStart(started, False, None)
    requests = MagicMock(spec=OwnedProductRequestService)
    completion = MagicMock(spec=OwnedProductCompletionService)
    requests.begin_extension.return_value = start
    completion.finish.side_effect = PersistenceConflictError()
    requests.close_unfinished.return_value = started.fail_after_fencing(NOW)
    initial = SafeAuthenticatedSessionContext(
        OWNER,
        "user",
        UUID(int=67),
        NOW,
        NOW,
        NOW + timedelta(minutes=30),
        NOW + timedelta(hours=4),
    )
    with pytest.raises(PersistenceConflictError):
        execute_extension(
            BffProductRuntime(requests, completion),
            start.context,
            "report-000000000001",
            "translation",
            "zh-TW",
            lambda _: Response(status_code=200),
            initial,
            lambda: initial,
        )
    requests.close_unfinished.assert_called_once_with(start.context)
    assert current_product_execution(OWNER) is None


@pytest.mark.parametrize("raw", [None, "broken", str(UUID(int=0)), "A" * 32])
def test_sc21_requires_a_canonical_nonzero_request_id(raw: str | None) -> None:
    headers = [] if raw is None else [(b"idempotency-key", raw.encode())]
    request = Request({"type": "http", "headers": headers})
    with pytest.raises(RejectedRequest):
        extension_request_id(request, required=True)
    if raw is None:
        assert extension_request_id(request, required=False) is None


def test_sc20_does_not_start_product_accounting_from_an_optional_header() -> None:
    value = UUID(int=87)
    request = Request(
        {"type": "http", "headers": [(b"idempotency-key", str(value).encode())]}
    )
    assert extension_request_id(request, required=False) is None
    assert extension_request_id(request, required=True) == value
