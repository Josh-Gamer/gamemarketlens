"""Independent supplier parsing, bounded real-client MockTransport and cancellation."""

import asyncio
import json
from datetime import UTC, datetime
from decimal import Decimal
from time import monotonic
from typing import Any, Literal

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.authentication.password_revalidation import (
    AbsentPasswordObservation,
    ManagementConfiguration,
    ManagementPasswordClient,
    PasswordObservation,
    PasswordRevalidationUnavailable,
    parse_observation,
)

NOW = datetime(2026, 9, 24, 12, tzinfo=UTC)
SUBJECT = "auth0|synthetic-user"
CONNECTION = "Username-Password-Authentication"


def profile() -> dict[str, Any]:
    return {
        "user_id": SUBJECT,
        "last_password_reset": "2026-09-24T11:00:00.123456789Z",
        "identities": [
            {
                "connection": CONNECTION,
                "provider": "auth0",
                "user_id": "synthetic-user",
                "isSocial": False,
            }
        ],
    }


def config() -> ManagementConfiguration:
    return ManagementConfiguration(
        "https://synthetic.us.auth0.com/",
        CONNECTION,
        "synthetic-client",
        SecretStr("synthetic-only-client-secret"),
    )


def parse(value: dict[str, Any]) -> Any:
    return parse_observation(
        json.dumps(value).encode(),
        subject=SUBJECT,
        connection=CONNECTION,
        received_at=NOW,
    )


def test_exact_fractional_precision_and_conservative_same_second_cutoff() -> None:
    result = parse(profile())
    assert result.reset_value % 1 == Decimal("0.123456789")
    assert result.cutoff_second == int(result.reset_value) + 1
    value = profile()
    value["last_password_reset"] = "2026-09-24T11:00:00Z"
    whole = parse(value)
    assert whole.cutoff_second == whole.reset_value
    assert whole.cutoff_second < result.cutoff_second


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        0,
        True,
        "bad",
        "2026-09-24T12:00:01Z",
        "2026-09-24T11:00:00.1234567890Z",
        "2026-02-30T00:00:00Z",
    ],
)
def test_null_malformed_and_future_are_unavailable(value: object) -> None:
    payload = profile()
    payload["last_password_reset"] = value
    with pytest.raises(PasswordRevalidationUnavailable):
        parse(payload)


def test_missing_field_is_typed_without_invented_reset_or_history() -> None:
    payload = profile()
    del payload["last_password_reset"]
    observed = parse(payload)
    assert type(observed) is AbsentPasswordObservation
    assert observed.received_at == NOW and len(observed.digest) == 32
    assert not hasattr(observed, "reset_value")
    assert not hasattr(observed, "cutoff_second")


@pytest.mark.parametrize(
    "change", ["wrong_subject", "linked", "social", "connection", "metadata", "alias"]
)
def test_identity_and_top_level_field_isolation(change: str) -> None:
    value = profile()
    if change == "wrong_subject":
        value["user_id"] = "auth0|another"
    elif change == "linked":
        value["identities"].append(dict(value["identities"][0]))
    elif change == "social":
        value["identities"][0]["isSocial"] = True
    elif change == "connection":
        value["identities"][0]["connection"] = "another"
    elif change == "metadata":
        value["app_metadata"] = {
            "last_password_reset": value.pop("last_password_reset")
        }
    else:
        value["updated_at"] = value.pop("last_password_reset")
    with pytest.raises(PasswordRevalidationUnavailable):
        parse(value)


@pytest.mark.parametrize(
    "extra",
    ["phone_verified", "multifactor", "future_field", "profileData", "access_token"],
)
def test_exclusion_response_extras_fail_closed(extra: str) -> None:
    payload = profile()
    if extra in {"profileData", "access_token"}:
        payload["identities"][0][extra] = {"synthetic": True}
    else:
        payload[extra] = {"synthetic": True}
    with pytest.raises(PasswordRevalidationUnavailable):
        parse(payload)


@pytest.mark.parametrize(
    "raw",
    [
        b'{"user_id":"a","user_id":"b"}',
        b"[" * 1000,
        b" " * 8193,
        b"[]",
        b"null",
        b"\xff",
    ],
)
def test_bounded_json(raw: bytes) -> None:
    with pytest.raises(PasswordRevalidationUnavailable):
        parse_observation(raw, subject=SUBJECT, connection=CONNECTION, received_at=NOW)


@pytest.mark.parametrize(
    "issuer",
    [
        "http://synthetic.us.auth0.com/",
        "https://synthetic.us.auth0.com.evil.invalid/",
        "https://synthetic.us.auth0.com:443/",
        "https://user:password@synthetic.us.auth0.com/",
        "https://synthetic.us.auth0.com/path",
    ],
)
def test_host_configuration_is_closed(issuer: str) -> None:
    with pytest.raises(ValueError):
        ManagementConfiguration(
            issuer, CONNECTION, "client", SecretStr("synthetic-secret-123")
        )


def test_client_exact_request_token_reuse_and_cookie_isolation() -> None:
    requests: list[httpx.Request] = []
    permits: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert "cookie" not in request.headers
        if request.method == "POST":
            assert str(request.url) == "https://synthetic.us.auth0.com/oauth/token"
            payload = json.loads(request.content)
            assert payload["audience"] == "https://synthetic.us.auth0.com/api/v2/"
            assert payload["scope"] == "read:users"
            assert payload["grant_type"] == "client_credentials"
            return httpx.Response(
                200,
                json={
                    "access_token": "synthetic-access-token",
                    "expires_in": 60,
                    "scope": "read:users",
                    "token_type": "Bearer",
                },
                headers={"set-cookie": "unwanted=private; Path=/"},
            )
        assert request.url.raw_path.startswith(b"/api/v2/users/auth0%7Csynthetic-user?")
        assert dict(request.url.params) == {
            "fields": (
                "phone_number,email,email_verified,picture,username,name,nickname,"
                "created_at,app_metadata,user_metadata,last_ip,last_login,"
                "logins_count,updated_at,blocked,family_name,given_name"
            ),
            "include_fields": "false",
        }
        assert request.headers["authorization"] == "Bearer synthetic-access-token"
        return httpx.Response(200, json=profile())

    async def permit(kind: Literal["token", "user"]) -> None:
        permits.append(kind)

    async def run() -> None:
        client = ManagementPasswordClient(
            config(), transport=httpx.MockTransport(respond)
        )
        for _ in range(2):
            result = await client.observe(
                SUBJECT, deadline=monotonic() + 10, permit=permit
            )
            assert isinstance(result, PasswordObservation)
            assert Decimal("0.123456789") == result.reset_value % 1
        assert "secret" not in repr(client)

    asyncio.run(run())
    assert permits == ["token", "user", "user"]
    assert [r.method for r in requests] == ["POST", "GET", "GET"]


@pytest.mark.parametrize("status", [301, 302, 401, 403, 429, 503])
def test_no_redirect_retry_or_user_get_after_token_failure(status: int) -> None:
    calls: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        return httpx.Response(status, headers={"location": "https://other.invalid/"})

    async def permit(kind: Literal["token", "user"]) -> None:
        pass

    async def run() -> None:
        client = ManagementPasswordClient(
            config(), transport=httpx.MockTransport(respond)
        )
        with pytest.raises(PasswordRevalidationUnavailable):
            await client.observe(SUBJECT, deadline=monotonic() + 10, permit=permit)

    asyncio.run(run())
    assert calls == ["POST"]


def test_total_timeout_cancels_owned_request_without_detached_work() -> None:
    terminated: list[bool] = []

    async def respond(request: httpx.Request) -> httpx.Response:
        try:
            await asyncio.Event().wait()
        finally:
            terminated.append(True)
        raise AssertionError("unreachable")

    async def permit(kind: Literal["token", "user"]) -> None:
        pass

    async def run() -> None:
        client = ManagementPasswordClient(
            config(), transport=httpx.MockTransport(respond)
        )
        with pytest.raises(PasswordRevalidationUnavailable):
            await client.observe(SUBJECT, deadline=monotonic() + 0.05, permit=permit)
        assert terminated == [True]
        assert len(asyncio.all_tasks()) == 1

    asyncio.run(run())
