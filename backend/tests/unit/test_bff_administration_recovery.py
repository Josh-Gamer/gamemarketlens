"""HTTP proof for explicit recovery; no provider calls on reads or refusals."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.administration_recovery_execution import ManualRecoveryStatus
from game_market_intel.api.bff_administration_incidents import INCIDENT_PATH
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.administration import (
    AdministrationAccessDenied,
)

if TYPE_CHECKING:
    import test_bff_auth_api as auth
    from test_administration_recovery import PREVIEW, RECEIPT, REQUEST, TARGET
    from test_administration_recovery_execution import LEASE_ID, lease
    from test_automatic_model_recovery import Lookup
    from test_bff_administration_allowance import administrator
    from test_bff_administration_http import enabled
    from test_bff_administration_http import key as key
else:
    from tests.integration import test_bff_auth_api as auth
    from tests.unit.test_administration_recovery import (
        PREVIEW,
        RECEIPT,
        REQUEST,
        TARGET,
    )
    from tests.unit.test_administration_recovery_execution import LEASE_ID, lease
    from tests.unit.test_automatic_model_recovery import Lookup
    from tests.unit.test_bff_administration_allowance import administrator
    from tests.unit.test_bff_administration_http import enabled
    from tests.unit.test_bff_administration_http import key as key

PAYLOADS = {
    "recovery-preview": TARGET.model_dump(mode="json"),
    "recovery-status": {"request_id": str(REQUEST.request_id)},
    "recovery-check": REQUEST.model_dump(mode="json"),
}
STATUS = ManualRecoveryStatus(
    receipt=RECEIPT,
    observed_at=RECEIPT.requested_at,
    state="finished",
    outcome="transport_unavailable",
)


@pytest.mark.parametrize("operation", ["recovery-preview", "recovery-status"])
def test_passive_reads_never_construct_lookup_or_renew_session(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, operation: str
) -> None:
    async def run() -> None:
        lookup_factory = Mock()
        memory, provider, factory = enabled(
            monkeypatch, key, recovery_lookup=lookup_factory
        )
        expected = PREVIEW if operation == "recovery-preview" else STATUS
        factory.return_value.scalar.return_value = expected.model_dump(mode="json")
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            before = [row.projection for row in memory.rows.values()]
            calls = len(provider.calls)
            response = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=headers,
                json=PAYLOADS[operation],
            )
            assert response.status_code == 200, response.text
            assert response.json()["data"] == expected.model_dump(mode="json")
            assert response.headers["cache-control"] == "no-store"
            assert "set-cookie" not in response.headers
            assert [row.projection for row in memory.rows.values()] == before
            assert len(provider.calls) == calls
            lookup_factory.assert_not_called()
            assert factory.call_count == 1 and current_authorization() is None

    asyncio.run(run())


@pytest.mark.parametrize("operation", PAYLOADS)
@pytest.mark.parametrize("case", ["ordinary", "revoked", "csrf", "origin"])
def test_security_refusal_precedes_database_and_lookup(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, operation: str, case: str
) -> None:
    async def run() -> None:
        lookup_factory = Mock()
        memory, provider, factory = enabled(
            monkeypatch, key, recovery_lookup=lookup_factory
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
                json=PAYLOADS[operation],
            )
            assert response.status_code == (401 if case == "revoked" else 403)
            assert ("set-cookie" in response.headers) == (case == "revoked")
            assert len(provider.calls) == calls
            factory.assert_not_called()
            lookup_factory.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault,status,code",
    [
        ("denied", 403, "access_denied"),
        ("conflict", 409, "recovery_conflict"),
        ("unknown_commit", 503, "service_unavailable"),
        ("unconfigured", 503, "service_unavailable"),
    ],
)
def test_failed_request_never_dispatches_or_exposes_private_error(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    fault: str,
    status: int,
    code: str,
) -> None:
    async def run() -> None:
        lookup_factory = Mock()
        memory, provider, factory = enabled(
            monkeypatch,
            key,
            recovery_lookup=None if fault == "unconfigured" else lookup_factory,
        )
        factory.return_value.scalar.side_effect = {
            "denied": AdministrationAccessDenied(),
            "conflict": PersistenceConflictError(),
        }.get(fault, RuntimeError("PRIVATE synthetic connection details"))
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            response = await client.post(
                INCIDENT_PATH + "/recovery-check",
                headers=headers,
                json=PAYLOADS["recovery-check"],
            )
            assert response.status_code == status
            assert response.json()["errors"] == [{"code": code}]
            assert "PRIVATE" not in response.text
            assert "set-cookie" not in response.headers
            lookup_factory.assert_not_called()
            assert factory.call_count == (0 if fault == "unconfigured" else 1)
            assert (await auth.bootstrap(client))["authenticated"]

    asyncio.run(run())


def test_explicit_check_replay_and_status_make_only_one_bounded_lookup(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey
) -> None:
    async def run() -> None:
        lookup, close = Lookup(TimeoutError()), Mock()
        lookup_factory = Mock(return_value=(lookup, close))
        memory, provider, factory = enabled(
            monkeypatch, key, recovery_lookup=lookup_factory
        )
        receipt = RECEIPT.model_copy(
            update={
                "requested_at": memory.now,
                "expires_at": memory.now + timedelta(minutes=5),
            }
        )
        selected = lease().model_copy(
            update={
                "expires_at": memory.now + timedelta(seconds=60),
                "deadline": receipt.expires_at,
            }
        )
        status = STATUS.model_copy(
            update={"receipt": receipt, "observed_at": memory.now}
        )
        # Real adapter transaction ordering, with synthetic database results.
        factory.return_value.scalar.side_effect = [
            receipt.model_dump(mode="json"),
            selected.model_dump(mode="json"),
            True,
            status.model_dump(mode="json"),
            receipt.model_dump(mode="json"),
            None,
            status.model_dump(mode="json"),
            status.model_dump(mode="json"),
        ]
        monkeypatch.setattr(
            "game_market_intel.storage.postgresql.administration.uuid4",
            lambda: LEASE_ID,
        )
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            before = [row.projection for row in memory.rows.values()]
            calls = len(provider.calls)
            for operation in ("recovery-check", "recovery-check", "recovery-status"):
                response = await client.post(
                    INCIDENT_PATH + "/" + operation,
                    headers=headers,
                    json=PAYLOADS[operation],
                )
                assert response.status_code == 200, response.text
                assert response.json()["data"] == status.model_dump(mode="json")
                assert selected.response_id not in response.text
                assert selected.binding.request_sha256 not in response.text
            assert lookup.calls == [
                (selected.response_id, f"gml-recovery-{LEASE_ID}", 20)
            ]
            lookup_factory.assert_called_once()
            close.assert_called_once()
            assert factory.call_count == 8
            assert len(provider.calls) == calls
            assert [row.projection for row in memory.rows.values()] == before
            assert current_authorization() is None

    asyncio.run(run())
