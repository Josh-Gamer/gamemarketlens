"""Local, authenticated administration entry and purpose-bound reauthentication."""

from __future__ import annotations

import json
from functools import partial
from typing import Literal

from fastapi import APIRouter, Request
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.administration_access import (
    AdministrationAccessState,
    AdministrationRecord,
)
from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_administration_identity import (
    AdministrationRequestDenied,
)
from game_market_intel.api.bff_auth_admission import AuthAdmissionRejected
from game_market_intel.api.bff_auth_http import (
    BorrowAuthenticationRuntime,
    _initiate,
    _target,
)
from game_market_intel.api.bff_session_runtime import canonical_origin
from game_market_intel.api.request_diagnostics import refusal
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
    http_origin_matches,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.administration import (
    AdministrationAccessDenied,
)

ACCESS_PATH = "/api/v1/administration/access"
REAUTHENTICATION_PATH = "/api/v1/administration/reauthenticate"
ADMINISTRATION_IDENTITY_OPERATIONS = (
    ("GET", ACCESS_PATH),
    ("POST", REAUTHENTICATION_PATH),
)
type ErrorCode = Literal[
    "authentication_required",
    "access_denied",
    "service_unavailable",
    "invalid_request",
    "rate_limited",
    "reauthentication_conflict",
    "allowance_conflict",
    "incident_conflict",
    "recovery_conflict",
    "not_found",
]


def _response(
    data: AdministrationRecord | None = None,
    *,
    status: int = 200,
    error: ErrorCode | None = None,
    clear_session: bool = False,
) -> Response:
    headers = dict(common.SECURITY_HEADERS)
    headers["Vary"] = "Cookie, Origin, Sec-Fetch-Site"
    if clear_session:
        headers["Set-Cookie"] = common.clear_cookie(common.SESSION_COOKIE_NAME)
    # Before SC44, preserve the predecessor wire shape for already loaded clients.
    # An observed expiry remains explicit null; it must not become legacy timing.
    omitted = (
        {"observed_at", "sensitive_expires_at"}
        if isinstance(data, AdministrationAccessState) and data.observed_at is None
        else set()
    )
    if isinstance(data, AdministrationAccessState):
        if not data.confirmation_covers_reads:
            omitted.add("confirmation_covers_reads")
        if not data.web_accounting_enabled:
            omitted |= {"web_accounting_enabled"}
        if not data.risk_inventory_enabled:
            omitted |= {"risk_inventory_enabled"}
    body = json.dumps(
        {
            "data": (
                None if data is None else data.model_dump(mode="json", exclude=omitted)
            ),
            "warnings": [],
            "errors": [] if error is None else [{"code": error}],
        },
        separators=(",", ":"),
    )
    if len(body.encode("utf-8")) > common.MAX_RESPONSE_BYTES:
        raise ValueError("Administration response is unavailable.")
    return Response(
        body, status_code=status, media_type="application/json", headers=headers
    )


def build_administration_identity_router(
    *, expected_origin: str, borrow_runtime: BorrowAuthenticationRuntime
) -> APIRouter:
    if not canonical_origin(expected_origin) or not callable(borrow_runtime):
        raise ValueError("Administration configuration is invalid.")
    router = APIRouter(redirect_slashes=False)

    async def execute(request: Request, *, mutation: bool) -> Response:
        try:
            path = REAUTHENTICATION_PATH if mutation else ACCESS_PATH
            headers, cookies = _target(request, expected_origin, path)
            if request.scope.get("query_string", b""):
                raise common.RejectedRequest()
            if not http_origin_matches(
                expected_origin,
                origin=headers.get(b"origin"),
                referer=headers.get(b"referer"),
                sec_fetch_site=headers.get(b"sec-fetch-site"),
            ):
                raise common.RejectedRequest(403)
            length = common.content_length(headers)
            if mutation:
                if headers.get(b"content-type", "").lower() != "application/json":
                    raise common.RejectedRequest()
            elif b"content-type" in headers or length not in (None, 0):
                raise common.RejectedRequest()
            selected = common.cookie_values(
                cookies,
                str(request.scope.get("http_version", "1.1")),
                names=(common.SESSION_COOKIE_NAME,),
            )
            payload = await common.bounded_body(
                request, length, mutation=mutation, fields=frozenset({"ui_locale"})
            )
            async with borrow_runtime() as runtime:
                runtime.require_available()
                if runtime.config.expected_origin != expected_origin:
                    raise ValueError("Administration runtime is unavailable.")
                identity = runtime.administration
                if not runtime.config.administration_enabled or identity is None:
                    return _response(status=404, error="not_found")
                request_id = runtime.session.correlation_id()
                cookie = selected.get(common.SESSION_COOKIE_NAME)
                if not mutation:
                    value = await common.await_worker(
                        partial(identity.read_access, cookie, request_id)
                    )
                    return _response(value)
                metadata = SessionMutationRequestMetadata(
                    method=request.method,
                    origin=headers.get(b"origin"),
                    referer=headers.get(b"referer"),
                    sec_fetch_site=headers.get(b"sec-fetch-site"),
                    content_type=headers.get(b"content-type"),
                    csrf_token=headers.get(b"x-gmi-csrf"),
                    session_cookie=cookie,
                    correlation_id=request_id,
                )
                proof = await common.await_worker(partial(identity.prepare, metadata))
                return await common.await_owned(
                    lambda: _initiate(
                        runtime,
                        "sign_in",
                        ui_locale=payload.get("ui_locale"),
                        administration_proof=proof,
                    )
                )
        except common.RejectedRequest as error:
            return _response(
                status=error.status,
                error="access_denied" if error.status == 403 else "invalid_request",
            )
        except AdministrationRequestDenied as error:
            status = {
                "authentication_required": 401,
                "access_denied": 403,
                "service_unavailable": 503,
            }[error.code]
            return _response(
                status=status, error=error.code, clear_session=error.clear_session
            )
        except AdministrationAccessDenied:
            return refusal(
                _response(status=403, error="access_denied"), "account_denied"
            )
        except SessionAuthorizationRequired:
            return _response(status=401, error="authentication_required")
        except PersistenceConflictError:
            return refusal(
                _response(status=409, error="reauthentication_conflict"),
                "reauthentication_conflict",
            )
        except AuthAdmissionRejected as error:
            return _response(
                status=error.status,
                error="rate_limited" if error.status == 429 else "service_unavailable",
            )
        except ClientDisconnect:
            return _response(status=400, error="invalid_request")
        except Exception:
            return _response(status=503, error="service_unavailable")

    async def read(request: Request) -> Response:
        return await execute(request, mutation=False)

    async def reauthenticate(request: Request) -> Response:
        return await execute(request, mutation=True)

    router.add_api_route(ACCESS_PATH, read, methods=["GET"], response_model=None)
    router.add_api_route(
        REAUTHENTICATION_PATH, reauthenticate, methods=["POST"], response_model=None
    )
    return router
