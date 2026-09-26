"""Absent-field observations remain closed across the real HTTP client and gateway."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from time import monotonic
from typing import TYPE_CHECKING, Any, Literal
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.authentication.password_revalidation import (
    AbsentPasswordObservation,
    ManagementPasswordClient,
    PasswordRevalidationUnavailable,
    parse_observation,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)

if TYPE_CHECKING:
    from test_password_revalidation import CONNECTION, NOW, SUBJECT, config, profile
else:
    from tests.unit.test_password_revalidation import (
        CONNECTION,
        NOW,
        SUBJECT,
        config,
        profile,
    )


def absent() -> dict[str, Any]:
    value = profile()
    del value["last_password_reset"]
    return value


@pytest.mark.parametrize(
    "case",
    [
        "subject",
        "connection",
        "provider",
        "multiple",
        "social",
        "metadata",
        "extra",
        "nested_extra",
        "empty_identity",
        "null_identity",
        "false",
        "null",
        "empty",
        "zero",
        "bad",
        "duplicate",
        "truncated",
        "oversized",
    ],
)
def test_absence_does_not_relax_identity_or_json(case: str) -> None:
    value = absent()
    if case == "subject":
        value["user_id"] = "auth0|other"
    elif case == "connection":
        value["identities"][0]["connection"] = "other"
    elif case == "provider":
        value["identities"][0]["provider"] = "custom"
    elif case == "multiple":
        value["identities"].append(dict(value["identities"][0]))
    elif case == "social":
        value["identities"][0]["isSocial"] = True
    elif case == "metadata":
        value["app_metadata"] = {"last_password_reset": "fake"}
    elif case == "extra":
        value["future_field"] = True
    elif case == "nested_extra":
        value["identities"][0]["profileData"] = {}
    elif case == "empty_identity":
        value["identities"] = []
    elif case == "null_identity":
        value["identities"] = None
    elif case in {"false", "null", "empty", "zero", "bad"}:
        value["last_password_reset"] = {
            "false": False,
            "null": None,
            "empty": "",
            "zero": 0,
            "bad": "bad",
        }[case]
    raw = json.dumps(value).encode()
    if case == "duplicate":
        raw = raw[:-1] + b',"user_id":"auth0|synthetic-user"}'
    elif case == "truncated":
        raw = raw[:-1]
    elif case == "oversized":
        raw += b" " * 8193
    with pytest.raises(PasswordRevalidationUnavailable):
        parse_observation(raw, subject=SUBJECT, connection=CONNECTION, received_at=NOW)


@pytest.mark.parametrize(
    "headers",
    [
        {"content-type": "text/html"},
        {"content-length": "1"},
        {"content-length": "9000"},
        {"content-length": "-1"},
        {"content-length": "12, 12"},
        {"content-encoding": "gzip"},
        {"transfer-encoding": "chunked"},
        {"transfer-encoding": "invalid"},
    ],
)
def test_ambiguous_http_body_never_becomes_absence(headers: dict[str, str]) -> None:
    async def permit(kind: Literal["token", "user"]) -> None:
        pass

    def respond(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(
                200,
                json=dict(
                    access_token="synthetic-long-token",
                    expires_in=60,
                    scope="read:users",
                    token_type="Bearer",
                ),
            )
        return httpx.Response(200, json=absent(), headers=headers)

    async def run() -> None:
        client = ManagementPasswordClient(
            config(), transport=httpx.MockTransport(respond)
        )
        with pytest.raises(PasswordRevalidationUnavailable):
            await client.observe(SUBJECT, deadline=monotonic() + 10, permit=permit)
        client.close()

    asyncio.run(run())


@pytest.mark.parametrize("adopted", [None, False, True])
def test_old_schema_never_receives_null_wire_and_new_schema_requires_confirm(
    adopted: bool | None,
) -> None:
    calls: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        if request.method == "POST":
            return httpx.Response(
                200,
                json=dict(
                    access_token="synthetic-long-token",
                    expires_in=60,
                    scope="read:users",
                    token_type="Bearer",
                ),
            )
        return httpx.Response(200, json=absent())

    gateway = PasswordRevalidationGateway(
        SecretStr(
            "postgresql+psycopg://checker:synthetic@localhost/task?sslmode=disable"
        ),
        config(),
        ManagementPasswordClient(config(), transport=httpx.MockTransport(respond)),
    )
    now = datetime.now(UTC)
    claim: dict[str, Any] = dict(
        outcome="claimed",
        subject=SUBJECT,
        issuer=config().issuer,
        started_at=now.isoformat(),
        deadline=(now + timedelta(seconds=10)).isoformat(),
        valid_until=(now + timedelta(seconds=600)).isoformat(),
    )
    if adopted is not None:
        claim["absence_enabled"] = adopted

    async def command(sql: str, values: tuple[object, ...]) -> object:
        if "claim_" in sql:
            return claim
        if "permit_" in sql:
            kind = values[1]
            return {
                "outcome": "allowed",
                "kind": kind,
                "used": 1,
                "limit": 24 if kind == "token" else 3000,
                "alerts": [],
            }
        if "complete_" in sql:
            assert values[1:4] == (None, None, None)
            assert isinstance(values[4], datetime) and isinstance(values[5], bytes)
            return True
        assert "confirm_" in sql
        return True

    mocked = AsyncMock(side_effect=command)
    with patch.object(gateway, "_command", mocked):
        if adopted:
            asyncio.run(gateway.ensure_async(uuid4()))
        else:
            with pytest.raises(PasswordRevalidationUnavailable):
                asyncio.run(gateway.ensure_async(uuid4()))
    statements = [str(call.args[0]) for call in mocked.call_args_list]
    assert sum("complete_" in q for q in statements) == int(adopted is True)
    assert sum("confirm_" in q for q in statements) == int(adopted is True)
    assert calls == ["POST", "GET"]
    gateway.close()


def test_repeated_absence_parser_is_not_a_timestamp_or_provider_history_claim() -> None:
    one = parse_observation(
        json.dumps(absent()).encode(),
        subject=SUBJECT,
        connection=CONNECTION,
        received_at=NOW,
    )
    assert isinstance(one, AbsentPasswordObservation)
    assert one.received_at == NOW and len(one.digest) == 32
    assert not hasattr(one, "reset_text")
