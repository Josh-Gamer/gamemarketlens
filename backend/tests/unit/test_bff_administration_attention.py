"""Attention routes reject forged input and mismatched or unavailable receipts."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceOperationError,
)
from game_market_intel.storage.postgresql.administration import (
    AdministrationAccessDenied,
)

if TYPE_CHECKING:
    import test_bff_administration_incidents as cases
    from test_bff_administration_http import key as key
else:
    from tests.unit import test_bff_administration_incidents as cases
    from tests.unit.test_bff_administration_http import key as key

OPERATIONS = ("attention", "acknowledge-attention", "summary")


@pytest.mark.parametrize(
    "operation,changes",
    [
        ("summary", {"owner_user_id": str(UUID(int=100))}),
        ("summary", {"observed_at": "2026-10-11T00:00:00Z"}),
        ("summary", {"cursor": None}),
        ("provider-health", {"actor": str(UUID(int=1))}),
        ("provider-health", {"provider": "igdb"}),
        ("attention", {"owner_user_id": str(UUID(int=100))}),
        ("attention", {"incident_id": str(UUID(int=0))}),
        ("acknowledge-attention", {"owner_user_id": str(UUID(int=100))}),
        ("acknowledge-attention", {"attention_mask": 4}),
        ("acknowledge-attention", {"attention_mask": True}),
        ("acknowledge-attention", {"revision": 0}),
        ("acknowledge-attention", {"request_id": str(UUID(int=0))}),
    ],
)
def test_invalid_proposal_cannot_reach_operator_database(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    operation: str,
    changes: dict[str, Any],
) -> None:
    async def run() -> None:
        memory, provider, factory = cases.enabled(monkeypatch, key)
        async with cases.auth.client_for(memory, provider) as client:
            assert (await cases.auth.login(client, provider)).status_code == 303
            cases.administrator(memory)
            headers = {
                **cases.auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await cases.auth.bootstrap(client))["csrf_token"],
            }
            result = await client.post(
                cases.INCIDENT_PATH + "/" + operation,
                headers=headers,
                json={**cases.PAYLOADS[operation], **changes},
            )
            assert result.status_code == 400
            assert result.json()["data"] is None
            assert "set-cookie" not in result.headers
            factory.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize(
    "failure", ["binding", "private", "denied", "conflict", "down"]
)
def test_invalid_or_unavailable_receipt_is_local_and_never_retried(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    operation: str,
    failure: str,
) -> None:
    async def run() -> None:
        memory, provider, factory = cases.enabled(monkeypatch, key)
        session = factory.return_value
        value = cases.RESULTS[operation].model_dump(mode="json")
        if failure == "binding":
            value["incident_id"] = str(UUID(int=999))
        if failure == "private":
            value["private_body"] = "DO_NOT_PROJECT"
        session.scalar.return_value = value
        errors = {
            "denied": AdministrationAccessDenied,
            "conflict": PersistenceConflictError,
            "down": PersistenceOperationError,
        }
        if failure in errors:
            session.scalar.side_effect = errors[failure]()
        async with cases.auth.client_for(memory, provider) as client:
            assert (await cases.auth.login(client, provider)).status_code == 303
            cases.administrator(memory)
            headers = {
                **cases.auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await cases.auth.bootstrap(client))["csrf_token"],
            }
            calls = len(provider.calls)
            before = [r.projection for r in memory.rows.values()]
            response = await client.post(
                cases.INCIDENT_PATH + "/" + operation,
                headers=headers,
                json=cases.PAYLOADS[operation],
            )
            assert response.status_code == {"denied": 403, "conflict": 409}.get(
                failure, 503
            )
            assert response.json()["data"] is None
            assert "DO_NOT_PROJECT" not in response.text
            assert "set-cookie" not in response.headers
            assert response.headers["cache-control"] == "no-store"
            assert len(provider.calls) == calls
            assert [r.projection for r in memory.rows.values()] == before
            assert factory.call_count == 1
            assert session.begin.return_value.__exit__.call_args.args[0] is not None

    asyncio.run(run())
