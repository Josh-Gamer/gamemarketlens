"""Real session/selection/HTTP; synthetic durable queue, no paid work."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, Literal
from unittest.mock import Mock
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_jobs import ProductJobAccepted, ProductJobRejected
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceUnavailableError,
)

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport, bootstrap, login
    from test_bff_automatic_product_selection import PATH, install_trial
    from test_bff_direct_research_api import DirectMemory, direct_client
    from test_bff_direct_research_runtime import SyntheticModel, SyntheticSources
    from test_bff_product_jobs import REQUEST, job
    from test_bff_report_history_api import SAME_ORIGIN, secure, signed_in
    from test_bff_report_history_api import key as key

    from game_market_intel.storage.postgresql.unit_of_work import (
        PostgresqlAuthenticatedPersistenceUnitOfWork,
    )
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport, bootstrap, login
    from tests.integration.test_bff_automatic_product_selection import (
        PATH,
        install_trial,
    )
    from tests.integration.test_bff_direct_research_api import (
        DirectMemory,
        direct_client,
    )
    from tests.integration.test_bff_product_jobs import REQUEST, job
    from tests.integration.test_bff_report_history_api import (
        SAME_ORIGIN,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
    )


@pytest.mark.parametrize("source", ["IGDB", "Wikidata", "Steam"])
@pytest.mark.parametrize("outcome", ["accepted", "full", "unknown", "release_revoked"])
def test_short_report_admission_keeps_session_selection_and_replay_bounds(
    key: rsa.RSAPrivateKey,
    source: Literal["IGDB", "Wikidata", "Steam"],
    outcome: str,
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            selected, trial, requests = install_trial(memory, owner, source)
            assert memory.direct is not None
            history = memory.direct.history
            assert history.products is not None
            jobs = Mock(spec=OwnedProductJobService)
            completion = Mock()
            object.__setattr__(
                history,
                "products",
                replace(history.products, jobs=jobs, completion=completion),
            )
            stored: tuple[ProductExecutionContext, StoredProductCommand] | None = None
            status = job(memory.now, "queued")

            def replay(context: ProductExecutionContext) -> ProductJobAccepted | None:
                proof = current_authorization()
                assert proof is not None and proof.owner == context.owner_user_id
                if stored is None or context.owner_user_id != owner:
                    return None
                if context != stored[0]:
                    raise PersistenceConflictError()
                return ProductJobAccepted(accepted=True, replayed=True, job=status)

            def accept(
                context: ProductExecutionContext, command: StoredProductCommand
            ) -> ProductJobAccepted | ProductJobRejected:
                nonlocal stored
                proof = current_authorization()
                assert proof is not None and proof.owner == owner
                assert context.owner_user_id == owner and context.attempt_id == REQUEST
                assert isinstance(command.command, ReportJobCommand)
                assert command.command.identity.scope == selected
                assert command.command.report_language == "zh-CN"
                assert command.steam_projection is None
                if outcome == "full":
                    return ProductJobRejected(accepted=False, reason="queue_full")
                # Simulate committed acceptance even if the HTTP result is lost.
                stored = context, command
                if outcome == "unknown":
                    raise PersistenceUnavailableError()
                if outcome == "release_revoked":
                    row = memory.rows[proof.session]
                    row.projection = replace(row.projection, revoked_at=memory.now)
                return ProductJobAccepted(accepted=True, replayed=False, job=status)

            accept_calls = Mock(side_effect=accept)
            owned = Mock()
            trial.validated_identity_in.side_effect = lambda uow, who, selected: (
                trial.validated_identity(who, selected)
                if uow is owned
                else pytest.fail("Selection escaped the owned transaction.")
            )

            def accept_request(
                context: ProductExecutionContext,
                prepare: Callable[
                    [PostgresqlAuthenticatedPersistenceUnitOfWork], StoredProductCommand
                ],
            ) -> ProductJobAccepted | ProductJobRejected:
                prior = replay(context)
                if prior is not None:
                    return prior
                result = accept_calls(context, prepare(owned))
                assert isinstance(result, (ProductJobAccepted, ProductJobRejected))
                return result

            jobs.accept_report_request.side_effect = accept_request
            body = {
                "selection": selection_for_scope(selected).model_dump(mode="json"),
                "report_language": "zh-CN",
            }
            headers = {
                **SAME_ORIGIN,
                "X-GMI-CSRF": csrf,
                "Idempotency-Key": str(REQUEST),
            }
            for malformed in (
                {k: v for k, v in headers.items() if k != "X-GMI-CSRF"},
                {**headers, "Origin": "https://foreign.test"},
                {k: v for k, v in headers.items() if k != "Idempotency-Key"},
            ):
                denied = await client.post(PATH, json=body, headers=malformed)
                assert denied.status_code in {400, 403}
            jobs.replay_request.assert_not_called()
            jobs.accept_report.assert_not_called()
            jobs.accept_report_request.assert_not_called()
            response = await client.post(PATH, json=body, headers=headers)
            assert (
                response.status_code
                == {
                    "accepted": 202,
                    "full": 429,
                    "unknown": 503,
                    "release_revoked": 401,
                }[outcome]
            ), response.text
            secure(response)
            accept_calls.assert_called_once()
            jobs.accept_report_request.assert_called_once()
            trial.validated_identity.assert_called_once()
            trial.validated_identity_in.assert_called_once()
            if outcome == "full":
                assert response.json()["data"]["accepted"] is False
                assert response.json()["data"]["reason"] == "queue_full"
                assert stored is None
            else:
                assert stored is not None
                if outcome == "accepted":
                    assert response.json()["data"]["state"] == "queued"
                    assert response.headers["Location"].endswith(str(REQUEST))
                else:
                    assert response.json()["data"] is None
                if outcome == "release_revoked":
                    authenticated = await login(client, provider, path="sign-in")
                    assert authenticated.status_code == 303
                    fresh = await bootstrap(client)
                    session = UUID(fresh["session"]["session_id"])
                    assert memory.rows[session].projection.user_id == owner
                    headers["X-GMI-CSRF"] = fresh["csrf_token"]
                trial.validated_identity.side_effect = AssertionError(
                    "Exact replay must not require expired transient identity."
                )
                retried = await client.post(PATH, json=body, headers=headers)
                assert retried.status_code == 202, retried.text
                assert retried.json()["data"] == {
                    "operation": "research_job_status",
                    **status.model_dump(mode="json"),
                    "status_url": "/api/v1/research-products/" + str(REQUEST),
                }
                changed = await client.post(
                    PATH, json={**body, "report_language": "zh-TW"}, headers=headers
                )
                assert changed.status_code == 409
                assert changed.json()["data"] is None
                accept_calls.assert_called_once()
                trial.validated_identity.assert_called_once()
                trial.validated_identity_in.assert_called_once()
            jobs.accept_report.assert_not_called()
            jobs.replay_request.assert_not_called()
            requests.begin.assert_not_called()
            requests.close_unfinished.assert_not_called()
            completion.finish.assert_not_called()
            jobs.start_report.assert_not_called()
            jobs.cancel.assert_not_called()
            trial.direct.assert_not_called()
            assert not sources.calls and not model.calls and not memory.publications
            assert memory.active == 0

    asyncio.run(run())
