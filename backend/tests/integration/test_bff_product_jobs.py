"""Real protected HTTP paths with synthetic sessions and no paid dispatch."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, call
from uuid import UUID

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_product_runtime import BffProductRuntime
from game_market_intel.product_jobs import ProductJobState, PublicProductJob
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.owned_product_request import OwnedProductRequestService
from game_market_intel.storage.persistence_errors import PersistenceUnavailableError

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_api import DirectMemory
    from test_bff_direct_research_runtime import SyntheticModel, SyntheticSources
    from test_bff_report_history_api import ORIGIN, SAME_ORIGIN, secure, signed_in
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_direct_research_api import DirectMemory
    from tests.integration.test_bff_report_history_api import (
        ORIGIN,
        SAME_ORIGIN,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
    )

REQUEST = UUID(int=9001)
PATH = "/api/v1/research-products/" + str(REQUEST)


def job(now: datetime, state: ProductJobState) -> PublicProductJob:
    started = state in {"processing", "recovering", "completed", "partial"}
    closed = state in {"completed", "partial", "failed", "expired", "cancelled"}
    return PublicProductJob(
        request_id=REQUEST,
        kind="report",
        state=state,
        phase="sources" if started else None,
        revision=3 if started else 1,
        accepted_at=now,
        wait_deadline=now + timedelta(minutes=30),
        execution_started_at=now if started else None,
        execution_deadline=now + timedelta(seconds=2580) if started else None,
        closed_at=now + timedelta(seconds=1) if closed else None,
        cancellation_requested_at=now if state == "cancelled" else None,
        report_id="report-123456abcdef" if state in {"completed", "partial"} else None,
    )


@pytest.mark.parametrize("accepting", [False, True])
def test_owned_tasks_keep_true_state_private_bounds_and_passive_reads(
    key: rsa.RSAPrivateKey,
    accepting: bool,
) -> None:
    async def run() -> None:
        memory = DirectMemory()
        sources, model = SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        app = memory.direct_app(provider, sources, model)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                assert (
                    await client.get("/api/v1/research-products", headers=SAME_ORIGIN)
                ).status_code == 401
                owner, csrf = await signed_in(client, provider)
                assert memory.direct is not None
                jobs = MagicMock(spec=OwnedProductJobService)
                requests = MagicMock(spec=OwnedProductRequestService)
                requests.read.return_value = None
                completion = MagicMock(spec=OwnedProductCompletionService)
                object.__setattr__(
                    memory.direct.history,
                    "products",
                    BffProductRuntime(
                        requests,
                        completion,
                        jobs if accepting else None,
                        retained_jobs=jobs,
                    ),
                )
                current = job(memory.now, "queued")
                jobs.read.side_effect = lambda user, identity: (
                    current if user == owner and identity == REQUEST else None
                )
                jobs.list.side_effect = lambda user: (current,) if user == owner else ()
                jobs.cancel.side_effect = lambda user, identity: (
                    job(memory.now, "recovering")
                    if user == owner and identity == REQUEST
                    else None
                )
                jobs.reauthorize.side_effect = lambda user, identity: (
                    current if user == owner and identity == REQUEST else None
                )
                states: tuple[ProductJobState, ...] = (
                    "queued",
                    "processing",
                    "awaiting_auth",
                    "recovering",
                    "completed",
                    "partial",
                    "failed",
                    "cancelled",
                    "expired",
                )
                for state in states:
                    current = job(memory.now, state)
                    response = await client.get(PATH, headers=SAME_ORIGIN)
                    assert response.status_code == (200 if current.terminal else 202)
                    assert response.json()["data"] == {
                        "operation": "research_job_status",
                        **current.model_dump(mode="json"),
                        "status_url": PATH,
                    }
                    secure(response)
                    listing = await client.get(
                        "/api/v1/research-products", headers=SAME_ORIGIN
                    )
                    assert listing.status_code == 200
                    assert listing.json()["data"] == {
                        "operation": "research_job_list",
                        "available": True,
                        "jobs": [current.model_dump(mode="json")],
                    }
                    secure(listing)
                jobs.cancel.assert_not_called()
                jobs.reauthorize.assert_not_called()
                # Partial status and failed status/library lookup read only the
                # same owner's execution receipt; no read dispatches new work.
                assert requests.read.call_args_list == [
                    call(owner, REQUEST),
                    call(owner, REQUEST),
                    call(owner, REQUEST),
                ]
                jobs.accept_report.assert_not_called()
                jobs.start_report.assert_not_called()
                headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
                cancelled = await client.post(
                    PATH + "/cancel", headers=headers, json={}
                )
                assert (
                    cancelled.status_code == 202
                    and cancelled.json()["data"]["state"] == "recovering"
                )
                jobs.cancel.assert_called_once_with(owner, REQUEST)
                current = job(memory.now, "queued")
                resumed = await client.post(
                    PATH + "/reauthorize", headers=headers, json={}
                )
                assert (
                    resumed.status_code == 202
                    and resumed.json()["data"]["wait_deadline"]
                    == current.model_dump(mode="json")["wait_deadline"]
                )
                jobs.reauthorize.assert_called_once_with(owner, REQUEST)
                secure(cancelled)
                secure(resumed)
                jobs.read.side_effect = PersistenceUnavailableError()
                unavailable = await client.get(PATH, headers=SAME_ORIGIN)
                assert unavailable.status_code == 503
                assert "state" not in (unavailable.json().get("data") or {})
                assert "stopped" not in unavailable.text
                jobs.read.side_effect = lambda user, identity: (
                    current if user == owner and identity == REQUEST else None
                )
                other, other_csrf = await signed_in(
                    client, provider, subject="synthetic-b"
                )
                assert other != owner
                foreign = await client.get(PATH, headers=SAME_ORIGIN)
                absent = await client.get(
                    "/api/v1/research-products/" + str(UUID(int=99)),
                    headers=SAME_ORIGIN,
                )
                assert foreign.status_code == absent.status_code == 404
                assert foreign.json() == absent.json()
                empty = await client.get(
                    "/api/v1/research-products", headers=SAME_ORIGIN
                )
                assert empty.json()["data"]["jobs"] == []
                for action in ("cancel", "reauthorize"):
                    denied = await client.post(
                        PATH + "/" + action,
                        headers={**SAME_ORIGIN, "X-GMI-CSRF": other_csrf},
                        json={},
                    )
                    assert denied.status_code == 404
                assert not sources.calls and not model.calls and not memory.publications
                requests.begin.assert_not_called()
                requests.close_unfinished.assert_not_called()
                completion.finish.assert_not_called()

    asyncio.run(run())


def test_task_actions_require_exact_origin_csrf_empty_body_and_enabled_service(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = DirectMemory()
        sources, model = SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        app = memory.direct_app(provider, sources, model)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                owner, csrf = await signed_in(client, provider)
                assert memory.direct is not None
                jobs = MagicMock(spec=OwnedProductJobService)
                requests = MagicMock(spec=OwnedProductRequestService)
                completion = MagicMock(spec=OwnedProductCompletionService)
                object.__setattr__(
                    memory.direct.history,
                    "products",
                    BffProductRuntime(requests, completion, jobs),
                )
                headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
                for action in ("cancel", "reauthorize"):
                    path = PATH + "/" + action
                    assert (
                        await client.post(path, headers=SAME_ORIGIN, json={})
                    ).status_code == 403
                    assert (
                        await client.post(
                            path,
                            headers={**headers, "Origin": "https://foreign.test"},
                            json={},
                        )
                    ).status_code == 403
                    assert (
                        await client.post(
                            path + "?owner=" + str(owner), headers=headers, json={}
                        )
                    ).status_code == 400
                    assert (
                        await client.post(
                            path, headers=headers, json={"owner": str(owner)}
                        )
                    ).status_code == 400
                    assert (
                        await client.post(
                            path, headers=headers, json={"wait_seconds": 99999}
                        )
                    ).status_code == 400
                    assert (
                        await client.post(
                            path.replace(str(REQUEST), "invalid"),
                            headers=headers,
                            json={},
                        )
                    ).status_code == 400
                    assert (
                        await client.get(path, headers=SAME_ORIGIN)
                    ).status_code == 405
                assert (
                    await client.get(
                        "/api/v1/research-products?limit=10000", headers=SAME_ORIGIN
                    )
                ).status_code == 400
                assert (
                    await client.get(
                        "/api/v1/research-products",
                        headers={**SAME_ORIGIN, "Origin": "https://foreign.test"},
                    )
                ).status_code == 403
                jobs.cancel.assert_not_called()
                jobs.reauthorize.assert_not_called()
                jobs.list.assert_not_called()
                object.__setattr__(
                    memory.direct.history,
                    "products",
                    BffProductRuntime(requests, completion),
                )
                unsupported = await client.get(
                    "/api/v1/research-products", headers=SAME_ORIGIN
                )
                assert unsupported.status_code == 200
                assert unsupported.json()["data"] == {
                    "operation": "research_job_list",
                    "available": False,
                    "jobs": [],
                }
                secure(unsupported)
                requests.read.assert_not_called()
                assert (
                    await client.post(PATH + "/cancel", headers=headers, json={})
                ).status_code == 503
                assert not sources.calls and not model.calls and not memory.publications

    asyncio.run(run())
