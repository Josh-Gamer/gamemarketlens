from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from starlette.requests import Request
from starlette.types import Message, Scope

from game_market_intel.api.bff_http_common import (
    SESSION_COOKIE_NAME,
    TRANSACTION_COOKIE_NAME,
    RejectedRequest,
    bounded_body,
    cookie_values,
    replacement_cookie,
)


def test_cookie_budgets_and_segment_order() -> None:
    names = (SESSION_COOKIE_NAME, TRANSACTION_COOKIE_NAME)
    for fields in ([b"x=" + b"a" * 8191], [b"; ".join([b"a=b"] * 129)]):
        with pytest.raises(RejectedRequest):
            cookie_values(fields, "2", names=names)
    fields = [b"a=b"] * 126 + [
        (SESSION_COOKIE_NAME + "=first").encode(),
        (TRANSACTION_COOKIE_NAME + "=second").encode(),
    ]
    assert list(cookie_values(fields, "2", names=names).values()) == ["first", "second"]
    with pytest.raises(RejectedRequest):
        cookie_values(fields, "1.1", names=names)


def test_cookie_lifetime_uses_remaining_floor_and_rejects_expired() -> None:
    now = datetime(2026, 9, 11, tzinfo=UTC)
    expiry = now + timedelta(minutes=8)
    cookie = replacement_cookie(
        TRANSACTION_COOKIE_NAME,
        "synthetic-value",
        expiry,
        now + timedelta(microseconds=1),
    )
    assert "Max-Age=479" in cookie and "Expires=Fri, 11 Sep 2026 00:08:00 GMT" in cookie
    for completed in (expiry, expiry + timedelta(seconds=1)):
        with pytest.raises(ValueError):
            replacement_cookie(
                TRANSACTION_COOKIE_NAME, "synthetic-value", expiry, completed
            )
    for value in ("bad;name", "bad\r\nname", '"quoted"', "nonascii-\u2603"):
        with pytest.raises(ValueError):
            replacement_cookie(SESSION_COOKIE_NAME, value, expiry, now)


def test_body_deadline_terminates_unfinished_receive() -> None:
    async def run() -> None:
        scope: Scope = {"type": "http", "method": "POST", "path": "/", "headers": []}

        async def receive() -> Message:
            await asyncio.Event().wait()
            raise AssertionError("Unfinished body unexpectedly completed.")

        request = Request(scope, receive)
        with pytest.raises(RejectedRequest) as caught:
            await bounded_body(request, None, mutation=True)
        assert caught.value.status == 408

    asyncio.run(run())
