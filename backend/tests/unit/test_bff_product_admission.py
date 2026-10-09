"""Pre-dispatch refusals cannot become unknown paid tasks or bypass sessions."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest
from starlette.responses import Response

from game_market_intel.api.bff_product_admission import product_admission_refusal
from game_market_intel.api.bff_product_extension import execute_extension
from game_market_intel.api.bff_product_runtime import BffProductRuntime
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_request import OwnedProductRequestService
from game_market_intel.storage.postgresql.daily_product import (
    DailyProductNotConfigured,
    DailyProductRefused,
)

NOW = datetime(2026, 10, 8, 23, 59, tzinfo=UTC)
RESET = NOW + timedelta(minutes=1)
REFUSALS = (
    (DailyProductRefused("daily_reports", RESET), "research_daily_reports", 429),
    (DailyProductRefused("daily_attempts", RESET), "research_daily_attempts", 429),
    (DailyProductRefused("daily_risk", RESET), "research_daily_risk", 429),
    (DailyProductNotConfigured(), "research_daily_policy_unavailable", 503),
)


@pytest.mark.parametrize(("error", "code", "http_status"), REFUSALS)
@pytest.mark.parametrize("entry", ["root", "extension"])
def test_refusal_does_not_dispatch_or_create_recovery_work(
    error: Exception, code: str, http_status: int, entry: str
) -> None:
    requests = MagicMock(spec=OwnedProductRequestService)
    completion = MagicMock(spec=OwnedProductCompletionService)
    product = BffProductRuntime(requests, completion)
    context = ProductExecutionContext(UUID(int=1), UUID(int=2), "a" * 64)
    if entry == "root":
        requests.begin.side_effect = error
        operation = AsyncMock(return_value=Response())
        result = asyncio.run(
            product.execute(
                context,
                language="en",
                strategy_enabled=True,
                operation=operation,
            )
        )
        operation.assert_not_called()
    else:
        requests.begin_extension.side_effect = error
        sync_operation = MagicMock(return_value=Response())
        session = SafeAuthenticatedSessionContext(
            context.owner_user_id,
            "user",
            UUID(int=3),
            NOW,
            NOW,
            NOW + timedelta(minutes=30),
            NOW + timedelta(hours=4),
        )
        authorize = MagicMock(return_value=session)
        result = execute_extension(
            product,
            context,
            "report-0123456789ab",
            "translation",
            "en",
            sync_operation,
            session,
            authorize,
        )
        sync_operation.assert_not_called()
        authorize.assert_called_once()
    assert result.status_code == http_status
    assert json.loads(bytes(result.body)) == {
        "data": None,
        "warnings": [],
        "errors": [
            {
                "code": code,
                "resets_at": None if http_status == 503 else "2026-10-09T00:00:00Z",
            }
        ],
    }
    assert result.headers["Cache-Control"] == "no-store"
    assert "X-GML-Product-State" not in result.headers
    requests.close_unfinished.assert_not_called()
    completion.finish.assert_not_called()


@pytest.mark.parametrize(
    "reset",
    [datetime(2026, 10, 9), datetime(2026, 10, 9, tzinfo=timezone(timedelta(hours=1)))],
)
def test_reset_requires_the_server_utc_instant(reset: datetime) -> None:
    with pytest.raises(ValueError, match="reset time"):
        product_admission_refusal(DailyProductRefused("daily_reports", reset))


@pytest.mark.parametrize("revoked", [False, True])
def test_refusal_never_bypasses_completion_authorization(revoked: bool) -> None:
    requests = MagicMock(spec=OwnedProductRequestService)
    requests.begin_extension.side_effect = DailyProductRefused("daily_reports", RESET)
    completion = MagicMock(spec=OwnedProductCompletionService)
    context = ProductExecutionContext(UUID(int=1), UUID(int=2), "a" * 64)
    session = SafeAuthenticatedSessionContext(
        context.owner_user_id,
        "user",
        UUID(int=3),
        NOW,
        NOW,
        NOW + timedelta(minutes=30),
        NOW + timedelta(hours=4),
    )
    changed = SafeAuthenticatedSessionContext(
        context.owner_user_id,
        "user",
        UUID(int=4),
        NOW,
        NOW,
        NOW + timedelta(minutes=30),
        NOW + timedelta(hours=4),
    )
    authorize = MagicMock(
        return_value=Response(status_code=403) if revoked else changed
    )
    operation = MagicMock(return_value=Response())
    result = execute_extension(
        BffProductRuntime(requests, completion),
        context,
        "report-0123456789ab",
        "translation",
        "en",
        operation,
        session,
        authorize,
    )
    assert result.status_code == (403 if revoked else 401)
    assert b"research_daily_reports" not in bytes(result.body)
    operation.assert_not_called()
    requests.close_unfinished.assert_not_called()
    completion.finish.assert_not_called()
    authorize.assert_called_once()


def test_unclassified_failure_does_not_prove_no_dispatch() -> None:
    assert product_admission_refusal(RuntimeError("unavailable")) is None
