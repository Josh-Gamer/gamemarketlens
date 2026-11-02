"""Normal authenticated HTTP recovery; no live suppliers or models."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_administration_incidents import INCIDENT_PATH
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.administration import (
    AdministrationAccessDenied,
)

if TYPE_CHECKING:
    import test_bff_auth_api as auth
    from test_administration_web_money import receipt, request
    from test_administration_web_quote_proposal import proposal, target
    from test_bff_administration_allowance import administrator
    from test_bff_administration_http import enabled
    from test_bff_administration_http import key as key
else:
    from tests.integration import test_bff_auth_api as auth
    from tests.unit.test_administration_web_money import receipt, request
    from tests.unit.test_administration_web_quote_proposal import proposal, target
    from tests.unit.test_bff_administration_allowance import administrator
    from tests.unit.test_bff_administration_http import enabled
    from tests.unit.test_bff_administration_http import key as key

OPERATIONS = (
    "web-accounting",
    "web-money-recover",
    "web-money-status",
    "web-quote-prepare",
    "web-quote-apply",
    "web-quote-status",
)


def payload(operation: str) -> dict[str, object]:
    if operation.startswith("web-quote-"):
        return target(decided=operation != "web-quote-prepare").model_dump(mode="json")
    if operation == "web-accounting":
        return dict(owner_user_id=str(request().owner_user_id), after_operation_id=None)
    return request().model_dump(mode="json")


@pytest.mark.parametrize("operation", OPERATIONS)
def test_supported_schema_required_before_any_database_work(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, operation: str
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            calls = len(provider.calls)
            response = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=headers,
                json=payload(operation),
            )
            assert response.status_code == 404
            factory.assert_not_called()
            assert len(provider.calls) == calls

    asyncio.run(run())


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize("case", ["ordinary", "revoked", "csrf", "origin"])
def test_security_refusal_before_database_or_supplier(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    operation: str,
    case: str,
) -> None:
    async def run() -> None:
        lookup = Mock()
        memory, provider, factory = enabled(
            monkeypatch, key, web_accounting=True, recovery_lookup=lookup
        )
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            if case != "ordinary":
                administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            if case == "csrf":
                headers.pop("X-GMI-CSRF")
            elif case == "origin":
                headers["Origin"] = "https://foreign.example.invalid"
            elif case == "revoked":
                for row in memory.rows.values():
                    row.projection = replace(row.projection, revoked_at=memory.now)
            calls = len(provider.calls)
            response = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=headers,
                json=payload(operation),
            )
            assert response.status_code == (401 if case == "revoked" else 403)
            factory.assert_not_called()
            lookup.assert_not_called()
            assert len(provider.calls) == calls

    asyncio.run(run())


@pytest.mark.parametrize("operation", OPERATIONS)
def test_authenticated_saved_result_with_no_idle_renewal_or_provider_call(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, operation: str
) -> None:
    async def run() -> None:
        lookup = Mock()
        memory, provider, factory = enabled(
            monkeypatch, key, web_accounting=True, recovery_lookup=lookup
        )
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            before = [row.projection for row in memory.rows.values()]
            actor = before[0].user_id
            expected = (
                dict(**payload(operation), items=[], next_operation_id=None)
                if operation == "web-accounting"
                else receipt()
                .model_copy(update={"actor_user_id": actor})
                .model_dump(mode="json")
            )
            if operation.startswith("web-quote-"):
                expected = proposal(
                    reviewed=operation != "web-quote-prepare"
                ).model_dump(mode="json")
            factory.return_value.scalar.return_value = expected
            calls = len(provider.calls)
            response = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=headers,
                json=payload(operation),
            )
            assert response.status_code == 200, response.text
            expected_data = (
                expected
                if operation == "web-accounting"
                else {
                    "proposal"
                    if operation.startswith("web-quote-")
                    else "receipt": expected
                }
            )
            assert response.json()["data"] == expected_data
            assert response.headers["cache-control"] == "no-store"
            assert "set-cookie" not in response.headers
            assert [row.projection for row in memory.rows.values()] == before
            assert len(provider.calls) == calls
            assert factory.call_count == 1
            assert current_authorization() is None
            lookup.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault,status,code",
    [
        ("denied", 403, "access_denied"),
        ("conflict", 409, "recovery_conflict"),
        ("unknown_commit", 503, "service_unavailable"),
    ],
)
@pytest.mark.parametrize("operation", ["web-money-recover", "web-quote-apply"])
def test_recovery_failure_preserves_uncertainty_and_does_not_retry(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    fault: str,
    status: int,
    code: str,
    operation: str,
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key, web_accounting=True)
        factory.return_value.scalar.side_effect = {
            "denied": AdministrationAccessDenied(),
            "conflict": PersistenceConflictError(),
        }.get(fault, RuntimeError("PRIVATE synthetic receipt details"))
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            calls = len(provider.calls)
            response = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=headers,
                json=payload(operation),
            )
            assert response.status_code == status
            assert response.json()["errors"] == [{"code": code}]
            assert "PRIVATE" not in response.text
            assert factory.call_count == 1
            assert len(provider.calls) == calls
            assert "set-cookie" not in response.headers

    asyncio.run(run())


def test_no_committed_audit_is_a_successful_read_not_a_failed_write(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key, web_accounting=True)
        factory.return_value.scalar.return_value = None
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            response = await client.post(
                INCIDENT_PATH + "/web-money-status",
                headers=headers,
                json=payload("web-money-status"),
            )
            assert response.status_code == 200
            assert response.json() == {
                "data": {"receipt": None},
                "warnings": [],
                "errors": [],
            }
            assert factory.call_count == 1

    asyncio.run(run())


@pytest.mark.parametrize("field", ["actor_user_id", "actual_usd_nano", "evidence"])
@pytest.mark.parametrize("operation", ["web-money-recover", "web-quote-apply"])
def test_browser_cannot_supply_identity_or_new_evidence(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, field: str, operation: str
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key, web_accounting=True)
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            response = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=headers,
                json={**payload(operation), field: 0},
            )
            assert response.status_code == 400
            factory.assert_not_called()

    asyncio.run(run())
