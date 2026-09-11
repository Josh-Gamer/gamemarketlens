"""Six bounded authenticated POSTs with completion checks and owned capture."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, replace
from functools import partial
from typing import Any, Literal, cast

from fastapi import APIRouter, Request
from pydantic import ValidationError
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_direct_research_models import (
    MAX_ERROR_RESPONSE_BYTES,
    MAX_GENERATION_RESPONSE_BYTES,
    CaptureStatus,
    ResearchEnvelope,
    ResearchError,
    ResearchErrorCode,
    ResearchWarning,
    capture_envelope,
    encode_envelope,
)
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    DirectRequest,
    PreparedDirectReport,
)
from game_market_intel.api.bff_report_history_models import report_summary
from game_market_intel.api.bff_research_admission import ResearchAdmissionRejected
from game_market_intel.api.bff_session_runtime import canonical_origin
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationRequestMetadata,
    http_origin_matches,
)
from game_market_intel.identity.game_match_models import (
    MAX_GAME_IDENTITY_MATCH_RESPONSE_BYTES,
    GameIdentityMatchResolveData,
    GameIdentityMatchResolveRequest,
)
from game_market_intel.identity.game_matches import (
    GameIdentityMatchServiceError,
    GameIdentityMatchServiceResult,
)
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportError,
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackResearchReportError,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportError,
    SelectedIgdbSteamResearchReportRequest,
)
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    SelectedIgdbWikidataResearchReportError,
    SelectedIgdbWikidataResearchReportRequest,
)
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchReportError,
    SelectedWikidataResearchReportRequest,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
)
from game_market_intel.sources.wikidata_game_profile import (
    WikidataGameProfileSourceError,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceNotFoundError,
    PersistenceValidationError,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportCommitUncertainError,
    AutomaticReportOwnerUnavailableError,
    AutomaticReportPostCommitCloseError,
    OwnedAutomaticReportPublicationResult,
)

MAX_RESEARCH_BODY_BYTES = 65_536
MAX_JSON_DEPTH = 32
MAX_JSON_NODES = 4096
type ResearchOperation = Literal[
    "search", "igdb", "wikidata", "combined", "steam", "feedback"
]
type BorrowRuntime = Callable[[], AbstractAsyncContextManager[BffDirectResearchRuntime]]
DIRECT_RESEARCH_OPERATIONS = (
    ("POST", "/api/v1/game-identities/matches/resolve"),
    ("POST", "/api/v1/research-reports/igdb-game-profile"),
    ("POST", "/api/v1/research-reports/wikidata-game-profile"),
    ("POST", "/api/v1/research-reports/igdb-wikidata-game-profile"),
    ("POST", "/api/v1/research-reports/igdb-steam-store-profile"),
    ("POST", "/api/v1/research-reports/igdb-steam-store-player-feedback"),
)
_OPERATIONS: tuple[ResearchOperation, ...] = (
    "search",
    "igdb",
    "wikidata",
    "combined",
    "steam",
    "feedback",
)
_REQUEST_TYPES: dict[
    ResearchOperation, type[GameIdentityMatchResolveRequest | DirectRequest]
] = {
    "search": GameIdentityMatchResolveRequest,
    "igdb": SelectedIgdbResearchReportRequest,
    "wikidata": SelectedWikidataResearchReportRequest,
    "combined": SelectedIgdbWikidataResearchReportRequest,
    "steam": SelectedIgdbSteamResearchReportRequest,
    "feedback": SelectedIgdbSteamResearchReportRequest,
}


@dataclass(frozen=True, slots=True, repr=False)
class _Input:
    metadata: SessionMutationRequestMetadata
    content_length: int | None


def _metadata(request: Request, runtime: BffDirectResearchRuntime, path: str) -> _Input:
    headers, fields = common.raw_headers(request)
    scope = request.scope
    expected_origin = runtime.history.authentication.session.expected_origin
    host = headers.get(b"host")
    if (
        request.method != "POST"
        or scope.get("scheme") != "https"
        or scope.get("query_string", b"")
        or scope.get("root_path", "")
        or scope.get("path") != path
        or scope.get("raw_path", path.encode()) != path.encode()
        or host is None
        or not http_origin_matches(
            expected_origin,
            origin="https://" + host,
            referer=None,
            sec_fetch_site="same-origin",
        )
    ):
        raise common.RejectedRequest()
    raw_length = headers.get(b"content-length")
    length = None
    if raw_length is not None:
        if re.fullmatch(r"0|[1-9][0-9]{0,9}", raw_length) is None:
            raise common.RejectedRequest()
        length = int(raw_length)
        if length > MAX_RESEARCH_BODY_BYTES:
            raise common.RejectedRequest(413)
    cookies = common.cookie_values(
        fields,
        str(scope.get("http_version", "1.1")),
        names=(common.SESSION_COOKIE_NAME, common.TRANSACTION_COOKIE_NAME),
    )
    session = runtime.history.authentication.session
    metadata = SessionMutationRequestMetadata(
        method="POST",
        origin=headers.get(b"origin"),
        referer=headers.get(b"referer"),
        sec_fetch_site=headers.get(b"sec-fetch-site"),
        content_type=headers.get(b"content-type"),
        csrf_token=headers.get(b"x-gmi-csrf"),
        session_cookie=cookies.get(common.SESSION_COOKIE_NAME),
        correlation_id=session.correlation_id(),
    )
    if not session.mutation_guard.preflight_metadata(metadata):
        raise common.RejectedRequest(403)
    return _Input(metadata, length)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Duplicate JSON key.")
        value[key] = item
    return value


def _reject_constant(value: str) -> Any:
    del value
    raise ValueError("Invalid JSON constant.")


def validate_json_body(
    body: bytes, operation: ResearchOperation
) -> GameIdentityMatchResolveRequest | DirectRequest:
    if len(body) > MAX_RESEARCH_BODY_BYTES:
        raise common.RejectedRequest(413)
    try:
        text = body.decode("utf-8", "strict")
        if text.startswith("\ufeff"):
            raise ValueError
        # Lexical depth bound precedes the recursive JSON decoder and Pydantic.
        depth = 0
        quoted = escaped = False
        for char in text:
            if quoted:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    quoted = False
            elif char == '"':
                quoted = True
            elif char in "[{":
                depth += 1
                if depth > MAX_JSON_DEPTH:
                    raise ValueError
            elif char in "]}":
                depth -= 1
                if depth < 0:
                    raise ValueError
        value = json.loads(
            text, object_pairs_hook=_unique_object, parse_constant=_reject_constant
        )
        if type(value) is not dict:
            raise ValueError
        pending: list[Any] = [value]
        nodes = 0
        while pending:
            item = pending.pop()
            nodes += 1
            if nodes > MAX_JSON_NODES:
                raise ValueError
            if type(item) is dict:
                for key in item:
                    key.encode("utf-8", "strict")
                pending.extend(item.values())
            elif type(item) is list:
                pending.extend(item)
            elif type(item) is str:
                item.encode("utf-8", "strict")
            elif type(item) is float:
                # Overflowing JSON numeric exponents are not finite JSON values.
                import math

                if not math.isfinite(item):
                    raise ValueError
        # JSON-mode validation preserves the existing tuple/array contracts.
        return _REQUEST_TYPES[operation].model_validate_json(body, strict=True)
    except (ValueError, TypeError, UnicodeError, RecursionError, KeyError):
        raise common.RejectedRequest() from None


async def read_research_body(
    request: Request, length: int | None, operation: ResearchOperation
) -> GameIdentityMatchResolveRequest | DirectRequest:
    body = bytearray()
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
                    or len(body) + len(chunk) > MAX_RESEARCH_BODY_BYTES
                ):
                    raise common.RejectedRequest(413)
                body.extend(chunk)
                if not message.get("more_body", False):
                    break
    except TimeoutError:
        raise common.RejectedRequest(408) from None
    if length is not None and length != len(body):
        raise common.RejectedRequest()
    return validate_json_body(bytes(body), operation)


def safe_research_error(
    status: int, code: ResearchErrorCode, *, clear: bool = False
) -> Response:
    body = encode_envelope(
        ResearchEnvelope(data=None, errors=(ResearchError(code=code),)),
        MAX_ERROR_RESPONSE_BYTES,
    )
    headers = dict(common.SECURITY_HEADERS)
    if clear:
        headers["Set-Cookie"] = common.clear_cookie(common.SESSION_COOKIE_NAME)
    return Response(
        body, status_code=status, media_type="application/json", headers=headers
    )


def _authorization(
    runtime: BffDirectResearchRuntime, metadata: SessionMutationRequestMetadata
) -> SafeAuthenticatedSessionContext | Response:
    value = runtime.history.authentication.session.mutation_guard.authorize(metadata)
    if type(value) is not SessionMutationAuthorizationResult:
        return safe_research_error(503, "service_unavailable")
    result = replace(value)
    if result.outcome == "authorized":
        if type(result.context) is not SafeAuthenticatedSessionContext:
            return safe_research_error(503, "service_unavailable")
        return replace(result.context)
    if result.outcome in (
        "anonymous",
        "invalid_session",
        "account_unavailable",
        "deletion_pending",
    ):
        return safe_research_error(
            401,
            "authentication_required",
            clear=result.cookie_disposition == "clear_cookie",
        )
    if result.outcome == "rejected":
        return safe_research_error(403, "forbidden")
    return safe_research_error(503, "service_unavailable")


def _publish(
    runtime: BffDirectResearchRuntime,
    context: SafeAuthenticatedSessionContext,
    prepared: PreparedDirectReport,
) -> Response:
    status: CaptureStatus
    try:
        published = runtime.history.reports.publish(
            context.user_id, prepared.save_request
        )
    except AutomaticReportCommitUncertainError:
        status = "commit_uncertain"
    except AutomaticReportPostCommitCloseError:
        status = "committed_response_unavailable"
    except PersistenceConflictError:
        status = "conflict"
    except (PersistenceNotFoundError, AutomaticReportOwnerUnavailableError):
        return safe_research_error(401, "authentication_required")
    except PersistenceValidationError:
        return safe_research_error(503, "report_result_unavailable")
    except Exception:
        status = "save_unavailable"
    else:
        try:
            if (
                type(published) is not OwnedAutomaticReportPublicationResult
                or published.committed is not True
            ):
                raise ValueError
            if published.outcome not in ("created", "replayed"):
                raise ValueError
            summary = report_summary(published.report, context.user_id)
            if (
                summary.report_id != prepared.result.run_metadata.report_id
                or summary.operation != prepared.result.operation
                or summary.report_family
                != prepared.save_request.operation_metadata.report_family
                or summary.generated_at != prepared.result.run_metadata.generated_at
                or summary.parent_report_id is not None
                or summary.generation_number != 0
            ):
                raise ValueError
            status = "saved"
        except Exception:
            return safe_research_error(503, "report_publication_response_unavailable")
    try:
        body = encode_envelope(
            capture_envelope(prepared.result, prepared.warnings, status),
            MAX_GENERATION_RESPONSE_BYTES,
        )
        return Response(
            body, media_type="application/json", headers=dict(common.SECURITY_HEADERS)
        )
    except Exception:
        return safe_research_error(503, "report_publication_response_unavailable")


async def _operation(
    runtime: BffDirectResearchRuntime,
    value: _Input,
    operation: ResearchOperation,
    request: GameIdentityMatchResolveRequest | DirectRequest,
) -> Response:
    context = await common.await_worker(
        partial(_authorization, runtime, value.metadata)
    )
    if isinstance(context, Response):
        return context
    with runtime.admission.admit("search" if operation == "search" else "generation"):
        try:
            await asyncio.sleep(0)
            if operation == "search":
                assert type(request) is GameIdentityMatchResolveRequest
                found = await runtime.identity.resolve(request)
                if type(found) is not GameIdentityMatchServiceResult:
                    raise ValueError
                data = GameIdentityMatchResolveData.model_validate_json(
                    found.data.model_dump_json(), strict=True
                )
                envelope = ResearchEnvelope(
                    data=data,
                    warnings=tuple(
                        ResearchWarning(code=w.category, message=w.message)
                        for w in found.warnings
                    ),
                )
                body = encode_envelope(envelope, MAX_GAME_IDENTITY_MATCH_RESPONSE_BYTES)
                prepared = None
            else:
                prepared = await runtime.generate(
                    operation, cast(DirectRequest, request)
                )
            # This is a second real authorization, after all source/model work and
            # its UoWs have closed. A different session cannot take over the result.
            completed = await common.await_worker(
                partial(_authorization, runtime, value.metadata)
            )
            if isinstance(completed, Response):
                return completed
            if (completed.user_id, completed.session_id) != (
                context.user_id,
                context.session_id,
            ):
                return safe_research_error(403, "forbidden")
            if prepared is None:
                return Response(
                    body,
                    media_type="application/json",
                    headers=dict(common.SECURITY_HEADERS),
                )
            # Worker dispatch checks cancellation before starting the publication.
            # Once started, commit and close settle before the admission slot releases.
            return await common.await_worker(
                partial(_publish, runtime, context, prepared)
            )
        except Exception as error:
            return _service_failure(error)


async def _watch_disconnect(request: Request) -> None:
    # Exactly one receive owner after the entire request body has been read.
    # No polling loop, buffered stream, unbounded queue or assumed disconnect.
    message = await request.receive()
    if message["type"] != "http.disconnect":
        raise common.RejectedRequest()
    raise ClientDisconnect()


async def _with_disconnect(
    request: Request, operation: Callable[[], Awaitable[Response]]
) -> Response:
    work = asyncio.ensure_future(operation())
    observer = asyncio.create_task(_watch_disconnect(request))
    try:
        done, _ = await asyncio.wait(
            (work, observer), return_when=asyncio.FIRST_COMPLETED
        )
        if observer in done:
            observer.result()
        return await work
    finally:
        observer.cancel()
        if not work.done():
            work.cancel()

        async def drain() -> None:
            await asyncio.gather(observer, work, return_exceptions=True)

        await common.await_owned(drain, check_cancelled=False)


def _service_failure(error: Exception) -> Response:
    if isinstance(
        error,
        (
            GameIdentityMatchServiceError,
            SelectedIgdbResearchReportError,
            SelectedWikidataResearchReportError,
            SelectedIgdbWikidataResearchReportError,
            SelectedIgdbSteamResearchReportError,
            SelectedIgdbSteamPlayerFeedbackResearchReportError,
            IgdbGameProfileSourceError,
            WikidataGameProfileSourceError,
            SteamStoreProductPageError,
        ),
    ):
        category = error.category
        if category == "source_age_gate_required":
            return safe_research_error(409, "source_age_gate_required")
        if category in ("source_identity_mismatch", "research_report_input"):
            return safe_research_error(409, "source_identity_mismatch")
        if category in ("identity_busy", "research_report_busy"):
            return safe_research_error(409, "research_busy")
        if category == "source_timeout":
            return safe_research_error(504, "source_timeout")
        if category == "source_rate_limited":
            return safe_research_error(503, "source_rate_limited")
        return safe_research_error(503, "source_unavailable")
    if isinstance(
        error,
        (
            ResearchReportPipelineError,
            ValidationError,
            PersistenceValidationError,
            ValueError,
        ),
    ):
        return safe_research_error(503, "report_result_unavailable")
    return safe_research_error(503, "service_unavailable")


def build_direct_research_router(
    *, expected_origin: str, borrow_runtime: BorrowRuntime
) -> APIRouter:
    if not canonical_origin(expected_origin) or not callable(borrow_runtime):
        raise ValueError("BFF direct research router configuration is invalid.")
    router = APIRouter(redirect_slashes=False)

    def endpoint(
        operation: ResearchOperation, path: str
    ) -> Callable[[Request], Awaitable[Response]]:
        async def handle(request: Request) -> Response:
            try:
                async with borrow_runtime() as runtime:
                    if (
                        type(runtime) is not BffDirectResearchRuntime
                        or runtime.history.config.expected_origin != expected_origin
                    ):
                        return safe_research_error(503, "service_unavailable")
                    runtime.require_available()
                    value = _metadata(request, runtime, path)
                    selected = await read_research_body(
                        request, value.content_length, operation
                    )
                    return await _with_disconnect(
                        request,
                        partial(_operation, runtime, value, operation, selected),
                    )
            except common.RejectedRequest as error:
                return safe_research_error(
                    error.status,
                    "forbidden" if error.status == 403 else "invalid_request",
                )
            except ClientDisconnect:
                return safe_research_error(400, "invalid_request")
            except ResearchAdmissionRejected as error:
                return safe_research_error(
                    error.status,
                    "research_rate_limited"
                    if error.status == 429
                    else "service_unavailable",
                )
            except Exception as error:
                return _service_failure(error)

        return handle

    for (method, path), operation in zip(
        DIRECT_RESEARCH_OPERATIONS, _OPERATIONS, strict=True
    ):
        router.add_api_route(
            path,
            endpoint(operation, path),
            methods=[method],
            name="direct_research_" + operation,
            response_model=None,
        )
    return router
