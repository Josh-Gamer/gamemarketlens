"""Bounded raw HTTP helpers and owned work shared by the two explicit BFFs."""

from __future__ import annotations

import asyncio
import json
import math
import re
import threading
from collections.abc import Awaitable, Callable
from datetime import datetime
from email.utils import format_datetime
from typing import overload

from fastapi import Request
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from game_market_intel.api.web_cache import PRIVATE_CACHE_HEADERS

MAX_HEADER_FIELDS = 128
MAX_HEADER_BYTES = 32768
MAX_COOKIE_BYTES = 8192
MAX_COOKIE_PAIRS = 128
MAX_BODY_BYTES = 1024
BODY_DEADLINE_SECONDS = 5
MAX_RESPONSE_BYTES = 16384
SESSION_COOKIE_NAME = "__Host-gmi_session"
TRANSACTION_COOKIE_NAME = "__Host-gmi_oidc_tx"
SECURITY_HEADERS = {
    **PRIVATE_CACHE_HEADERS,
    "Pragma": "no-cache",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Vary": "Cookie, Origin",
}
TOKEN_NAME = re.compile(rb"[!#$%&'*+.^_`|~0-9a-zA-Z-]+")


class RejectedRequest(Exception):
    def __init__(self, status: int = 400) -> None:
        self.status = status
        super().__init__("BFF HTTP request rejected.")


def raw_headers(request: Request) -> tuple[dict[bytes, str], list[bytes]]:
    headers = request.scope.get("headers", [])
    if (
        len(headers) > MAX_HEADER_FIELDS
        or sum(len(name) + len(value) for name, value in headers) > MAX_HEADER_BYTES
    ):
        raise RejectedRequest()
    singles: dict[bytes, str] = {}
    cookies: list[bytes] = []
    for name, value in headers:
        if (
            type(name) is not bytes
            or type(value) is not bytes
            or TOKEN_NAME.fullmatch(name) is None
            or any(byte < 32 and byte != 9 or byte > 126 for byte in value)
        ):
            raise RejectedRequest()
        key = name.lower()
        if key == b"cookie":
            cookies.append(value)
        elif key in singles:
            raise RejectedRequest()
        else:
            singles[key] = value.decode("ascii")
    if any(
        key in singles
        for key in (
            b"authorization",
            b"transfer-encoding",
            b"content-encoding",
            b"x-http-method-override",
            b"x-method-override",
            b"x-http-method",
        )
    ):
        raise RejectedRequest()
    return singles, cookies


def cookie_values(
    fields: list[bytes], http_version: str, *, names: tuple[str, ...]
) -> dict[str, str]:
    if sum(map(len, fields)) > MAX_COOKIE_BYTES or (
        http_version != "2" and len(fields) > 1
    ):
        raise RejectedRequest()
    selected: dict[str, str] = {}
    count = 0
    for value in fields:
        for pair in value.split(b";"):
            count += 1
            if count > MAX_COOKIE_PAIRS:
                raise RejectedRequest()
            name, separator, raw = pair.strip(b" \t").partition(b"=")
            if not separator or TOKEN_NAME.fullmatch(name) is None or b"," in raw:
                raise RejectedRequest()
            decoded_name = name.decode("ascii")
            if decoded_name in names:
                if decoded_name in selected:
                    raise RejectedRequest()
                selected[decoded_name] = raw.decode("ascii")
    return selected


def content_length(
    headers: dict[bytes, str], *, maximum: int = MAX_BODY_BYTES
) -> int | None:
    value = headers.get(b"content-length")
    if value is None:
        return None
    if re.fullmatch(r"0|[1-9][0-9]{0,9}", value) is None:
        raise RejectedRequest()
    length = int(value)
    if length > maximum:
        raise RejectedRequest(413)
    return length


@overload
async def bounded_body(
    request: Request,
    length: int | None,
    *,
    mutation: bool,
    fields: frozenset[str] | None = None,
) -> dict[str, str | None]: ...


@overload
async def bounded_body(
    request: Request,
    length: int | None,
    *,
    mutation: bool,
    fields: frozenset[str],
    true_field: str,
    longer_field: str | None = None,
) -> dict[str, str | bool | None]: ...


async def bounded_body(
    request: Request,
    length: int | None,
    *,
    mutation: bool,
    fields: frozenset[str] | None = None,
    true_field: str | None = None,
    longer_field: str | None = None,
) -> dict[str, str | None] | dict[str, str | bool | None]:
    collected = bytearray()
    try:
        async with asyncio.timeout(BODY_DEADLINE_SECONDS):
            while True:
                message = await request.receive()
                if message["type"] == "http.disconnect":
                    raise ClientDisconnect()
                if message["type"] != "http.request":
                    raise RejectedRequest()
                chunk = message.get("body", b"")
                if (
                    type(chunk) is not bytes
                    or len(collected) + len(chunk) > MAX_BODY_BYTES
                ):
                    raise RejectedRequest(413)
                collected.extend(chunk)
                if not message.get("more_body", False):
                    break
    except TimeoutError:
        raise RejectedRequest(408) from None
    if length is not None and len(collected) != length:
        raise RejectedRequest()
    if not mutation:
        if collected:
            raise RejectedRequest()
        return {}
    if fields is not None:

        def pairs(values: list[tuple[str, object]]) -> dict[str, str | bool | None]:
            result: dict[str, str | bool | None] = {}
            for key, value in values:
                if key not in fields or key in result:
                    raise ValueError
                if key == true_field:
                    if value is not True:
                        raise ValueError
                    result[key] = True
                elif value is None or (
                    type(value) is str
                    and len(value) <= (512 if key == longer_field else 128)
                ):
                    result[key] = value
                else:
                    raise ValueError
            return result

        try:
            parsed = json.loads(
                collected.decode("utf-8", "strict"), object_pairs_hook=pairs
            )
            if type(parsed) is not dict:
                raise ValueError
            return parsed
        except (ValueError, TypeError, UnicodeError, RecursionError):
            raise RejectedRequest() from None
    if re.fullmatch(rb"[ \t\r\n]*\{[ \t\r\n]*\}[ \t\r\n]*", collected) is None:
        raise RejectedRequest()
    return {}


def clear_cookie(name: str) -> str:
    if name not in (SESSION_COOKIE_NAME, TRANSACTION_COOKIE_NAME):
        raise ValueError("BFF Cookie is unavailable.")
    return (
        f"{name}=; Path=/; Secure; HttpOnly; SameSite=Lax; "
        "Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT"
    )


def replacement_cookie(
    name: str, value: str, expiry: datetime, completed_at: datetime
) -> str:
    if (
        name not in (SESSION_COOKIE_NAME, TRANSACTION_COOKIE_NAME)
        or type(value) is not str
        or not value
        or not value.isascii()
        or any(ord(char) < 33 or ord(char) > 126 or char in ';,"\\' for char in value)
    ):
        raise ValueError("BFF Cookie is unavailable.")
    remaining = math.floor((expiry - completed_at).total_seconds())
    if remaining <= 0:
        raise ValueError("BFF Cookie is unavailable.")
    return (
        f"{name}={value}; Path=/; Secure; HttpOnly; SameSite=Lax; "
        f"Max-Age={remaining}; Expires={format_datetime(expiry, usegmt=True)}"
    )


async def await_owned[T](
    operation: Callable[[], Awaitable[T]],
    *,
    check_cancelled: bool = True,
    on_cancel: Callable[[], None] | None = None,
) -> T:
    # Cancellation before dispatch creates no work. Shutdown always drains close.
    if check_cancelled:
        await asyncio.sleep(0)
    task = asyncio.ensure_future(operation())
    cancelled = False
    while True:
        try:
            result = await asyncio.shield(task)
            break
        except asyncio.CancelledError:
            if task.cancelled():
                raise
            if not cancelled and on_cancel is not None:
                on_cancel()
            cancelled = True
    if cancelled:
        raise asyncio.CancelledError()
    return result


async def await_worker[T](
    operation: Callable[[], T], *, on_cancel: Callable[[], None] | None = None
) -> T:
    # Signal cooperative cancellation, then keep owning the worker until it closes.
    return await await_owned(lambda: run_in_threadpool(operation), on_cancel=on_cancel)


async def await_connected_worker[T](
    request: Request, cancelled: threading.Event, operation: Callable[[], T]
) -> T:
    """Cancel private output when disconnected, and own the worker until it stops."""
    task = asyncio.create_task(await_worker(operation))

    async def observe_disconnect() -> None:
        while not task.done():
            if await request.is_disconnected():
                cancelled.set()
                return
            await asyncio.sleep(0.05)

    watcher = asyncio.create_task(observe_disconnect())
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        cancelled.set()
        await await_owned(lambda: task, check_cancelled=False)
        raise
    finally:
        cancelled.set()
        watcher.cancel()
        await asyncio.gather(watcher, return_exceptions=True)


class BffWorkerExecutor:
    async def run[T](self, operation: Callable[[], T]) -> T:
        return await await_worker(operation)
