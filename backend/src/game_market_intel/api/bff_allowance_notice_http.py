"""Owner-only allowance notices; reading and acknowledgement do not grant capacity."""

from __future__ import annotations

import json
from functools import partial
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import ValidationError
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.allowance_notifications import (
    AllowanceNoticeAcknowledgement,
    AllowanceNoticeCursor,
    AllowanceNoticePage,
)
from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_auth_http import BorrowAuthenticationRuntime, _target
from game_market_intel.api.bff_session_runtime import (
    BffSessionRuntime,
    canonical_origin,
)
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
    bind_session,
)
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationRequestMetadata,
    http_origin_matches,
)
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.allowance_notifications import (
    AllowanceNoticeAccessDenied,
    PostgresqlAllowanceNotifications,
)

NOTICE_PATH = "/api/v1/account/allowance-notices"
type Operation = Literal["read", "acknowledge"]
type NoticeResult = AllowanceNoticePage | AllowanceNoticeAcknowledgement
type ErrorCode = Literal[
    "authentication_required",
    "access_denied",
    "service_unavailable",
    "invalid_request",
    "not_found",
]
# Fifty bounded notice projections can exceed the ordinary 16 KiB session reply.
MAX_NOTICE_RESPONSE_BYTES = 65536


def response(
    data: NoticeResult | None = None,
    *,
    status: int = 200,
    error: ErrorCode | None = None,
    clear_session: bool = False,
) -> Response:
    headers = dict(common.SECURITY_HEADERS)
    headers["Vary"] = "Cookie, Origin, Sec-Fetch-Site"
    if clear_session:
        headers["Set-Cookie"] = common.clear_cookie(common.SESSION_COOKIE_NAME)
    body = json.dumps(
        {
            "data": None if data is None else data.model_dump(mode="json"),
            "warnings": [],
            "errors": [] if error is None else [{"code": error}],
        },
        separators=(",", ":"),
    ).encode("utf-8")
    if len(body) > MAX_NOTICE_RESPONSE_BYTES:
        raise ValueError("Notice response is unavailable.")
    return Response(
        body, status_code=status, media_type="application/json", headers=headers
    )


def input_value(
    operation: Operation, body: dict[str, str | None]
) -> AllowanceNoticeCursor | UUID | None:
    if operation == "acknowledge":
        raw = body.get("notification_id")
        if raw is None:
            raise ValueError("Notice reference is missing.")
        value = UUID(raw)
        if not value.int or str(value) != raw:
            raise ValueError("Notice reference is invalid.")
        return value
    if not body:
        return None
    # An incomplete cursor never falls back to the first page.
    return AllowanceNoticeCursor.model_validate_json(
        json.dumps(
            {
                "created_at": body.get("before_created_at"),
                "notification_id": body.get("before_notification_id"),
            }
        )
    )


def operate(
    session: BffSessionRuntime,
    store: PostgresqlAllowanceNotifications,
    metadata: SessionMutationRequestMetadata,
    operation: Operation,
    value: AllowanceNoticeCursor | UUID | None,
) -> Response:
    with authorization_scope():
        checked = session.mutation_guard.authorize(metadata, business_activity=False)
        if type(checked) is not SessionMutationAuthorizationResult:
            raise ValueError("Notice session result is invalid.")
        checked.__post_init__()
        if checked.outcome in (
            "anonymous",
            "invalid_session",
            "account_unavailable",
            "deletion_pending",
        ):
            return response(
                status=401,
                error="authentication_required",
                clear_session=checked.cookie_disposition == "clear_cookie",
            )
        if checked.outcome == "service_unavailable":
            return response(status=503, error="service_unavailable")
        if checked.outcome != "authorized":
            return response(status=403, error="access_denied")
        context = checked.context
        if type(context) is not SafeAuthenticatedSessionContext:
            raise ValueError("Notice session context is invalid.")
        context.__post_init__()
        bind_session(context)
        if operation == "read":
            if value is not None and type(value) is not AllowanceNoticeCursor:
                raise ValueError("Notice cursor is invalid.")
            return response(store.read(value))
        if type(value) is not UUID:
            raise ValueError("Notice reference is invalid.")
        return response(store.acknowledge(value))


def build_allowance_notice_router(
    *, expected_origin: str, borrow_runtime: BorrowAuthenticationRuntime
) -> APIRouter:
    if not canonical_origin(expected_origin) or not callable(borrow_runtime):
        raise ValueError("Notice configuration is invalid.")
    router = APIRouter(redirect_slashes=False)

    async def execute(request: Request, operation: Operation) -> Response:
        try:
            headers, cookies = _target(
                request, expected_origin, NOTICE_PATH + "/" + operation
            )
            if request.scope.get("query_string", b"") or (
                headers.get(b"content-type", "").lower() != "application/json"
            ):
                raise common.RejectedRequest()
            if not http_origin_matches(
                expected_origin,
                origin=headers.get(b"origin"),
                referer=headers.get(b"referer"),
                sec_fetch_site=headers.get(b"sec-fetch-site"),
            ):
                raise common.RejectedRequest(403)
            selected = common.cookie_values(
                cookies,
                str(request.scope.get("http_version", "1.1")),
                names=(common.SESSION_COOKIE_NAME,),
            )
            body = await common.bounded_body(
                request,
                common.content_length(headers),
                mutation=True,
                fields=frozenset({"before_created_at", "before_notification_id"})
                if operation == "read"
                else frozenset({"notification_id"}),
            )
            try:
                value = input_value(operation, body)
            except ValueError:
                raise common.RejectedRequest() from None
            async with borrow_runtime() as runtime:
                runtime.require_available()
                if runtime.config.expected_origin != expected_origin:
                    raise RuntimeError("Notice runtime is unavailable.")
                store = runtime.allowance_notices
                if store is None:
                    return response(status=404, error="not_found")
                metadata = SessionMutationRequestMetadata(
                    method=request.method,
                    origin=headers.get(b"origin"),
                    referer=headers.get(b"referer"),
                    sec_fetch_site=headers.get(b"sec-fetch-site"),
                    content_type=headers.get(b"content-type"),
                    csrf_token=headers.get(b"x-gmi-csrf"),
                    session_cookie=selected.get(common.SESSION_COOKIE_NAME),
                    correlation_id=runtime.session.correlation_id(),
                )
                return await common.await_worker(
                    partial(operate, runtime.session, store, metadata, operation, value)
                )
        except common.RejectedRequest as error:
            return response(
                status=error.status,
                error="access_denied" if error.status == 403 else "invalid_request",
            )
        except (ValidationError, PersistenceValidationError, ClientDisconnect):
            return response(status=400, error="invalid_request")
        except SessionAuthorizationRequired:
            return response(status=401, error="authentication_required")
        except AllowanceNoticeAccessDenied:
            # Foreign and missing notice IDs share one refusal.
            return response(status=403, error="access_denied")
        except Exception:
            return response(status=503, error="service_unavailable")

    async def read(request: Request) -> Response:
        return await execute(request, "read")

    async def acknowledge(request: Request) -> Response:
        return await execute(request, "acknowledge")

    for operation, handler in (("read", read), ("acknowledge", acknowledge)):
        router.add_api_route(
            NOTICE_PATH + "/" + operation,
            handler,
            methods=["POST"],
            response_model=None,
        )
    return router
