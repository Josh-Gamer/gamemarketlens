"""Bounded ASGI input and HTTP projection for exactly six session operations."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, replace
from functools import partial
from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, Request
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_session_models import (
    BffAnonymousData,
    BffAuthenticatedData,
    BffCompletedData,
    BffError,
    BffErrorCode,
    BffInventoryData,
    BffPendingRevocationIntent,
    BffRevocationIntentData,
    BffSessionData,
    BffSessionEnvelope,
    SessionPolicy,
    inventory_summary,
    session_summary,
)
from game_market_intel.api.bff_session_runtime import (
    BffSessionRuntime,
    canonical_origin,
)
from game_market_intel.api.request_diagnostics import diagnostic_session_confirmation
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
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
from game_market_intel.authentication.session_revocation_intent import (
    RevocationIntentResult,
    RevocationPurpose,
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
    ("POST", "/api/v1/sessions/revocation-intent"),
)
_SECURITY_HEADERS = common.SECURITY_HEADERS
_CLEAR_COOKIE = (
    "__Host-gmi_session=; Path=/; Secure; HttpOnly; SameSite=Lax; "
    "Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT"
)
_TOKEN_NAME = re.compile(rb"[!#$%&'*+.^_`|~0-9a-zA-Z-]+")
_UUID_PATH = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
type Operation = Literal[
    "bootstrap",
    "inventory",
    "rotate",
    "logout",
    "revoke_other",
    "revoke_all",
    "revocation_intent",
]
type BorrowRuntime = Callable[[], AbstractAsyncContextManager[BffSessionRuntime]]


_RejectedRequest = common.RejectedRequest


@dataclass(frozen=True, slots=True, repr=False)
class _Input:
    metadata: SessionMutationRequestMetadata
    content_length: int | None
    target: UUID | None


def _cookie_value(fields: list[bytes], http_version: str) -> str | None:
    return common.cookie_values(fields, http_version, names=(SESSION_COOKIE_NAME,)).get(
        SESSION_COOKIE_NAME
    )


def _metadata(
    request: Request, runtime: BffSessionRuntime, operation: Operation
) -> _Input:
    scope = request.scope
    singles, cookies = common.raw_headers(request)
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


async def _body(
    request: Request,
    value: _Input,
    *,
    mutation: bool,
    operation: Operation = "logout",
    research_session_v2: bool = False,
) -> dict[str, str | None]:
    fields = (
        frozenset({"action", "intent_id", "purpose", "target_session_id"})
        if operation == "revocation_intent"
        else frozenset({"intent_id"})
        if research_session_v2 and operation in {"revoke_other", "revoke_all"}
        else None
    )
    return await common.bounded_body(
        request,
        value.content_length,
        mutation=mutation,
        fields=fields,
    )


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
        return safe_error_response(
            409 if action == "retain_cookie" else 401,
            "reauthentication_required",
            clear=action == "clear_cookie",
        )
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
                    session_policy=cast(
                        SessionPolicy, resolution.context.policy_version
                    ),
                    revocation_intents_enabled=runtime.research_session_v2,
                    account_email=runtime.account_email(resolution.context),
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
        cookie = common.replacement_cookie(
            SESSION_COOKIE_NAME,
            intent.session_cookie_value,
            context.absolute_expires_at,
            runtime.completed_at(),
        )
        return _response(
            BffAuthenticatedData(
                session=session_summary(context),
                csrf_token=intent.csrf_token,
                session_policy=cast(SessionPolicy, context.policy_version),
                revocation_intents_enabled=runtime.research_session_v2,
                account_email=runtime.account_email(context),
            ),
            cookie=cookie,
        )
    if operation == "revocation_intent" and type(result) is RevocationIntentResult:
        return _intent_response(result)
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


def _intent_response(result: RevocationIntentResult) -> Response:
    item = result.pending
    if result.outcome in {"pending", "empty", "cancelled"}:
        return _response(
            BffRevocationIntentData(
                outcome=cast(Literal["pending", "empty", "cancelled"], result.outcome),
                intent=None
                if item is None
                else BffPendingRevocationIntent(
                    intent_id=item.intent_id,
                    purpose=item.purpose,
                    target_session_id=item.target_session_id,
                    expires_at=item.expires_at,
                    recent_authentication=item.recent_authentication,
                ),
            )
        )
    if result.outcome == "authentication_required":
        return safe_error_response(401, "authentication_required", clear=True)
    if result.outcome == "forbidden":
        return safe_error_response(403, "forbidden")
    return _failure(result.outcome, result.cookie_disposition)


def _intent_uuid(value: str | None) -> UUID:
    if value is None or _UUID_PATH.fullmatch(value) is None:
        raise _RejectedRequest()
    return UUID(value)


def _operation(
    runtime: BffSessionRuntime,
    value: _Input,
    operation: Operation,
    payload: dict[str, str | None] | None = None,
) -> object:
    metadata = value.metadata
    payload = {} if payload is None else payload
    if operation == "revocation_intent":
        action = payload.get("action")
        if action == "read" and set(payload) == {"action"}:
            return runtime.revocation_intents.execute(metadata, action="read")
        if (
            action not in {"create", "cancel"}
            or set(payload)
            != (
                {"action", "purpose", "target_session_id"}
                | ({"intent_id"} if action == "cancel" else set())
            )
            or payload.get("purpose") not in {"revoke_other", "revoke_all"}
        ):
            raise _RejectedRequest()
        purpose = cast(RevocationPurpose, payload["purpose"])
        target = payload["target_session_id"]
        if (purpose == "revoke_other" and target is None) or (
            purpose == "revoke_all" and target is not None
        ):
            raise _RejectedRequest()
        return runtime.revocation_intents.execute(
            metadata,
            action=cast(Literal["create", "cancel"], action),
            intent_id=_intent_uuid(payload["intent_id"])
            if action == "cancel"
            else None,
            purpose=purpose,
            target_session_id=None if target is None else _intent_uuid(target),
        )
    intent_id = _intent_uuid(payload["intent_id"]) if payload else None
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
        return runtime.revocation.revoke_all_sessions(metadata, intent_id=intent_id)
    assert value.target is not None
    return runtime.revocation.revoke_other_session(
        metadata, target_session_id=value.target, intent_id=intent_id
    )


def _operate_and_project(
    runtime: BffSessionRuntime,
    value: _Input,
    operation: Operation,
    payload: dict[str, str | None],
) -> tuple[object, Response]:
    result = _operation(runtime, value, operation, payload)
    try:
        return result, _project(result, operation, runtime)
    except Exception:
        if type(result) is CurrentSessionRotationResult and result.outcome == "rotated":
            return result, safe_error_response(
                401, "reauthentication_required", clear=True
            )
        raise


async def _await_service(call: Callable[[], object]) -> object:
    return await common.await_worker(call)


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
                    payload = await _body(
                        request,
                        value,
                        mutation=operation not in ("bootstrap", "inventory"),
                        operation=operation,
                        research_session_v2=runtime.research_session_v2,
                    )
                    result, response = cast(
                        tuple[object, Response],
                        await _await_service(
                            partial(
                                _operate_and_project, runtime, value, operation, payload
                            )
                        ),
                    )
                    rotated = (
                        type(result) is CurrentSessionRotationResult
                        and result.outcome == "rotated"
                    )
                    if (
                        operation == "bootstrap"
                        and response.status_code == 200
                        and type(result) is SessionCsrfBootstrapResult
                        and result.session_resolution.outcome == "authenticated"
                    ):
                        context = result.session_resolution.context
                        assert context is not None
                        # Private same-origin receipts. Neither authorizes a request.
                        if request.scope.get("gmi.r3_owner_receipt") is True:
                            response.headers["X-GMI-R3-Owner"] = str(context.user_id)
                        relay = request.scope.get("gmi.name_wait")
                        if relay is not None and context.user_role == "user":
                            from .bff_standing_handoff import ChoiceRelay

                            if type(relay) is ChoiceRelay:
                                hint = relay.wait_hint(
                                    context.user_id,
                                    context.session_id,
                                    min(
                                        context.idle_expires_at,
                                        context.absolute_expires_at,
                                    ),
                                )
                                if hint is not None:
                                    response.headers["X-GML-Name-Wait"] = hint
                                    if relay.supports_readback(
                                        context.user_id, context.session_id
                                    ):
                                        response.headers["X-GML-Standing-Read"] = (
                                            "bound-v1"
                                        )
                                        if relay.requires_ready(
                                            context.user_id, context.session_id
                                        ):
                                            from .bff_standing_ready import READY_MODE

                                            response.headers["X-GML-Standing-Ready"] = (
                                                READY_MODE
                                            )
                    return response
            except _RejectedRequest as error:
                if operation == "revocation_intent":
                    diagnostic_session_confirmation(
                        "http_boundary",
                        "forbidden" if error.status == 403 else "invalid_request",
                    )
                return safe_error_response(
                    error.status,
                    "forbidden" if error.status == 403 else "invalid_request",
                )
            except ClientDisconnect:
                return safe_error_response(400, "invalid_request")
            except SessionAuthorizationRequired:
                return safe_error_response(401, "authentication_required", clear=True)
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
        "revocation_intent",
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
