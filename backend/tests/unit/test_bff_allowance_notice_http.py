"""Real session/CSRF notice routes with a synthetic owner persistence boundary."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_allowance_notice_http import NOTICE_PATH
from game_market_intel.api.bff_auth_runtime import (
    BffAuthenticationHttpConfig,
    BffAuthenticationRuntime,
    build_bff_authentication_runtime,
)
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.storage.postgresql.allowance_notifications import (
    AllowanceNoticeAccessDenied,
)

if TYPE_CHECKING:
    import test_bff_auth_api as auth
    from test_allowance_notifications import NOTICE, PAGE, fixture
    from test_bff_auth_api import key as key
else:
    from tests.integration import test_bff_auth_api as auth
    from tests.integration.test_bff_auth_api import key as key
    from tests.unit.test_allowance_notifications import NOTICE, PAGE, fixture

OPERATIONS = ("read", "acknowledge")


def enabled(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey
) -> tuple[auth.AuthMemory, auth.ProtocolTransport, Mock]:
    original_config = auth.config
    original_build = build_bff_authentication_runtime
    store, factory, _ = fixture(PAGE.model_dump(mode="json"))

    def config() -> BffAuthenticationHttpConfig:
        return replace(original_config(), password_candidate=True)

    async def build(
        selected: BffAuthenticationHttpConfig, **kwargs: Any
    ) -> BffAuthenticationRuntime:
        return await original_build(selected, allowance_notice_store=store, **kwargs)

    monkeypatch.setattr(auth, "config", config)
    monkeypatch.setattr(auth, "build_bff_authentication_runtime", build)
    memory = auth.AuthMemory()
    return memory, auth.ProtocolTransport(key, memory), factory


def payload(operation: str) -> dict[str, Any]:
    return (
        {} if operation == "read" else {"notification_id": str(NOTICE.notification_id)}
    )


def returned(operation: str) -> dict[str, Any]:
    return (
        PAGE.model_dump(mode="json")
        if operation == "read"
        else {
            "notification_id": str(NOTICE.notification_id),
            "acknowledged_at": NOTICE.created_at.isoformat(),
        }
    )


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize("password_candidate", [False, True])
def test_unadopted_notice_store_does_not_resolve_session_or_call_provider(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    operation: str,
    password_candidate: bool,
) -> None:
    selected = replace(auth.config(), password_candidate=password_candidate)
    monkeypatch.setattr(auth, "config", lambda: selected)

    async def run() -> None:
        memory = auth.AuthMemory()
        provider = auth.ProtocolTransport(key, memory)
        async with auth.client_for(memory, provider) as client:
            result = await client.post(
                NOTICE_PATH + "/" + operation,
                headers=auth.SAME_ORIGIN,
                json=payload(operation),
            )
            assert result.status_code == 404
            assert not memory.calls and not provider.calls

    asyncio.run(run())


@pytest.mark.parametrize("operation", OPERATIONS)
def test_ordinary_owner_can_read_and_acknowledge_without_admin_or_session_touch(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, operation: str
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        proofs = []

        def scalar(*_: object) -> dict[str, Any]:
            proofs.append(current_authorization())
            return returned(operation)

        factory.return_value.scalar.side_effect = scalar
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            memory.now += timedelta(seconds=30)
            before = [row.projection for row in memory.rows.values()]
            provider_before = len(provider.calls)
            for _ in range(2):
                result = await client.post(
                    NOTICE_PATH + "/" + operation,
                    headers=headers,
                    json=payload(operation),
                )
                assert result.status_code == 200, result.text
                assert result.headers["cache-control"] == "no-store"
                assert "set-cookie" not in result.headers
                assert "owner_user_id" not in result.text
                assert result.json()["data"] is not None
            assert before == [row.projection for row in memory.rows.values()]
            assert len(provider.calls) == provider_before
            assert len(proofs) == 2
            actor = before[0]
            assert actor.user_role != "operator_admin"
            assert all(
                p is not None
                and p.owner == actor.user_id
                and p.session == actor.session_id
                for p in proofs
            )
            assert current_authorization() is None
            factory.return_value.commit.assert_not_called()

    asyncio.run(run())


def test_cursor_passes_exact_bound_without_resetting_to_first_page(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        empty = PAGE.model_copy(update={"items": (), "unread_count": 0})
        factory.return_value.scalar.return_value = empty.model_dump(mode="json")
        async with auth.client_for(memory, provider) as client:
            await auth.login(client, provider)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            result = await client.post(
                NOTICE_PATH + "/read",
                headers=headers,
                json={
                    "before_created_at": NOTICE.created_at.isoformat(),
                    "before_notification_id": str(NOTICE.notification_id),
                },
            )
            assert result.status_code == 200
            assert result.json()["data"] == empty.model_dump(mode="json")
            parameters = factory.return_value.scalar.call_args.args[1]
            assert parameters["stamp"] == NOTICE.created_at
            assert parameters["notice"] == NOTICE.notification_id

    asyncio.run(run())


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize("case", ["anonymous", "csrf", "revoked", "idle_expired"])
def test_security_rejections_do_not_reach_notice_store(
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
                await auth.login(client, provider)
                if case != "csrf":
                    headers["X-GMI-CSRF"] = (await auth.bootstrap(client))["csrf_token"]
                if case == "revoked":
                    for row in memory.rows.values():
                        row.projection = replace(row.projection, revoked_at=memory.now)
                if case == "idle_expired":
                    memory.now = min(
                        row.projection.idle_expires_at for row in memory.rows.values()
                    )
            before = len(provider.calls)
            result = await client.post(
                NOTICE_PATH + "/" + operation,
                headers=headers,
                json=payload(operation),
            )
            assert result.status_code == (
                401 if case in {"revoked", "idle_expired"} else 403
            )
            assert ("set-cookie" in result.headers) == (
                case in {"revoked", "idle_expired"}
            )
            factory.assert_not_called()
            assert len(provider.calls) == before

    asyncio.run(run())


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize(
    "failure,status,code",
    [
        (AllowanceNoticeAccessDenied(), 403, "access_denied"),
        (RuntimeError("synthetic private SQL value"), 503, "service_unavailable"),
    ],
)
def test_foreign_missing_and_failed_reads_are_local_without_retry_or_cookie_clear(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    operation: str,
    failure: Exception,
    status: int,
    code: str,
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        factory.return_value.scalar.side_effect = failure
        async with auth.client_for(memory, provider) as client:
            await auth.login(client, provider)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            result = await client.post(
                NOTICE_PATH + "/" + operation,
                headers=headers,
                json=payload(operation),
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
    "operation,raw,status",
    [
        ("read", '{"owner_user_id":"forged"}', 400),
        ("read", '{"before_created_at":null}', 400),
        ("read", '{"before_notification_id":null}', 400),
        ("read", '{"before_created_at":"not-time"}', 400),
        ("read", '{"before_created_at":1}', 400),
        ("read", '{"before_created_at":"x","before_created_at":"y"}', 400),
        ("read", "[]", 400),
        ("read", '{"x":NaN}', 400),
        ("read", '{"x":{}}', 400),
        ("read", '{"x":"' + "a" * 1024 + '"}', 413),
        ("acknowledge", "{}", 400),
        ("acknowledge", '{"notification_id":null}', 400),
        ("acknowledge", '{"notification_id":"' + str(UUID(int=0)) + '"}', 400),
        ("acknowledge", '{"notification_id":"not-id"}', 400),
        ("acknowledge", '{"notification_id":"a","notification_id":"b"}', 400),
        ("acknowledge", '{"notification_id":"x","owner_user_id":"y"}', 400),
    ],
)
def test_invalid_input_never_resolves_private_resources(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    operation: str,
    raw: str,
    status: int,
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        async with auth.client_for(memory, provider) as client:
            result = await client.post(
                NOTICE_PATH + "/" + operation,
                headers={**auth.SAME_ORIGIN, "Content-Type": "application/json"},
                content=raw,
            )
            assert result.status_code == status
            assert not provider.calls and not memory.calls
            factory.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("case", ["origin", "query", "insecure", "wrong_media"])
def test_ingress_is_bounded_before_private_work(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, case: str
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        headers = {**auth.SAME_ORIGIN, "Content-Type": "application/json"}
        target = NOTICE_PATH + "/read"
        if case == "origin":
            headers["Origin"] = "https://other.example.test"
        elif case == "query":
            target += "?owner=forged"
        elif case == "insecure":
            target = "http://app.example.test" + target
        else:
            headers["Content-Type"] = "text/plain"
        async with auth.client_for(memory, provider) as client:
            result = await client.post(target, headers=headers, content="{}")
            assert result.status_code == (403 if case == "origin" else 400)
            assert not provider.calls and not memory.calls
            factory.assert_not_called()

    asyncio.run(run())


def test_full_fifty_notice_page_fits_explicit_response_budget(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        page = PAGE.model_dump(mode="json")
        page["items"] = [
            {
                **NOTICE.model_dump(mode="json"),
                "notification_id": str(UUID(int=index)),
                "policy_version": "p" * 96,
            }
            for index in range(50, 0, -1)
        ]
        page["unread_count"] = 50
        page["next_cursor"] = {
            "created_at": page["items"][-1]["created_at"],
            "notification_id": page["items"][-1]["notification_id"],
        }
        factory.return_value.scalar.return_value = page
        async with auth.client_for(memory, provider) as client:
            await auth.login(client, provider)
            result = await client.post(
                NOTICE_PATH + "/read",
                headers={
                    **auth.SAME_ORIGIN,
                    "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
                },
                json={},
            )
            assert result.status_code == 200
            assert 16384 < len(result.content) < 65536
            assert len(result.json()["data"]["items"]) == 50

    asyncio.run(run())
