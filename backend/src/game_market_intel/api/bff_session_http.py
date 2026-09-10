"""Bounded ASGI input and HTTP projection for exactly six session operations."""

from __future__ import annotations

import asyncio
import json
import math
import re
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, replace
from email.utils import format_datetime
from functools import partial
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.api.bff_session_models import (
    BffAnonymousData,
    BffAuthenticatedData,
    BffCompletedData,
    BffError,
    BffErrorCode,
    BffInventoryData,
    BffSessionData,
    BffSessionEnvelope,
    inventory_summary,
    session_summary,
)
from game_market_intel.api.bff_session_runtime import (
    BffSessionRuntime,
    canonical_origin,
)
from game_market_intel.authentication.csrf import SessionCsrfBootstrapResult
from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
    http_origin_matches,
)
from game_market_intel.authentication.session_client_metadata import (
    SafeBrowserClientMetadata,
)
from game_market_intel.authentication.session_inventory import OwnSessionInventoryResult
from game_market_intel.authentication.session_revocation import (
    AllSessionsRevocationResult,
    CurrentSessionRevocationResult,
    OtherSessionRevocationResult,
)
from game_market_intel.authentication.session_rotation import (
    CurrentSessionRotationResult,
)

MAX_HEADER_FIELDS = 128
MAX_HEADER_BYTES = 32768
MAX_COOKIE_BYTES = 8192
MAX_COOKIE_PAIRS = 128
MAX_BODY_BYTES = 1024
BODY_DEADLINE_SECONDS = 5
MAX_RESPONSE_BYTES = 16384
SESSION_COOKIE_NAME = "__Host-gmi_session"
SESSION_OPERATIONS = (
    ("GET", "/api/v1/session"),
    ("GET", "/api/v1/sessions"),
    ("POST", "/api/v1/session/rotate"),
    ("POST", "/api/v1/auth/logout"),
    ("DELETE", "/api/v1/sessions/{session_id}"),
    ("POST", "/api/v1/sessions/revoke-all"),
)
_SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Vary": "Cookie, Origin",
}
_CLEAR_COOKIE = (
    "__Host-gmi_session=; Path=/; Secure; HttpOnly; SameSite=Lax; "
    "Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT"
)
_TOKEN_NAME = re.compile(rb"[!#$%&'*+.^_`|~0-9a-zA-Z-]+")
_UUID_PATH = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
type Operation = Literal[
    "bootstrap", "inventory", "rotate", "logout", "revoke_other", "revoke_all"
]
type BorrowRuntime = Callable[[], AbstractAsyncContextManager[BffSessionRuntime]]


class _RejectedRequest(Exception):
    def __init__(self, status: int = 400) -> None:
        self.status = status
        super().__init__("Session HTTP request rejected.")


@dataclass(frozen=True, slots=True, repr=False)
class _Input:
    metadata: SessionMutationRequestMetadata
    content_length: int | None
    target: UUID | None


def _cookie_value(fields: list[bytes], http_version: str) -> str | None:
    if sum(map(len, fields)) > MAX_COOKIE_BYTES or (
        http_version != "2" and len(fields) > 1
    ):
        raise _RejectedRequest()
    selected: str | None = None
    found = False
    count = 0
    for value in fields:
        for pair in value.split(b";"):
            count += 1
            if count > MAX_COOKIE_PAIRS:
                raise _RejectedRequest()
            pair = pair.strip(b" \t")
            name, separator, raw = pair.partition(b"=")
            if not separator or _TOKEN_NAME.fullmatch(name) is None or b"," in raw:
                raise _RejectedRequest()
            if name == SESSION_COOKIE_NAME.encode("ascii"):
                if found:
                    raise _RejectedRequest()
                found = True
                selected = raw.decode("ascii")
    return selected


def _metadata(
    request: Request, runtime: BffSessionRuntime, operation: Operation
) -> _Input:
    scope = request.scope
    headers = scope.get("headers", [])
    if (
        len(headers) > MAX_HEADER_FIELDS
        or sum(len(name) + len(value) for name, value in headers) > MAX_HEADER_BYTES
    ):
        raise _RejectedRequest()
    singles: dict[bytes, str] = {}
    cookies: list[bytes] = []
    for name, value in headers:
        if (
            type(name) is not bytes
            or type(value) is not bytes
            or _TOKEN_NAME.fullmatch(name) is None
            or any(byte < 32 and byte != 9 or byte > 126 for byte in value)
        ):
            raise _RejectedRequest()
        key = name.lower()
        if key == b"cookie":
            cookies.append(value)
        elif key in singles:
            raise _RejectedRequest()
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
        raise _RejectedRequest()
    if scope.get("query_string", b"") or scope.get("scheme") != "https":
        raise _RejectedRequest()
    host = singles.get(b"host")
    if host is None or not http_origin_matches(
        runtime.expected_origin,
        origin="https://" + host,
        referer=None,
        sec_fetch_site="same-origin",
    ):
        raise _RejectedRequest()
    path = scope["path"]
    if not path.isascii():
        raise _RejectedRequest()
    if scope.get("root_path", "") or scope.get(
        "raw_path", path.encode("utf-8")
    ) != path.encode("ascii"):
        raise _RejectedRequest()
    target = None
    if operation == "revoke_other":
        target_text = request.path_params.get("session_id")
        if type(target_text) is not str or _UUID_PATH.fullmatch(target_text) is None:
            raise _RejectedRequest()
        target = UUID(target_text)
    length_text = singles.get(b"content-length")
    length = None
    if length_text is not None:
        if re.fullmatch(r"0|[1-9][0-9]{0,9}", length_text) is None:
            raise _RejectedRequest()
        length = int(length_text)
        if length > MAX_BODY_BYTES:
            raise _RejectedRequest(413)
    cookie = _cookie_value(cookies, str(scope.get("http_version", "1.1")))
    origin = singles.get(b"origin")
    referer = singles.get(b"referer")
    site = singles.get(b"sec-fetch-site")
    if not http_origin_matches(
        runtime.expected_origin, origin=origin, referer=referer, sec_fetch_site=site
    ):
        raise _RejectedRequest(403)
    if operation in ("bootstrap", "inventory") and (
        b"content-type" in singles or length not in (None, 0)
    ):
        raise _RejectedRequest()
    metadata = SessionMutationRequestMetadata(
        method=request.method,
        origin=origin,
        referer=referer,
        sec_fetch_site=site,
        content_type=singles.get(b"content-type"),
        csrf_token=singles.get(b"x-gmi-csrf"),
        session_cookie=cookie,
        correlation_id=runtime.correlation_id(),
    )
    if operation not in (
        "bootstrap",
        "inventory",
    ) and not runtime.mutation_guard.preflight_metadata(metadata):
        raise _RejectedRequest(403)
    return _Input(metadata, length, target)


async def _body(request: Request, value: _Input, *, mutation: bool) -> None:
    collected = bytearray()
    try:
        async with asyncio.timeout(BODY_DEADLINE_SECONDS):
            while True:
                message = await request.receive()
                if message["type"] == "http.disconnect":
                    raise ClientDisconnect()
                if message["type"] != "http.request":
                    raise _RejectedRequest()
                chunk = message.get("body", b"")
                if (
                    type(chunk) is not bytes
                    or len(collected) + len(chunk) > MAX_BODY_BYTES
                ):
                    raise _RejectedRequest(413)
                collected.extend(chunk)
                if not message.get("more_body", False):
                    break
    except TimeoutError:
        raise _RejectedRequest(408) from None
    if value.content_length is not None and len(collected) != value.content_length:
        raise _RejectedRequest()
    if not mutation:
        if collected:
            raise _RejectedRequest()
        return
    # The accepted language is exactly an empty object with JSON whitespace.
    # No generic JSON parser can silently coerce duplicates, NaN, BOM or Unicode.
    if re.fullmatch(rb"[ \t\r\n]*\{[ \t\r\n]*\}[ \t\r\n]*", collected) is None:
        raise _RejectedRequest()


def _response(
    data: BffSessionData | None,
    *,
    status: int = 200,
    error: BffErrorCode | None = None,
    cookie: str | None = None,
) -> Response:
    envelope = BffSessionEnvelope(
        data=data, errors=() if error is None else (BffError(code=error),)
    )
    body = json.dumps(
        envelope.model_dump(mode="json"),
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(body) > MAX_RESPONSE_BYTES:
        raise ValueError("Session response is unavailable.")
    headers = dict(_SECURITY_HEADERS)
    if cookie is not None:
        if not cookie.isascii() or "\r" in cookie or "\n" in cookie:
            raise ValueError("Session response is unavailable.")
        headers["Set-Cookie"] = cookie
    return Response(
        body, status_code=status, media_type="application/json", headers=headers
    )


def safe_error_response(
    status: int, code: BffErrorCode, *, clear: bool = False
) -> Response:
    # Independent bounded fallback also works if normal response projection fails.
    body = (
        BffSessionEnvelope(data=None, errors=(BffError(code=code),))
        .model_dump_json()
        .encode("utf-8")
    )
    headers = dict(_SECURITY_HEADERS)
    if clear:
        headers["Set-Cookie"] = _CLEAR_COOKIE
    return Response(
        body, status_code=status, media_type="application/json", headers=headers
    )


def _failure(outcome: str, action: str) -> Response:
    if outcome in (
        "anonymous",
        "invalid_session",
        "account_unavailable",
        "deletion_pending",
    ):
        return safe_error_response(
            401, "authentication_required", clear=action == "clear_cookie"
        )
    if outcome == "rejected":
        return safe_error_response(403, "forbidden")
    if outcome == "reauthentication_required":
        return safe_error_response(401, "reauthentication_required", clear=True)
    return safe_error_response(503, "service_unavailable")


def _project(
    result: object, operation: Operation, runtime: BffSessionRuntime
) -> Response:
    if operation == "bootstrap":
        if type(result) is not SessionCsrfBootstrapResult:
            raise ValueError("Session result is invalid.")
        result = replace(result, session_resolution=replace(result.session_resolution))
        resolution = result.session_resolution
        if resolution.outcome == "authenticated":
            assert resolution.context is not None and result.csrf_token is not None
            return _response(
                BffAuthenticatedData(
                    session=session_summary(replace(resolution.context)),
                    csrf_token=result.csrf_token,
                )
            )
        if resolution.outcome == "service_unavailable":
            return _failure(resolution.outcome, resolution.cookie_disposition)
        return _response(
            BffAnonymousData(),
            cookie=_CLEAR_COOKIE
            if resolution.cookie_disposition == "clear_cookie"
            else None,
        )
    if operation == "inventory":
        if type(result) is not OwnSessionInventoryResult:
            raise ValueError("Session result is invalid.")
        result = replace(result)
        if result.outcome == "available":
            return _response(
                BffInventoryData(
                    sessions=tuple(
                        inventory_summary(replace(item)) for item in result.sessions
                    )
                )
            )
        return _failure(result.outcome, result.cookie_disposition)
    if operation == "rotate":
        if type(result) is not CurrentSessionRotationResult:
            raise ValueError("Session result is invalid.")
        result = replace(result)
        if result.outcome != "rotated":
            return _failure(result.outcome, result.cookie_action)
        assert result.context is not None and result.replacement_intent is not None
        context = replace(result.context)
        intent = replace(result.replacement_intent)
        remaining = math.floor(
            (context.absolute_expires_at - runtime.completed_at()).total_seconds()
        )
        if remaining <= 0:
            raise ValueError("Session response is unavailable.")
        cookie = (
            f"{SESSION_COOKIE_NAME}={intent.session_cookie_value}; Path=/; "
            "Secure; HttpOnly; SameSite=Lax; "
            f"Max-Age={remaining}; "
            f"Expires={format_datetime(context.absolute_expires_at, usegmt=True)}"
        )
        return _response(
            BffAuthenticatedData(
                session=session_summary(context), csrf_token=intent.csrf_token
            ),
            cookie=cookie,
        )
    if operation == "logout" and type(result) is CurrentSessionRevocationResult:
        result = replace(result)
    elif operation == "revoke_other" and type(result) is OtherSessionRevocationResult:
        result = replace(result)
    elif operation == "revoke_all" and type(result) is AllSessionsRevocationResult:
        result = replace(result)
    else:
        raise ValueError("Session result is invalid.")
    if result.outcome == "revoked":
        return _response(
            BffCompletedData(operation=operation),
            cookie=_CLEAR_COOKIE
            if result.cookie_disposition == "clear_cookie"
            else None,
        )
    return _failure(result.outcome, result.cookie_disposition)


def _operation(
    runtime: BffSessionRuntime, value: _Input, operation: Operation
) -> object:
    metadata = value.metadata
    if operation == "bootstrap":
        return runtime.bootstrap.bootstrap(
            metadata.session_cookie, correlation_id=metadata.correlation_id
        )
    if operation == "inventory":
        return runtime.inventory.list_active_sessions(
            metadata.session_cookie, correlation_id=metadata.correlation_id
        )
    if operation == "rotate":
        return runtime.rotation.rotate_current_session(
            metadata, client_metadata=SafeBrowserClientMetadata(None, None)
        )
    if operation == "logout":
        return runtime.revocation.revoke_current_session(metadata)
    if operation == "revoke_all":
        return runtime.revocation.revoke_all_sessions(metadata)
    assert value.target is not None
    return runtime.revocation.revoke_other_session(
        metadata, target_session_id=value.target
    )


async def _await_service(call: Callable[[], object]) -> object:
    # Check cancellation before scheduling; after dispatch keep the worker owned.
    await asyncio.sleep(0)
    task = asyncio.create_task(run_in_threadpool(call))
    cancelled = False
    while True:
        try:
            result = await asyncio.shield(task)
            break
        except asyncio.CancelledError:
            if task.cancelled():
                raise
            cancelled = True
    if cancelled:
        raise asyncio.CancelledError()
    return result


def build_bff_session_router(
    *, expected_origin: str, borrow_runtime: BorrowRuntime
) -> APIRouter:
    if not canonical_origin(expected_origin) or not callable(borrow_runtime):
        raise ValueError("BFF session router configuration is invalid.")
    router = APIRouter(redirect_slashes=False)

    def endpoint(operation: Operation) -> Callable[[Request], object]:
        async def handle(request: Request) -> Response:
            rotated = False
            try:
                async with borrow_runtime() as runtime:
                    if (
                        type(runtime) is not BffSessionRuntime
                        or runtime.expected_origin != expected_origin
                    ):
                        return safe_error_response(503, "service_unavailable")
                    value = _metadata(request, runtime, operation)
                    await _body(
                        request,
                        value,
                        mutation=operation not in ("bootstrap", "inventory"),
                    )
                    result = await _await_service(
                        partial(_operation, runtime, value, operation)
                    )
                    rotated = (
                        type(result) is CurrentSessionRotationResult
                        and result.outcome == "rotated"
                    )
                    return _project(result, operation, runtime)
            except _RejectedRequest as error:
                return safe_error_response(
                    error.status,
                    "forbidden" if error.status == 403 else "invalid_request",
                )
            except ClientDisconnect:
                return safe_error_response(400, "invalid_request")
            except Exception:
                if rotated:
                    return safe_error_response(
                        401, "reauthentication_required", clear=True
                    )
                return safe_error_response(503, "service_unavailable")

        return handle

    names: tuple[Operation, ...] = (
        "bootstrap",
        "inventory",
        "rotate",
        "logout",
        "revoke_other",
        "revoke_all",
    )
    for (method, path), operation in zip(SESSION_OPERATIONS, names, strict=True):
        router.add_api_route(
            path,
            endpoint(operation),
            methods=[method],
            name=operation,
            response_model=None,
        )
    return router
