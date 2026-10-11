"""Password-check errors retain their meaning without widening sign-in authority."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import SecretStr

from game_market_intel.api.bff_auth_http import callback_failure
from game_market_intel.api.callback_password_copy import callback_language
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.oidc_handoff import (
    OidcAuthenticationHandoffOutcome,
)
from game_market_intel.authentication.password_revalidation import (
    ManagementPasswordClient,
    PasswordEvidenceUnavailable,
    PasswordRevalidationUnavailable,
    parse_observation,
)
from game_market_intel.storage.auth import (
    VerifiedSelfRegistrationActivationRequest,
    VerifiedSelfRegistrationActivationResult,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)

if TYPE_CHECKING:
    from test_bff_auth_api import (
        COOKIE,
        NAVIGATION,
        SAME_ORIGIN,
        TX,
        AuthMemory,
        AuthUow,
        ProtocolTransport,
        client_for,
        login,
    )
    from test_bff_auth_api import key as key
    from test_oidc_handoff import _Harness, _projection, _request
    from test_password_revalidation import CONNECTION, SUBJECT, config, profile
else:
    from tests.integration.test_bff_auth_api import (
        COOKIE,
        NAVIGATION,
        SAME_ORIGIN,
        TX,
        AuthMemory,
        AuthUow,
        ProtocolTransport,
        client_for,
        login,
    )
    from tests.integration.test_bff_auth_api import key as key
    from tests.unit.test_oidc_handoff import _Harness, _projection, _request
    from tests.unit.test_password_revalidation import (
        CONNECTION,
        SUBJECT,
        config,
        profile,
    )


@pytest.mark.parametrize(
    "case",
    [
        "absent_false",
        "numeric_false",
        "null",
        "zero",
        "unknown",
        "timeout",
        "confirm_false",
        "old_schema",
        "accepted",
        "cancelled",
        "expired",
    ],
)
def test_only_explicit_unaccepted_absence_has_recovery_guidance(case: str) -> None:
    now = datetime.now(UTC)
    value = profile()
    if case != "numeric_false":
        del value["last_password_reset"]
    observed = parse_observation(
        json.dumps(value).encode(),
        subject=SUBJECT,
        connection=CONNECTION,
        received_at=now,
    )
    client = Mock(spec=ManagementPasswordClient)
    client.observe = AsyncMock(return_value=observed)
    gateway = PasswordRevalidationGateway(
        SecretStr(
            "postgresql+psycopg://check:synthetic@localhost/task?sslmode=disable"
        ),
        config(),
        client,
    )
    completed = False

    async def command(sql: str, values: tuple[object, ...]) -> object:
        nonlocal completed
        if "claim_" in sql:
            return dict(
                outcome="claimed",
                subject=SUBJECT,
                issuer=config().issuer,
                started_at=now.isoformat(),
                deadline=(now + timedelta(seconds=10)).isoformat(),
                valid_until=(now + timedelta(seconds=600)).isoformat(),
                absence_enabled=case != "old_schema",
            )
        if "complete_" in sql:
            completed = True
            if case == "timeout":
                raise TimeoutError()
            if case == "unknown":
                raise PasswordRevalidationUnavailable()
            if case == "cancelled":
                raise asyncio.CancelledError()
            return {
                "null": None,
                "zero": 0,
                "confirm_false": True,
                "accepted": True,
            }.get(case, False)
        assert "confirm_" in sql
        return case != "confirm_false"

    # Model elapsed time without sleeping or changing any production deadline.
    def clock() -> float:
        return 1000.0 if case == "expired" and completed else 0.0

    mocked = AsyncMock(side_effect=command)
    with (
        patch.object(gateway, "_command", mocked),
        patch(
            "game_market_intel.storage.postgresql.password_revalidation_gateway.monotonic",
            clock,
        ),
    ):
        if case == "accepted":
            asyncio.run(gateway.ensure_async(uuid4()))
        elif case == "cancelled":
            with pytest.raises(asyncio.CancelledError):
                asyncio.run(gateway.ensure_async(uuid4()))
        else:
            with pytest.raises(PasswordRevalidationUnavailable) as raised:
                asyncio.run(gateway.ensure_async(uuid4()))
            expected = (
                PasswordEvidenceUnavailable
                if case == "absent_false"
                else PasswordRevalidationUnavailable
            )
            assert type(raised.value) is expected
    statements = [str(call.args[0]) for call in mocked.call_args_list]
    assert sum("complete_" in sql for sql in statements) == int(case != "old_schema")
    assert sum("confirm_" in sql for sql in statements) == int(
        case in ("confirm_false", "accepted")
    )
    client.observe.assert_awaited_once()
    gateway.close()


@pytest.mark.parametrize("intent", ["sign_in", "sign_up"])
@pytest.mark.parametrize(
    "error,outcome",
    [
        (PasswordEvidenceUnavailable(), "password_evidence_unavailable"),
        (PasswordRevalidationUnavailable(), "password_verification_unavailable"),
        (RuntimeError("private SQL"), "service_unavailable"),
        (SessionAuthorizationRequired(), "restart_required"),
    ],
)
def test_handoff_keeps_typed_failure_and_no_credential(
    intent: Literal["sign_in", "sign_up"],
    error: Exception,
    outcome: str,
) -> None:
    harness = _Harness(projection=_projection(), gateway_error=error)
    result = harness.service().complete_handoff(_request(intent))
    assert result.outcome.value == outcome
    assert result.session_credential_intent is None
    assert result.return_destination is None
    assert harness.auth_uow.commits == 0
    assert harness.auth_uow.implicit_rollbacks == 1


@pytest.mark.parametrize(
    "error,outcome",
    [
        (PasswordEvidenceUnavailable(), "password_evidence_unavailable"),
        (PasswordRevalidationUnavailable(), "password_verification_unavailable"),
        (RuntimeError("private completion"), "service_unavailable"),
        (SessionAuthorizationRequired(), "restart_required"),
    ],
)
def test_first_binding_completion_failure_never_issues_a_session(
    error: Exception,
    outcome: str,
) -> None:
    calls = 0

    def activation(request: object) -> object:
        nonlocal calls
        assert isinstance(request, VerifiedSelfRegistrationActivationRequest)
        calls += 1
        if calls == 2:
            raise error
        return VerifiedSelfRegistrationActivationResult(
            "binding_ready",
            request.authorization_attempt_id,
            request.user_id,
            request.external_identity_id,
            None,
            request.observed_at,
            None,
            None,
            None,
            False,
        )

    harness = _Harness(result_factory=activation)
    result = harness.service().complete_handoff(_request("sign_up"))
    assert result.outcome.value == outcome
    assert result.session_credential_intent is None
    assert result.return_destination is None
    assert calls == 2 and harness.auth_factory_calls == 2
    # The lawful first binding was committed; no second commit or automatic retry.
    assert harness.auth_uow.commits == 1
    assert len(harness.gateway.sign_in_requests) == 0


def test_ambiguous_uow_close_overrides_evidence_diagnosis() -> None:
    harness = _Harness(
        projection=_projection(),
        gateway_error=PasswordEvidenceUnavailable(),
        auth_close_error=RuntimeError("private close"),
    )
    result = harness.service().complete_handoff(_request("sign_in"))
    assert result.outcome is OidcAuthenticationHandoffOutcome.SERVICE_UNAVAILABLE
    assert result.session_credential_intent is None


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("kind", ["evidence", "dependency", "generic", "denied"])
def test_real_callback_path_classifies_after_valid_identity_only(
    key: rsa.RSAPrivateKey,
    language: str,
    kind: str,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    errors = {
        "evidence": PasswordEvidenceUnavailable(),
        "dependency": PasswordRevalidationUnavailable(),
        "generic": RuntimeError("private SQL"),
        "denied": SessionAuthorizationRequired(),
    }
    titles = {
        "en": (
            "Password safety could not be confirmed",
            "Password safety check temporarily unavailable",
        ),
        "zh-CN": ("暂时无法确认密码安全状态", "密码安全校验暂不可用"),
        "zh-TW": ("暫時無法確認密碼安全狀態", "密碼安全校驗暫時無法使用"),
    }

    def refused(self: AuthUow, request: Any) -> Any:
        raise errors[kind]

    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            assert (await login(client, provider)).status_code == 303
            previous = client.cookies.get(COOKIE)
            before = len(memory.rows)
            monkeypatch.setattr(
                AuthUow,
                "sign_in_existing_binding_and_issue_application_session",
                refused,
            )
            started = await client.post(
                "/api/v1/auth/sign-in", headers=SAME_ORIGIN, json={}
            )
            query = provider.authorize(started).decode()
            headers = NAVIGATION | {"accept-language": language}
            response = await client.get(
                "/api/v1/auth/callback?" + query, headers=headers
            )
            assert response.status_code == (401 if kind == "denied" else 503)
            assert client.cookies.get(COOKIE) == previous
            assert len(memory.rows) == before and memory.active == 0
            assert len(response.headers.get_list("set-cookie")) == 1
            assert TX not in client.cookies and "location" not in response.headers
            assert response.headers["cache-control"] == "no-store"
            assert response.headers["referrer-policy"] == "no-referrer"
            assert "default-src 'none'" in response.headers["content-security-policy"]
            if kind in ("evidence", "dependency"):
                assert titles[language][int(kind == "dependency")] in response.text
                assert f'lang="{language}"' in response.text
                assert '<a href="/login">' in response.text
                assert "Accept-Language" in response.headers["vary"]
            else:
                assert titles[language][0] not in response.text
                assert '<a href="/">' in response.text
            assert "<script" not in response.text and "<form" not in response.text
            assert "synthetic-code" not in response.text
            replay = await client.get("/api/v1/auth/callback?" + query, headers=headers)
            assert replay.status_code == 401 and provider.token_count == 2
            assert len(memory.rows) == before
        assert "private SQL" not in caplog.text and "synthetic-code" not in caplog.text
        assert "auth0|" not in caplog.text
        if kind in ("evidence", "dependency"):
            assert "callback_password_check_incomplete reason=password_" in caplog.text

    asyncio.run(run())


@pytest.mark.parametrize(
    "header,expected",
    [
        (None, "en"),
        ("fr", "en"),
        ("zh-CN;q=0,en;q=1", "en"),
        ("en;q=0.5,zh-TW;q=0.9", "zh-TW"),
        ("zh-Hant", "zh-TW"),
        ("zh-Hans", "zh-CN"),
        ("zh;q=NaN,en", "en"),
        ("zh;q=bogus", "en"),
        ("zh;q=2", "en"),
        ("zh;extra=x", "en"),
        ("x" * 513, "en"),
        ('"><script>bad</script>', "en"),
    ],
)
def test_closed_browser_language(header: str | None, expected: str) -> None:
    assert callback_language(header) == expected


def test_generic_errors_keep_existing_behavior_and_no_reset_instruction() -> None:
    for status in (401, 503):
        body = bytes(callback_failure(status).body).decode()
        assert "Forgot password" not in body and 'href="/login"' not in body
    with pytest.raises(ValueError):
        callback_failure(401, password_evidence=True)
