"""Finite failure classification preserves rejection, privacy and request bounds."""

import asyncio
import json
import logging
from time import monotonic
from typing import TYPE_CHECKING, Literal

import httpx
import pytest

from game_market_intel.authentication.password_revalidation import (
    ManagementPasswordClient,
    PasswordRevalidationUnavailable,
)

if TYPE_CHECKING:
    from test_password_revalidation_metadata import (
        CONFIG,
        LOGGER,
        SECRET,
        SUBJECT,
        TOKEN,
        token_response,
        user_response,
    )
else:
    from tests.unit.test_password_revalidation_metadata import (
        CONFIG,
        LOGGER,
        SECRET,
        SUBJECT,
        TOKEN,
        token_response,
        user_response,
    )


@pytest.mark.parametrize(
    ("case", "reason", "bits"),
    [
        ("known_extras", "profile_fields", 63),
        ("unknown_key", "profile_fields", 64),
        ("identity", "identity", 0),
        ("headers", "headers", 0),
        ("body", "body", 0),
        ("transport", "transport", 0),
        ("parse", "unavailable", 0),
        ("permit", "unavailable", 0),
    ],
)
def test_user_failure_is_classified_without_private_input(
    case: str,
    reason: str,
    bits: int,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING, logger=LOGGER)
    calls: list[str] = []
    permits: list[str] = []
    private = SECRET + SUBJECT + TOKEN

    async def permit(kind: Literal["token", "user"]) -> None:
        permits.append(kind)
        if case == "permit" and kind == "user":
            raise RuntimeError(private)

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        if request.method == "POST":
            return httpx.Response(200, json=token_response())
        if case == "transport":
            raise httpx.ConnectError(private, request=request)
        if case == "headers":
            return httpx.Response(
                200, content=private, headers={"content-type": private}
            )
        if case == "body":
            return httpx.Response(
                200,
                content=private,
                headers={"content-type": "application/json", "content-length": "1"},
            )
        if case == "parse":
            return httpx.Response(
                200, content=private, headers={"content-type": "application/json"}
            )
        payload = json.loads(user_response().content)
        if case == "known_extras":
            for name in (
                "phone_verified",
                "multifactor",
                "guardian_authenticators",
                "blocked_for",
                "passkeys",
                "passwords",
            ):
                payload[name] = private
        elif case == "unknown_key":
            payload[private] = private
        elif case == "identity":
            payload["identities"][0]["user_id"] = private
        return httpx.Response(200, json=payload)

    async def run() -> None:
        client = ManagementPasswordClient(
            CONFIG, transport=httpx.MockTransport(respond)
        )
        try:
            with pytest.raises(PasswordRevalidationUnavailable):
                await client.observe(SUBJECT, deadline=monotonic() + 10, permit=permit)
        finally:
            client.close()

    asyncio.run(run())
    assert calls == (["POST"] if case == "permit" else ["POST", "GET"])
    assert permits == ["token", "user"]
    failures = [
        r
        for r in caplog.records
        if r.name == LOGGER
        and r.getMessage().startswith("password_revalidation_failed ")
    ]
    assert len(failures) == 1 and failures[0].exc_info is None
    stage = (
        "user_permit"
        if case == "permit"
        else (
            "user_parse"
            if case in {"known_extras", "unknown_key", "identity", "parse"}
            else "user_read"
        )
    )
    assert failures[0].getMessage() == (
        f"password_revalidation_failed stage={stage} reason={reason} "
        f"status=0 fields={bits}"
    )
    for secret in (SECRET, SUBJECT, TOKEN, private, "auth0.com/api", "Authorization"):
        assert secret not in caplog.text
