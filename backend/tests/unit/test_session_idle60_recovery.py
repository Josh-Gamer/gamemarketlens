"""Clock-boundary recovery through real session/product services and fake storage.

No sixty-minute physical wait or SQL-clock claim. Native PostgreSQL separately
owns stored-policy, readback, issuance and account-isolation acceptance.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from starlette.responses import Response

from game_market_intel.api.bff_product_runtime import BffProductRuntime, product_status
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.daily_product_usage import ProductAttempt, ProductStage
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_request import (
    OwnedProductRequestService,
    ProductStart,
)
from game_market_intel.storage.auth import CurrentApplicationSessionTouchResult
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    import test_current_session_service as sessions
    from test_daily_product_usage import NOW, OWNER, attempt, successful
else:
    from tests.unit import test_current_session_service as sessions
    from tests.unit.test_daily_product_usage import NOW, OWNER, attempt, successful


def retained_product(partial: bool) -> ProductAttempt:
    value = attempt(expanded=True)
    if not partial:
        return successful(value)
    stages: tuple[ProductStage, ...] = ("extraction", "synthesis")
    for index, stage in enumerate(stages):
        stamp = NOW + timedelta(seconds=index * 2)
        value = value.dispatch(stage, stamp).settle(stage, 1, stamp)
    value = value.bind_original(
        "report-000000000001", "a" * 64, NOW + timedelta(seconds=5)
    )
    value = value.dispatch("strategic_synthesis", NOW + timedelta(seconds=10))
    return value.expire_after_fencing(value.expires_at)


@pytest.mark.parametrize("partial", [False, True])
def test_passive_thirty_minute_return_and_expired_relogin_replay(
    monkeypatch: pytest.MonkeyPatch, partial: bool
) -> None:
    value = retained_product(partial)
    frozen = value.model_dump_json()
    clock = [NOW]
    idle, absolute = NOW + timedelta(hours=1), NOW + timedelta(hours=4)
    projection = sessions._projection(
        user_id=OWNER,
        created_at=NOW,
        last_seen_at=NOW,
        idle_expires_at=idle,
        absolute_expires_at=absolute,
        user_updated_at=NOW - timedelta(hours=1),
    )
    result = CurrentApplicationSessionTouchResult(
        "available", OWNER, projection.session_id, NOW, idle, False, V3, NOW
    )
    service, token, _, _, resolver, auth = sessions._service(
        projection=projection, result=result, clock=lambda: clock[0]
    )
    uow = MagicMock(spec=PostgresqlAuthenticatedPersistenceUnitOfWork)
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False
    uow.owner_user_id = OWNER
    uow.daily_products.read.return_value = value
    requests = OwnedProductRequestService(lambda _owner: uow, clock=lambda: clock[0])
    completion = MagicMock(spec=OwnedProductCompletionService)
    runtime = BffProductRuntime(requests, completion)
    context = ProductExecutionContext(OWNER, value.attempt_id, value.request_sha256)

    async def forbidden(_start: ProductStart) -> Response:
        raise AssertionError("A recovered request must not dispatch work.")

    def restore() -> None:
        read = requests.read(OWNER, value.attempt_id)
        assert read is not None and read == value
        assert value.original is not None
        status = product_status(read)
        assert status.request_id == value.attempt_id
        assert status.report_id == value.original.report_id
        assert status.state == ("partial" if partial else "completed")
        response = asyncio.run(
            runtime.execute(
                context, language="en", strategy_enabled=True, operation=forbidden
            )
        )
        assert response.status_code == 200
        assert json.loads(bytes(response.body))["data"]["request_id"] == str(
            value.attempt_id
        )
        assert value.model_dump_json() == frozen

    for seconds in (1800, 3599):
        clock[0] = NOW + timedelta(seconds=seconds)
        auth.gateway.result = replace(result, database_checked_at=clock[0])
        current = service.resolve(token, correlation_id=uuid4())
        assert current.outcome == "authenticated"
        assert current.context is not None
        assert current.context.idle_expires_at == idle
        assert current.context.absolute_expires_at == absolute
        assert not auth.gateway.requests[-1].business_activity
        restore()
    before = len(auth.gateway.requests)
    for seconds in (3600, 3660):
        clock[0] = NOW + timedelta(seconds=seconds)
        assert (
            service.resolve(token, correlation_id=uuid4()).outcome == "invalid_session"
        )
    assert len(auth.gateway.requests) == before

    # A separate fresh-login projection represents the same stable owner.
    # Issuance itself is exercised by the native SC25 function-only verifier.
    with monkeypatch.context() as scoped:
        scoped.setattr(sessions, "RAW", bytes(reversed(range(32))))
        fresh_projection = replace(
            projection,
            session_id=UUID(int=99),
            created_at=clock[0],
            last_seen_at=clock[0],
            idle_expires_at=clock[0] + timedelta(hours=1),
            absolute_expires_at=clock[0] + timedelta(hours=4),
        )
        fresh_result = replace(
            result,
            session_id=fresh_projection.session_id,
            last_seen_at=clock[0],
            idle_expires_at=fresh_projection.idle_expires_at,
            database_checked_at=clock[0],
        )
        fresh, fresh_token, digest, _, fresh_resolver, _ = sessions._service(
            projection=fresh_projection, result=fresh_result, clock=lambda: clock[0]
        )
    assert fresh_token != token
    # The fake persistence seam resolves only its own credential binding.
    monkeypatch.setattr(
        fresh_resolver,
        "resolve_application_session",
        lambda supplied: fresh_projection if supplied == digest else None,
    )
    assert fresh.resolve(token, correlation_id=uuid4()).outcome == "invalid_session"
    resolved = fresh.resolve(fresh_token, correlation_id=uuid4())
    assert resolved.context is not None and resolved.context.user_id == OWNER
    restore()
    assert service.resolve(token, correlation_id=uuid4()).outcome == "invalid_session"
    assert resolver.projection == projection
    assert uow.commit.call_count == 0
    uow.daily_products.reserve.assert_not_called()
    uow.daily_products.fail_after_fencing.assert_not_called()
    uow.research_cost.policy.assert_not_called()
    completion.finish.assert_not_called()
    assert (value.spent_units, value.held_units) == ((2, 10) if partial else (5, 0))
