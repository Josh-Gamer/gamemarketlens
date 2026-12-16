"""Protected administration HTTP wiring with synthetic signed OIDC only.

Native SQL identity and audit acceptance is owned by administration_identity_pg.
These tests cover HTTP publication and the shared real authentication pipeline.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from urllib.parse import parse_qsl, urlsplit

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.administration_access import AdministrationAccessState
from game_market_intel.administration_recovery_execution import (
    ManualRecoveryLookupFactory,
)
from game_market_intel.api.bff_administration_http import (
    ACCESS_PATH,
    REAUTHENTICATION_PATH,
)
from game_market_intel.api.bff_administration_identity import (
    AdministrationRequestDenied,
    BffAdministrationIdentity,
)
from game_market_intel.api.bff_auth_runtime import (
    BffAuthenticationHttpConfig,
    BffAuthenticationRuntime,
    build_bff_authentication_runtime,
)
from game_market_intel.storage.postgresql.administration import (
    AdministrationAccessDenied,
)

if TYPE_CHECKING:
    import test_bff_auth_api as auth
    from test_bff_auth_api import key as key
    from test_postgresql_administration import PROOF, fixture
else:
    from tests.integration import test_bff_auth_api as auth
    from tests.integration.test_bff_auth_api import key as key
    from tests.unit.test_postgresql_administration import PROOF, fixture


def enabled(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    *,
    recovery_lookup: ManualRecoveryLookupFactory | None = None,
    notifications: bool = False,
    web_accounting: bool = False,
    risk_inventory: bool = False,
    provider_health: bool = False,
    provider_disposition: bool = False,
) -> tuple[auth.AuthMemory, auth.ProtocolTransport, Mock]:
    original_config = auth.config
    original_build = build_bff_authentication_runtime
    store, factory, _ = fixture(
        notifications=notifications,
        web_accounting=web_accounting,
        risk_inventory=risk_inventory,
        provider_health=provider_health,
        provider_disposition=provider_disposition,
    )

    def config() -> BffAuthenticationHttpConfig:
        return replace(
            original_config(), password_candidate=True, administration_enabled=True
        )

    async def build(
        selected: BffAuthenticationHttpConfig, **kwargs: Any
    ) -> BffAuthenticationRuntime:
        return await original_build(
            selected,
            administration_store=store,
            administration_recovery_lookup=recovery_lookup,
            **kwargs,
        )

    monkeypatch.setattr(auth, "config", config)
    monkeypatch.setattr(auth, "build_bff_authentication_runtime", build)
    memory = auth.AuthMemory()
    return memory, auth.ProtocolTransport(key, memory), factory


@pytest.mark.parametrize("timing", ["legacy", "active", "expired"])
def test_access_wire_keeps_predecessor_and_explicit_expiry_distinct(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, timing: str
) -> None:
    async def run() -> None:
        memory, provider, _ = enabled(monkeypatch, key)
        now = datetime(2026, 10, 27, tzinfo=UTC)
        access = AdministrationAccessState(
            capabilities=("observe",),
            reauthenticated=True,
            observed_at=None if timing == "legacy" else now,
            sensitive_expires_at=(
                now + timedelta(seconds=61) if timing == "active" else None
            ),
        )
        read_access = Mock(return_value=access)
        monkeypatch.setattr(BffAdministrationIdentity, "read_access", read_access)
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            before = len(provider.calls)
            response = await client.get(ACCESS_PATH, headers=auth.SAME_ORIGIN)
            assert response.status_code == 200
            assert response.headers["cache-control"] == "no-store"
            assert "set-cookie" not in response.headers
            value = response.json()["data"]
            expected = {"capabilities", "reauthenticated", "notifications_enabled"}
            if timing != "legacy":
                expected |= {"observed_at", "sensitive_expires_at"}
                assert value["observed_at"] == "2026-10-27T00:00:00Z"
                assert value["sensitive_expires_at"] == (
                    "2026-10-27T00:01:01Z" if timing == "active" else None
                )
            assert set(value) == expected
            assert value["reauthenticated"] is True
            read_access.assert_called_once()
            assert len(provider.calls) == before

    asyncio.run(run())


def test_disabled_entry_is_absent_and_never_queries_provider(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = auth.AuthMemory()
        provider = auth.ProtocolTransport(key, memory)
        async with auth.client_for(memory, provider) as client:
            response = await client.get(ACCESS_PATH, headers=auth.SAME_ORIGIN)
            assert response.status_code == 404
            response = await client.post(
                REAUTHENTICATION_PATH, headers=auth.SAME_ORIGIN, json={}
            )
            assert response.status_code == 404
            assert not provider.calls and not memory.attempts

    asyncio.run(run())


@pytest.mark.parametrize("case", ["anonymous", "csrf_missing", "ordinary_user"])
def test_real_session_and_csrf_services_refuse_before_operator_or_provider_work(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, case: str
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        async with auth.client_for(memory, provider) as client:
            headers = dict(auth.SAME_ORIGIN)
            if case != "anonymous":
                assert (await auth.login(client, provider)).status_code == 303
                current = await auth.bootstrap(client)
                if case == "ordinary_user":
                    headers["X-GMI-CSRF"] = current["csrf_token"]
            before = (len(provider.calls), len(memory.attempts))
            response = await client.post(
                REAUTHENTICATION_PATH, headers=headers, json={}
            )
            # CSRF preflight precedes session lookup, including anonymous POSTs.
            assert response.status_code == 403
            assert response.json()["errors"] == [{"code": "access_denied"}]
            assert "set-cookie" not in response.headers
            assert response.headers["cache-control"] == "no-store"
            assert (len(provider.calls), len(memory.attempts)) == before
            factory.assert_not_called()
            if case == "anonymous":
                read = await client.get(ACCESS_PATH, headers=auth.SAME_ORIGIN)
                assert read.status_code == 401
                assert read.json()["errors"] == [{"code": "authentication_required"}]
                assert "set-cookie" not in read.headers
                factory.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize(
    "body",
    [
        {"email": "same@example.test"},
        {"user_id": str(PROOF.owner)},
        {"role": "operator_admin"},
        {"mfa": "true"},
        {"return_destination": "administration"},
    ],
)
def test_browser_cannot_supply_identity_privilege_or_destination(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, body: dict[str, str]
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        async with auth.client_for(memory, provider) as client:
            response = await client.post(
                REAUTHENTICATION_PATH, headers=auth.SAME_ORIGIN, json=body
            )
            assert response.status_code == 400
            assert not provider.calls and not memory.attempts
            factory.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("case", ["cross_origin", "query", "body", "insecure"])
def test_access_ingress_rejects_without_borrowing_private_resources(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, case: str
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        async with auth.client_for(memory, provider) as client:
            headers = dict(auth.SAME_ORIGIN)
            target = ACCESS_PATH
            body = None
            if case == "cross_origin":
                headers["Origin"] = "https://other.example.test"
            elif case == "query":
                target += "?owner=someone"
            elif case == "body":
                body = b"{}"
            else:
                target = "http://app.example.test" + target
            response = await client.request(
                "GET", target, headers=headers, content=body
            )
            assert response.status_code == (403 if case == "cross_origin" else 400)
            factory.assert_not_called()
            assert not provider.calls and not memory.calls

    asyncio.run(run())


@pytest.mark.parametrize("locale", ["en", "zh-CN", "zh-TW"])
def test_password_only_callback_is_bound_before_cookie_publication(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, locale: str
) -> None:
    async def run() -> None:
        memory, provider, _ = enabled(monkeypatch, key)
        begin = Mock()
        complete = Mock()
        monkeypatch.setattr(
            BffAdministrationIdentity, "prepare", Mock(return_value=PROOF)
        )
        monkeypatch.setattr(BffAdministrationIdentity, "begin", begin)
        monkeypatch.setattr(BffAdministrationIdentity, "complete", complete)
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            old_cookie = client.cookies.get(auth.COOKIE)
            started = await client.post(
                REAUTHENTICATION_PATH,
                headers=auth.SAME_ORIGIN,
                json={"ui_locale": locale},
            )
            assert started.status_code == 200
            parameters = dict(
                parse_qsl(urlsplit(started.json()["data"]["authorization_url"]).query)
            )
            assert parameters["max_age"] == "0" and parameters["ui_locales"] == locale
            assert "acr_values" not in parameters
            begin.assert_called_once()
            attempt = begin.call_args.args[1]
            assert memory.attempts[attempt]["return_destination"] == "administration"
            assert str(attempt) not in started.text
            query = provider.authorize(started)
            code = dict(parse_qsl(query.decode("ascii")))["code"]
            provider.codes[code]["claims"]["auth_time"] = int(memory.now.timestamp())
            response = await client.get(
                "/api/v1/auth/callback?" + query.decode("ascii"),
                headers=auth.NAVIGATION,
            )
            assert response.status_code == 303
            assert response.headers["location"] == "/administration"
            complete.assert_called_once()
            issued, material, _ = complete.call_args.args
            assert material.authorization_attempt_id == attempt
            assert material.identity.authentication_methods == ()
            assert material.identity.auth_time == int(memory.now.timestamp())
            assert issued == client.cookies.get(auth.COOKIE) and issued != old_cookie
            replay = await client.get(
                "/api/v1/auth/callback?" + query.decode("ascii"),
                headers=auth.NAVIGATION,
            )
            assert replay.status_code == 401
            complete.assert_called_once()

    asyncio.run(run())


def test_callback_grant_revocation_never_publishes_new_session_cookie(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory, provider, _ = enabled(monkeypatch, key)
        monkeypatch.setattr(
            BffAdministrationIdentity, "prepare", Mock(return_value=PROOF)
        )
        monkeypatch.setattr(BffAdministrationIdentity, "begin", Mock())
        monkeypatch.setattr(
            BffAdministrationIdentity,
            "complete",
            Mock(side_effect=AdministrationAccessDenied()),
        )
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            old_cookie = client.cookies.get(auth.COOKIE)
            started = await client.post(
                REAUTHENTICATION_PATH, headers=auth.SAME_ORIGIN, json={}
            )
            query = provider.authorize(started)
            response = await client.get(
                "/api/v1/auth/callback?" + query.decode("ascii"),
                headers=auth.NAVIGATION,
            )
            assert response.status_code == 401 and "location" not in response.headers
            assert client.cookies.get(auth.COOKIE) == old_cookie
            assert all(
                not value.startswith(auth.COOKIE + "=")
                for value in response.headers.get_list("set-cookie")
            )

    asyncio.run(run())


def test_optional_access_failure_is_local_and_preserves_existing_session(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory, provider, _ = enabled(monkeypatch, key)
        monkeypatch.setattr(
            BffAdministrationIdentity,
            "read_access",
            Mock(side_effect=AdministrationRequestDenied("access_denied")),
        )
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            response = await client.get(ACCESS_PATH, headers=auth.SAME_ORIGIN)
            assert response.status_code == 403 and "set-cookie" not in response.headers
            assert response.json()["errors"] == [{"code": "access_denied"}]
            assert (await auth.bootstrap(client))["authenticated"]

    asyncio.run(run())
