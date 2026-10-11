"""Bounded allowance reads, previews and atomic submissions in the protected BFF."""

from __future__ import annotations

import asyncio
import json
from functools import partial
from typing import Literal, Self
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import Field, ValidationError, model_validator
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.administration_accounts import AdministrationAccountQuery
from game_market_intel.administration_allowance import AllowanceChange, AllowanceState
from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_administration_http import _response
from game_market_intel.api.bff_administration_identity import (
    AdministrationRequestDenied,
)
from game_market_intel.api.bff_auth_http import BorrowAuthenticationRuntime, _target
from game_market_intel.api.bff_research_http_common import validate_json_object
from game_market_intel.api.bff_session_runtime import canonical_origin
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
    http_origin_matches,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.administration import (
    AdministrationAccessDenied,
)

type AllowanceOperation = Literal["accounts", "read", "preview", "change"]
ALLOWANCE_PATH = "/api/v1/administration/allowance"
MAX_ALLOWANCE_BODY_BYTES = 4096


class AllowanceTarget(AdministrationRecord):
    target_user_id: UUID = Field(repr=False)

    @model_validator(mode="after")
    def check_target(self) -> Self:
        if not self.target_user_id.int:
            raise ValueError("Allowance target is invalid.")
        return self


class AllowanceSubmission(AdministrationRecord):
    state: AllowanceState = Field(repr=False)
    change: AllowanceChange = Field(repr=False)

    @model_validator(mode="after")
    def check_proposal(self) -> Self:
        # Consistency only. Current authority, actual usage and receipt replay
        # remain database decisions, never browser-asserted facts.
        self.state.preview(self.change)
        return self


async def _body(request: Request, length: int | None) -> bytes:
    data = bytearray()
    try:
        async with asyncio.timeout(common.BODY_DEADLINE_SECONDS):
            while True:
                message = await request.receive()
                if message["type"] == "http.disconnect":
                    raise ClientDisconnect()
                if message["type"] != "http.request":
                    raise common.RejectedRequest()
                chunk = message.get("body", b"")
                if (
                    type(chunk) is not bytes
                    or len(data) + len(chunk) > MAX_ALLOWANCE_BODY_BYTES
                ):
                    raise common.RejectedRequest(413)
                data.extend(chunk)
                if not message.get("more_body", False):
                    break
    except TimeoutError:
        raise common.RejectedRequest(408) from None
    if length is not None and len(data) != length:
        raise common.RejectedRequest()
    # Reuse the strict duplicate/depth/finite-number/UTF-8 parser. The smaller
    # allowance limit was already applied to each incoming chunk above.
    return json.dumps(validate_json_object(bytes(data))).encode("utf-8")


def build_administration_allowance_router(
    *, expected_origin: str, borrow_runtime: BorrowAuthenticationRuntime
) -> APIRouter:
    if not canonical_origin(expected_origin) or not callable(borrow_runtime):
        raise ValueError("Administration configuration is invalid.")
    router = APIRouter(redirect_slashes=False)

    async def execute(request: Request, operation: AllowanceOperation) -> Response:
        try:
            headers, cookies = _target(
                request, expected_origin, ALLOWANCE_PATH + "/" + operation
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
            length = common.content_length(headers, maximum=MAX_ALLOWANCE_BODY_BYTES)
            selected = common.cookie_values(
                cookies,
                str(request.scope.get("http_version", "1.1")),
                names=(common.SESSION_COOKIE_NAME,),
            )
            raw = await _body(request, length)
            target = (
                AllowanceTarget.model_validate_json(raw)
                if operation == "read"
                else None
            )
            proposal = (
                None
                if operation in ("accounts", "read")
                else AllowanceSubmission.model_validate_json(raw)
            )
            query = (
                AdministrationAccountQuery.model_validate_json(raw)
                if operation == "accounts"
                else None
            )
            async with borrow_runtime() as runtime:
                runtime.require_available()
                if runtime.config.expected_origin != expected_origin:
                    raise RuntimeError("Administration runtime is unavailable.")
                identity = runtime.administration
                if not runtime.config.administration_enabled or identity is None:
                    return _response(status=404, error="not_found")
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
                if query is not None:
                    return _response(
                        await common.await_worker(
                            partial(identity.read_accounts, metadata, query)
                        )
                    )
                if target is not None:
                    return _response(
                        await common.await_worker(
                            partial(
                                identity.read_allowance, metadata, target.target_user_id
                            )
                        )
                    )
                assert proposal is not None
                action = (
                    identity.preview_allowance
                    if operation == "preview"
                    else identity.change_allowance
                )
                return _response(
                    await common.await_worker(
                        partial(action, metadata, proposal.state, proposal.change)
                    )
                )
        except common.RejectedRequest as error:
            return _response(
                status=error.status,
                error="access_denied" if error.status == 403 else "invalid_request",
            )
        except (ValidationError, PersistenceValidationError):
            return _response(status=400, error="invalid_request")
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
            return _response(status=403, error="access_denied")
        except SessionAuthorizationRequired:
            return _response(status=401, error="authentication_required")
        except PersistenceConflictError:
            return _response(status=409, error="allowance_conflict")
        except ClientDisconnect:
            return _response(status=400, error="invalid_request")
        except Exception:
            return _response(status=503, error="service_unavailable")

    async def accounts(request: Request) -> Response:
        return await execute(request, "accounts")

    async def read(request: Request) -> Response:
        return await execute(request, "read")

    async def preview(request: Request) -> Response:
        return await execute(request, "preview")

    async def change(request: Request) -> Response:
        return await execute(request, "change")

    for operation, handler in (
        ("accounts", accounts),
        ("read", read),
        ("preview", preview),
        ("change", change),
    ):
        router.add_api_route(
            ALLOWANCE_PATH + "/" + operation,
            handler,
            methods=["POST"],
            response_model=None,
        )
    return router
