"""Synthetic leakage and request-count acceptance for token metadata only."""

import asyncio
import logging
import traceback
from datetime import UTC, datetime
from time import monotonic
from typing import Literal

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.authentication.password_revalidation import (
    ManagementConfiguration,
    ManagementPasswordClient,
    PasswordRevalidationUnavailable,
)

TOKEN = "synthetic-sensitive-access-token-marker"
SECRET = "synthetic-sensitive-client-secret-marker"
SUBJECT = "auth0|synthetic-private-identity-marker"
LOGGER = "game_market_intel.authentication.password_revalidation"
CONFIG = ManagementConfiguration(
    "https://synthetic.us.auth0.com/",
    "SyntheticDatabase",
    "synthetic",
    SecretStr(SECRET),
)


def token_response() -> dict[str, object]:
    return {
        "access_token": TOKEN,
        "expires_in": 86400,
        "scope": "read:users",
        "token_type": "Bearer",
    }


def user_response() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "user_id": SUBJECT,
            "identities": [
                {
                    "connection": "SyntheticDatabase",
                    "provider": "auth0",
                    "user_id": SUBJECT.removeprefix("auth0|"),
                    "isSocial": False,
                }
            ],
        },
    )


def test_success_emits_whitelisted_issuance_once_not_remaining_ttl(
    caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    caplog.set_level(logging.WARNING, logger=LOGGER)
    permits: list[str] = []
    calls: list[str] = []

    async def permit(kind: Literal["token", "user"]) -> None:
        permits.append(kind)

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        return (
            httpx.Response(200, json=token_response())
            if request.method == "POST"
            else user_response()
        )

    async def run() -> None:
        client = ManagementPasswordClient(
            CONFIG, transport=httpx.MockTransport(respond)
        )
        try:
            for _ in range(2):
                await client.observe(SUBJECT, deadline=monotonic() + 10, permit=permit)
            assert client.token_lifetime_seconds == 86400
        finally:
            client.close()
        assert client.token_lifetime_seconds is None

    before = datetime.now(UTC)
    asyncio.run(run())
    after = datetime.now(UTC)
    assert calls == ["POST", "GET", "GET"]
    assert permits == ["token", "user", "user"]
    records = [r for r in caplog.records if r.name == LOGGER]
    assert len(records) == 1
    prefix, *parts = records[0].getMessage().split()
    assert prefix == "password_revalidation_token_metadata"
    fields = dict(part.split("=", 1) for part in parts)
    assert set(fields) == {
        "purpose",
        "expires_in",
        "scope",
        "token_type",
        "requested_at",
        "received_at",
    }
    assert fields["expires_in"] == "86400"
    assert fields["scope"] == "read:users"
    assert fields["token_type"] == "Bearer"
    assert fields["purpose"] == "independent-password-check"
    assert before <= datetime.fromisoformat(fields["requested_at"]) <= after
    assert before <= datetime.fromisoformat(fields["received_at"]) <= after
    assert records[0].exc_info is None
    captured = capsys.readouterr()
    output = caplog.text + captured.out + captured.err
    for excluded in (TOKEN, SECRET, SUBJECT, "access_token", "SyntheticDatabase"):
        assert excluded not in output


@pytest.mark.parametrize(
    "failure",
    [
        "http",
        "json",
        "scope",
        "lifetime",
        "exception",
        "timeout",
        "user_http",
        "permit",
    ],
)
def test_failure_has_no_sensitive_output_or_retry(
    failure: str, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    caplog.set_level(logging.WARNING, logger=LOGGER)
    calls: list[str] = []
    permits: list[str] = []
    sensitive = TOKEN + SECRET + SUBJECT

    async def permit(kind: Literal["token", "user"]) -> None:
        permits.append(kind)
        if failure == "permit":
            raise RuntimeError(sensitive)

    async def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        if request.method == "GET" or failure == "http":
            return httpx.Response(500, text=sensitive)
        if failure == "exception":
            raise RuntimeError(sensitive)
        if failure == "timeout":
            await asyncio.Event().wait()
        if failure == "json":
            return httpx.Response(
                200, content=sensitive, headers={"content-type": "application/json"}
            )
        body = token_response()
        if failure == "scope":
            body["scope"] = sensitive
        if failure == "lifetime":
            body["expires_in"] = sensitive
        return httpx.Response(200, json=body)

    async def run() -> str:
        client = ManagementPasswordClient(
            CONFIG, transport=httpx.MockTransport(respond)
        )
        try:
            with pytest.raises(PasswordRevalidationUnavailable) as caught:
                await client.observe(
                    SUBJECT,
                    deadline=monotonic() + (0.05 if failure == "timeout" else 10),
                    permit=permit,
                )
            return "".join(traceback.format_exception(caught.value))
        finally:
            client.close()

    error_text = asyncio.run(run())
    captured = capsys.readouterr()
    output = error_text + caplog.text + captured.out + captured.err
    for excluded in (TOKEN, SECRET, SUBJECT, "access_token"):
        assert excluded not in output
    records = [r for r in caplog.records if r.name == LOGGER]
    issuance = [
        r
        for r in records
        if r.getMessage().startswith("password_revalidation_token_metadata ")
    ]
    failures = [
        r for r in records if r.getMessage().startswith("password_revalidation_failed ")
    ]
    assert len(issuance) == (1 if failure == "user_http" else 0)
    assert len(failures) == 1 and len(records) == len(issuance) + 1
    assert failures[0].exc_info is None
    metadata = dict(part.split("=", 1) for part in failures[0].getMessage().split()[1:])
    assert set(metadata) == {"stage", "reason", "status", "fields"}
    assert metadata["stage"] == ("user_read" if failure == "user_http" else "token")
    assert metadata["reason"] == (
        "http_status"
        if failure in {"http", "user_http"}
        else "timeout"
        if failure == "timeout"
        else "unavailable"
    )
    assert metadata["status"] == ("500" if failure in {"http", "user_http"} else "0")
    assert metadata["fields"] == "0"
    assert calls == (
        []
        if failure == "permit"
        else ["POST", "GET"]
        if failure == "user_http"
        else ["POST"]
    )
    assert permits == (["token", "user"] if failure == "user_http" else ["token"])
