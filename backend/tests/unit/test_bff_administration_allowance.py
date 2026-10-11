"""Allowance HTTP uses real session/CSRF services; operator persistence is synthetic."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.administration_accounts import AdministrationAccountPage
from game_market_intel.api.bff_administration_allowance import ALLOWANCE_PATH
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.administration import (
    AdministrationAccessDenied,
)

if TYPE_CHECKING:
    import test_bff_auth_api as auth
    from test_administration_allowance import CHANGE
    from test_administration_allowance_projection import RECEIPT, STATE
    from test_bff_administration_http import enabled
    from test_bff_administration_http import key as key
else:
    from tests.integration import test_bff_auth_api as auth
    from tests.unit.test_administration_allowance import CHANGE
    from tests.unit.test_administration_allowance_projection import RECEIPT, STATE
    from tests.unit.test_bff_administration_http import enabled
    from tests.unit.test_bff_administration_http import key as key

OPERATIONS = ("accounts", "read", "preview", "change")
PAGE = AdministrationAccountPage(
    observed_at=STATE.observed_at,
    search="",
    after_user_id=None,
    items=(),
    next_user_id=None,
    policy_active=False,
)


def payload(operation: str) -> dict[str, Any]:
    if operation == "accounts":
        return {"search": "", "after_user_id": None}
    if operation == "read":
        return {"target_user_id": str(STATE.target_user_id)}
    return {
        "state": STATE.model_dump(mode="json"),
        "change": CHANGE.model_dump(mode="json"),
    }


def administrator(memory: auth.AuthMemory) -> None:
    for row in memory.rows.values():
        row.projection = replace(row.projection, user_role="operator_admin")


@pytest.mark.parametrize("operation", OPERATIONS)
def test_disabled_paths_are_absent_without_session_or_provider_work(
    key: rsa.RSAPrivateKey, operation: str
) -> None:
    async def run() -> None:
        memory = auth.AuthMemory()
        provider = auth.ProtocolTransport(key, memory)
        async with auth.client_for(memory, provider) as client:
            result = await client.post(
                ALLOWANCE_PATH + "/" + operation,
                headers=auth.SAME_ORIGIN,
                json=payload(operation),
            )
            assert result.status_code == 404
            assert not provider.calls and not memory.calls

    asyncio.run(run())


@pytest.mark.parametrize("operation", OPERATIONS)
def test_authorized_http_keeps_owner_proof_and_passive_session(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, operation: str
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        session = factory.return_value
        returned = (
            PAGE
            if operation == "accounts"
            else RECEIPT
            if operation == "change"
            else STATE
        )
        proofs = []

        def scalar(*_: object) -> dict[str, Any]:
            proofs.append(current_authorization())
            return returned.model_dump(mode="json")

        session.scalar.side_effect = scalar
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            before = [row.projection for row in memory.rows.values()]
            calls = len(provider.calls)
            result = await client.post(
                ALLOWANCE_PATH + "/" + operation,
                headers=headers,
                json=payload(operation),
            )
            assert result.status_code == 200, result.text
            expected = (
                PAGE
                if operation == "accounts"
                else STATE
                if operation == "read"
                else RECEIPT
            )
            assert result.json()["data"] == expected.model_dump(mode="json")
            assert result.headers["cache-control"] == "no-store"
            assert "set-cookie" not in result.headers
            assert len(provider.calls) == calls
            assert before == [row.projection for row in memory.rows.values()]
            assert len(proofs) == 1 and proofs[0] is not None
            actor = next(iter(memory.rows.values())).projection
            assert proofs[0].owner == actor.user_id
            assert proofs[0].session == actor.session_id
            assert proofs[0].owner != CHANGE.target_user_id
            assert current_authorization() is None

    asyncio.run(run())


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize("case", ["anonymous", "ordinary", "csrf", "revoked"])
def test_real_security_refusal_never_reaches_operator(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    operation: str,
    case: str,
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        async with auth.client_for(memory, provider) as client:
            headers = dict(auth.SAME_ORIGIN)
            if case != "anonymous":
                assert (await auth.login(client, provider)).status_code == 303
                if case != "ordinary":
                    administrator(memory)
                if case != "csrf":
                    headers["X-GMI-CSRF"] = (await auth.bootstrap(client))["csrf_token"]
                if case == "revoked":
                    for row in memory.rows.values():
                        row.projection = replace(row.projection, revoked_at=memory.now)
            before = len(provider.calls)
            result = await client.post(
                ALLOWANCE_PATH + "/" + operation,
                headers=headers,
                json=payload(operation),
            )
            assert result.status_code == (401 if case == "revoked" else 403)
            assert ("set-cookie" in result.headers) == (case == "revoked")
            factory.assert_not_called()
            assert len(provider.calls) == before

    asyncio.run(run())


@pytest.mark.parametrize("case", ["revision", "usage", "digest", "midnight", "policy"])
def test_stale_preview_is_a_local_conflict_without_write(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, case: str
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        current = STATE.model_dump(mode="json")
        if case == "revision":
            current["revision"] += 1
        elif case == "usage":
            current["usage"]["held_units"] += 1
        elif case == "digest":
            current["snapshot_sha256"] = "b" * 64
        elif case == "policy":
            current["policy"]["version"] = "changed-v2"
        else:
            tomorrow = STATE.observed_at + timedelta(days=1)
            current["day"] = tomorrow.date().isoformat()
            current["observed_at"] = tomorrow.isoformat()
            window = STATE.usage.window.containing(tomorrow)
            current["usage"]["window"] = window.model_dump(mode="json")
        factory.return_value.scalar.return_value = current
        async with auth.client_for(memory, provider) as client:
            await auth.login(client, provider)
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            result = await client.post(
                ALLOWANCE_PATH + "/preview", headers=headers, json=payload("preview")
            )
            assert result.status_code == 409
            assert result.json()["errors"] == [{"code": "allowance_conflict"}]
            assert "set-cookie" not in result.headers
            factory.assert_called_once()
            query = str(factory.return_value.scalar.call_args.args[0])
            assert "read_administration_allowance" in query

    asyncio.run(run())


@pytest.mark.parametrize(
    "failure,status,code",
    [
        (AdministrationAccessDenied(), 403, "access_denied"),
        (PersistenceConflictError(), 409, "allowance_conflict"),
        (RuntimeError("private SQL or credential"), 503, "service_unavailable"),
    ],
)
def test_database_failure_does_not_retry_disclose_or_clear_valid_login(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    failure: Exception,
    status: int,
    code: str,
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        factory.return_value.scalar.side_effect = failure
        async with auth.client_for(memory, provider) as client:
            await auth.login(client, provider)
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            result = await client.post(
                ALLOWANCE_PATH + "/change", headers=headers, json=payload("change")
            )
            assert result.status_code == status
            assert result.json() == {
                "data": None,
                "warnings": [],
                "errors": [{"code": code}],
            }
            assert "set-cookie" not in result.headers
            factory.assert_called_once()
            assert (await auth.bootstrap(client))["authenticated"]

    asyncio.run(run())


@pytest.mark.parametrize(
    "case",
    [
        "actor",
        "mfa",
        "duplicate",
        "nested_duplicate",
        "unknown_state",
        "wrong_target",
        "zero_request",
        "boolean_limit",
        "no_effect",
        "used_limit",
        "nan",
        "oversized",
        "origin",
        "query",
        "insecure",
    ],
)
def test_invalid_ingress_cannot_borrow_operator_or_start_provider(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, case: str
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        value = payload("change")
        headers = {**auth.SAME_ORIGIN, "Content-Type": "application/json"}
        target = ALLOWANCE_PATH + "/change"
        if case in ("actor", "mfa"):
            value[case] = "untrusted"
        elif case == "unknown_state":
            value["state"]["private_body"] = "never accepted"
        elif case == "wrong_target":
            value["change"]["target_user_id"] = str(UUID(int=999))
        elif case == "zero_request":
            value["change"]["request_id"] = str(UUID(int=0))
        elif case == "boolean_limit":
            value["change"]["values"]["paid_attempts"] = True
        elif case == "no_effect":
            value["change"]["values"] = STATE.current.model_dump()
        elif case == "used_limit":
            value["change"]["values"]["risk_units"] = 0
        elif case == "origin":
            headers["Origin"] = "https://other.example.test"
        elif case == "query":
            target += "?role=operator_admin"
        elif case == "insecure":
            target = "http://app.example.test" + target
        raw = json.dumps(value)
        if case == "duplicate":
            raw = '{"state":{},"state":{},"change":{}}'
        elif case == "nested_duplicate":
            raw = raw.replace(
                '"paid_attempts": 9', '"paid_attempts": 9,"paid_attempts": 9'
            )
        elif case == "nan":
            raw = raw.replace('"risk_units": 11000000000', '"risk_units": NaN')
        elif case == "oversized":
            raw += " " * 4096
        async with auth.client_for(memory, provider) as client:
            result = await client.post(target, headers=headers, content=raw)
            assert result.status_code == (
                413 if case == "oversized" else 403 if case == "origin" else 400
            )
            assert result.json()["data"] is None
            factory.assert_not_called()
            assert not memory.calls and not provider.calls

    asyncio.run(run())
