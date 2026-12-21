"""Authenticated report operations, with one owned worker per request."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, replace
from functools import partial
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_report_cursor import decode_cursor
from game_market_intel.api.bff_report_history_models import (
    MAX_DETAIL_RESPONSE_BYTES,
    MAX_LIST_RESPONSE_BYTES,
    MAX_SMALL_RESPONSE_BYTES,
    BffReportData,
    BffReportDeletedData,
    BffReportEnvelope,
    BffReportError,
    BffReportErrorCode,
    report_capacity,
    report_detail,
    report_page,
)
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_report_languages import (
    LanguageSelection,
    parse_mode,
    parse_selection,
)
from game_market_intel.api.bff_session_runtime import canonical_origin
from game_market_intel.api.request_diagnostics import refusal
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    bind_session,
)
from game_market_intel.authentication.current_session import (
    CurrentSessionResolution,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationRequestMetadata,
    http_origin_matches,
)
from game_market_intel.publication.image_layout import BodyImageSlot
from game_market_intel.publication.visual_diagnostics import visual_event
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_history_validation import (
    require_report_id,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.report_history_page import ReportHistoryCursor
from game_market_intel.storage.report_history_records import (
    AutomaticReportCommitUncertainError,
    AutomaticReportPostCommitCloseError,
    OwnedAutomaticReportDeletionResult,
)

REPORT_HISTORY_OPERATIONS = (
    ("GET", "/api/v1/reports"),
    ("GET", "/api/v1/reports/{report_id}"),
    ("GET", "/api/v1/reports/{report_id}/artifacts/{artifact_kind}"),
    ("DELETE", "/api/v1/reports/{report_id}"),
    ("POST", "/api/v1/reports/{report_id}/pdf"),
    ("POST", "/api/v1/reports/{report_id}/presentation"),
    ("GET", "/api/v1/reports/{report_id}/translation"),
    ("POST", "/api/v1/reports/{report_id}/translation"),
    ("GET", "/api/v1/reports/{report_id}/strategy"),
    ("POST", "/api/v1/reports/{report_id}/strategy"),
    ("GET", "/api/v1/reports/{report_id}/artwork"),
    ("POST", "/api/v1/reports/{report_id}/artwork"),
    ("GET", "/api/v1/reports/{report_id}/news"),
    ("GET", "/api/v1/reports/{report_id}/commercial"),
    ("POST", "/api/v1/reports/{report_id}/news/review"),
    ("POST", "/api/v1/reports/{report_id}/market-comparison"),
    ("POST", "/api/v1/quality-study"),
    ("POST", "/api/v1/quality-study/valley-quotes"),
)
_REJECTED_HEADERS = (
    b"range",
    b"if-range",
    b"if-match",
    b"if-none-match",
    b"if-modified-since",
    b"if-unmodified-since",
)
type Operation = Literal[
    "list",
    "read",
    "artifact",
    "delete",
    "pdf",
    "presentation",
    "translation_read",
    "translation_execute",
    "strategy_read",
    "strategy_execute",
    "artwork_read",
    "artwork_prepare",
    "news_read",
    "commercial_read",
    "saved_event_review",
    "market_comparison",
    "quality_study",
    "valley_quotes",
    "exact_lookup",
]
type BorrowRuntime = Callable[[], AbstractAsyncContextManager[BffReportHistoryRuntime]]


@dataclass(frozen=True, slots=True, repr=False)
class _Input:
    metadata: SessionMutationRequestMetadata
    content_length: int | None
    report_id: str | None
    artifact_kind: Literal["markdown", "json"] | None
    capacity_check: bool = False
    thumbnail: bool = False
    after: ReportHistoryCursor | None = None
    selection: LanguageSelection | None = None
    saved_image_only: bool = False
    artwork_use: Literal["web", "pdf"] | None = None
    image_section: BodyImageSlot | None = None
    original_pdf: bool = False
    reviewed_language: ReportLanguage | None = None


def _metadata(
    request: Request, runtime: BffReportHistoryRuntime, operation: Operation
) -> _Input:
    scope = request.scope
    headers, fields = common.raw_headers(request)
    query = scope.get("query_string", b"")
    capacity_check = operation == "list" and query == b"view=capacity"
    saved_image_only = operation == "presentation" and query in (
        b"read=saved",
        b"read=saved&view=thumbnail",
        b"read=saved&view=positioning",
        b"read=saved&view=experience",
    )
    thumbnail = operation == "presentation" and query in (
        b"view=thumbnail",
        b"read=saved&view=thumbnail",
    )
    image_section: BodyImageSlot | None = None
    if operation == "presentation":
        if query == b"read=saved&view=positioning":
            image_section = "positioning"
        elif query == b"read=saved&view=experience":
            image_section = "experience"
    reviewed_language: ReportLanguage | None = None
    if operation in ("read", "pdf"):
        selectors: dict[bytes, ReportLanguage] = {
            b"reviewed=en": "en",
            b"reviewed=zh-CN": "zh-CN",
            b"reviewed=zh-TW": "zh-TW",
        }
        reviewed_language = selectors.get(query)
    selection = None
    original_pdf = operation == "pdf" and query == b"view=original"
    if (
        query
        and not original_pdf
        and reviewed_language is None
        and operation in ("translation_read", "translation_execute", "pdf")
    ):
        selection = parse_selection(query, history=operation == "translation_read")
        if operation == "translation_execute" and (
            selection.revision is not None or selection.before is not None
        ):
            raise common.RejectedRequest()
    after = None
    if operation == "list" and query.startswith(b"after="):
        try:
            if len(query) > 86:
                raise ValueError
            after = decode_cursor(query[6:].decode("ascii"))
        except ValueError:
            raise common.RejectedRequest() from None
    if (
        (
            query
            and not (
                capacity_check
                or saved_image_only
                or thumbnail
                or after is not None
                or selection is not None
                or original_pdf
                or reviewed_language is not None
            )
        )
        or scope.get("scheme") != "https"
        or any(name in headers for name in _REJECTED_HEADERS)
    ):
        raise common.RejectedRequest()
    expected_origin = runtime.authentication.session.expected_origin
    host = headers.get(b"host")
    if host is None or not http_origin_matches(
        expected_origin,
        origin="https://" + host,
        referer=None,
        sec_fetch_site="same-origin",
    ):
        raise common.RejectedRequest()
    path = scope["path"]
    if (
        not path.isascii()
        or scope.get("root_path", "")
        or scope.get("raw_path", path.encode("utf-8")) != path.encode("ascii")
    ):
        raise common.RejectedRequest()
    report_id = None
    kind: Literal["markdown", "json"] | None = None
    expected_path = "/api/v1/reports"
    if operation == "exact_lookup":
        expected_path = "/api/v1/quality-study/exact-lookup"
    elif operation in ("quality_study", "valley_quotes"):
        expected_path = (
            "/api/v1/quality-study/valley-quotes"
            if operation == "valley_quotes"
            else "/api/v1/quality-study"
        )
    elif operation != "list":
        report_id = request.path_params.get("report_id")
        try:
            if type(report_id) is not str:
                raise ValueError
            require_report_id(report_id)
        except Exception:
            raise common.RejectedRequest() from None
        expected_path += "/" + report_id
    if operation == "artifact":
        supplied = request.path_params.get("artifact_kind")
        if type(supplied) is not str or supplied not in ("markdown", "json"):
            raise common.RejectedRequest()
        kind = "markdown" if supplied == "markdown" else "json"
        expected_path += "/artifacts/" + kind
    if operation == "pdf":
        expected_path += "/pdf"
    if operation == "presentation":
        expected_path += "/presentation"
    if operation in ("translation_read", "translation_execute"):
        expected_path += "/translation"
    if operation in ("strategy_read", "strategy_execute"):
        expected_path += "/strategy"
    if operation in ("artwork_read", "artwork_prepare"):
        expected_path += "/artwork"
    if operation == "news_read":
        expected_path += "/news"
    elif operation == "saved_event_review":
        expected_path += "/news/review"
    elif operation == "market_comparison":
        expected_path += "/market-comparison"
    elif operation == "commercial_read":
        expected_path += "/commercial"
    if path != expected_path:
        raise common.RejectedRequest()
    length = common.content_length(
        headers,
        maximum={
            "strategy_execute": 16_384,
            "valley_quotes": 32_768,
            "exact_lookup": 65_536,
        }.get(operation, common.MAX_BODY_BYTES),
    )
    cookies = common.cookie_values(
        fields,
        str(scope.get("http_version", "1.1")),
        names=(common.SESSION_COOKIE_NAME, common.TRANSACTION_COOKIE_NAME),
    )
    origin, referer, site = (
        headers.get(b"origin"),
        headers.get(b"referer"),
        headers.get(b"sec-fetch-site"),
    )
    if not http_origin_matches(
        expected_origin, origin=origin, referer=referer, sec_fetch_site=site
    ):
        raise common.RejectedRequest(403)
    mutation = operation in (
        "delete",
        "pdf",
        "presentation",
        "translation_execute",
        "strategy_execute",
        "artwork_prepare",
        "saved_event_review",
        "market_comparison",
        "quality_study",
        "valley_quotes",
        "exact_lookup",
    )
    if not mutation and (b"content-type" in headers or length not in (None, 0)):
        raise common.RejectedRequest()
    session = runtime.authentication.session
    metadata = SessionMutationRequestMetadata(
        method=request.method,
        origin=origin,
        referer=referer,
        sec_fetch_site=site,
        content_type=headers.get(b"content-type"),
        csrf_token=headers.get(b"x-gmi-csrf"),
        session_cookie=cookies.get(common.SESSION_COOKIE_NAME),
        correlation_id=session.correlation_id(),
    )
    if mutation and not session.mutation_guard.preflight_metadata(metadata):
        raise common.RejectedRequest(403)
    return _Input(
        metadata,
        length,
        report_id,
        kind,
        capacity_check,
        thumbnail,
        after,
        selection,
        saved_image_only,
        image_section=image_section,
        original_pdf=original_pdf,
        reviewed_language=reviewed_language,
    )


def _response(
    data: BffReportData, *, limit: int = MAX_SMALL_RESPONSE_BYTES
) -> Response:
    envelope = BffReportEnvelope(data=data)
    body = json.dumps(
        envelope.model_dump(mode="json"),
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(body) > limit:
        raise ValueError("Report response is unavailable.")
    return Response(
        body, media_type="application/json", headers=dict(common.SECURITY_HEADERS)
    )


def safe_report_error(
    status: int, code: BffReportErrorCode, *, clear: bool = False
) -> Response:
    body = (
        BffReportEnvelope(data=None, errors=(BffReportError(code=code),))
        .model_dump_json()
        .encode("utf-8")
    )
    if len(body) > MAX_SMALL_RESPONSE_BYTES:
        raise ValueError("Report error response is unavailable.")
    headers = dict(common.SECURITY_HEADERS)
    if clear:
        headers["Set-Cookie"] = common.clear_cookie(common.SESSION_COOKIE_NAME)
    return Response(
        body, status_code=status, media_type="application/json", headers=headers
    )


def _failure(outcome: str, disposition: str) -> Response:
    if outcome in (
        "anonymous",
        "invalid_session",
        "account_unavailable",
        "deletion_pending",
    ):
        response = safe_report_error(
            401, "authentication_required", clear=disposition == "clear_cookie"
        )
        return refusal(response, outcome)
    if outcome == "rejected":
        return safe_report_error(403, "forbidden", clear=disposition == "clear_cookie")
    return safe_report_error(503, "service_unavailable")


def _operation(
    runtime: BffReportHistoryRuntime,
    value: _Input,
    operation: Operation,
    cancelled: threading.Event | None = None,
) -> Response:
    # No running-loop methods here: every authentication and report UoW stays on
    # this worker, ends before the next starts, and closes before serialization.
    session = runtime.authentication.session
    metadata = value.metadata
    committed = False
    try:
        if operation in ("delete", "presentation", "artwork_prepare"):
            authorization = session.mutation_guard.authorize(
                metadata, business_activity=True
            )
            if type(authorization) is not SessionMutationAuthorizationResult:
                raise ValueError("Report authorization is unavailable.")
            authorization = replace(authorization)
            if authorization.outcome != "authorized":
                return _failure(authorization.outcome, authorization.cookie_disposition)
            context = authorization.context
        else:
            resolution = session.current_session.resolve(
                metadata.session_cookie,
                correlation_id=metadata.correlation_id,
                business_activity=(
                    not value.capacity_check and operation != "artwork_read"
                ),
            )
            if type(resolution) is not CurrentSessionResolution:
                raise ValueError("Report authentication is unavailable.")
            resolution = replace(resolution)
            if resolution.outcome != "authenticated":
                return _failure(resolution.outcome, resolution.cookie_disposition)
            context = resolution.context
        if type(context) is not SafeAuthenticatedSessionContext:
            raise ValueError("Report authentication is unavailable.")
        owner = replace(context).user_id
        bind_session(context)
        if operation == "list":
            if value.capacity_check:
                return _response(
                    report_capacity(runtime.reports.capacity(owner), owner)
                )
            return _response(
                report_page(runtime.reports.page(owner, value.after), owner),
                limit=MAX_LIST_RESPONSE_BYTES,
            )
        assert value.report_id is not None
        if operation == "delete":
            deleted = runtime.reports.delete(owner, value.report_id)
            committed = (
                type(deleted) is OwnedAutomaticReportDeletionResult
                and deleted.committed is True
            )
            if (
                not committed
                or deleted.report_id != value.report_id
                or type(deleted.outcome) is not str
                or deleted.outcome not in ("deleted", "no_op")
            ):
                raise ValueError("Report deletion result is unavailable.")
            return _response(BffReportDeletedData(report_id=value.report_id))
        detail = runtime.reports.read(owner, value.report_id)
        projected = report_detail(detail, owner, value.report_id)
        if operation == "read" and value.reviewed_language is not None:
            if runtime.strategy is None or not runtime.strategy.reviewed_reading:
                return safe_report_error(404, "report_not_found")
            edition = runtime.reports.reviewed_reading(
                owner,
                value.report_id,
                value.reviewed_language,
                detail.report_json_bytes,
            )
            payload = {
                "data": edition.model_dump(mode="json", exclude_none=True),
                "warnings": [],
                "errors": [],
            }
            return Response(
                json.dumps(payload, ensure_ascii=False).encode("utf8"),
                media_type="application/json",
                headers=dict(common.SECURITY_HEADERS),
            )
        if operation == "read":
            return _response(projected, limit=MAX_DETAIL_RESPONSE_BYTES)
        if operation in ("artwork_read", "artwork_prepare"):
            from game_market_intel.api.bff_report_artwork import artwork_response

            if type(projected.json_export) is not JointReportExport:
                return safe_report_error(404, "report_not_found")
            return artwork_response(
                runtime,
                metadata,
                context,
                detail,
                projected.json_export,
                value.artwork_use if operation == "artwork_prepare" else None,
            )
        if operation == "presentation":
            from game_market_intel.api.bff_report_presentation import (
                private_presentation,
            )

            if type(projected.json_export) is not JointReportExport:
                return safe_report_error(404, "report_not_found")
            return private_presentation(
                runtime,
                metadata,
                context,
                detail,
                projected.json_export,
                cancelled,
                thumbnail=value.thumbnail,
                saved_only=value.saved_image_only,
                section=value.image_section,
            )
        assert value.artifact_kind is not None
        markdown = value.artifact_kind == "markdown"
        content = detail.report_markdown_bytes if markdown else detail.report_json_bytes
        headers = dict(common.SECURITY_HEADERS)
        headers["Content-Type"] = (
            "text/markdown; charset=utf-8" if markdown else "application/json"
        )
        headers["Content-Disposition"] = (
            f'attachment; filename="{value.report_id}.{"md" if markdown else "json"}"'
        )
        headers["Content-Length"] = str(len(content))
        return Response(content, headers=headers)
    except AutomaticReportCommitUncertainError:
        return safe_report_error(
            503,
            "report_delete_uncertain"
            if operation == "delete"
            else "service_unavailable",
        )
    except AutomaticReportPostCommitCloseError:
        return safe_report_error(
            503,
            "report_delete_response_unavailable"
            if operation == "delete"
            else "service_unavailable",
        )
    except SessionAuthorizationRequired:
        return safe_report_error(401, "authentication_required", clear=True)
    except PersistenceNotFoundError:
        return safe_report_error(404, "report_not_found")
    except Exception as error:
        if operation == "artwork_read":
            visual_event("artwork_status", "failed", error=error)
        return safe_report_error(
            503,
            "report_delete_response_unavailable"
            if committed
            else "service_unavailable",
        )


def build_report_history_router(
    *, expected_origin: str, borrow_runtime: BorrowRuntime
) -> APIRouter:
    if not canonical_origin(expected_origin) or not callable(borrow_runtime):
        raise ValueError("BFF report router configuration is invalid.")
    router = APIRouter(redirect_slashes=False)

    def endpoint(operation: Operation) -> Callable[[Request], object]:
        async def handle(request: Request) -> Response:
            try:
                async with borrow_runtime() as runtime:
                    if (
                        type(runtime) is not BffReportHistoryRuntime
                        or runtime.config.expected_origin != expected_origin
                    ):
                        return safe_report_error(503, "service_unavailable")
                    runtime.require_available()
                    value = _metadata(request, runtime, operation)
                    if operation == "exact_lookup":
                        from .bff_lookup_http import exact_lookup

                        return await exact_lookup(
                            request, runtime, value.metadata, value.content_length
                        )
                    if operation in ("quality_study", "valley_quotes"):
                        from game_market_intel.api.bff_quality_study import (
                            quality_study_request,
                        )

                        return await quality_study_request(
                            request,
                            runtime,
                            value.metadata,
                            value.content_length,
                            valley_quotes=operation == "valley_quotes",
                        )
                    if operation == "commercial_read":
                        from game_market_intel.api.bff_commercial import (
                            commercial_request,
                        )

                        assert value.report_id is not None
                        return await commercial_request(
                            request,
                            runtime,
                            value.metadata,
                            value.report_id,
                            value.content_length,
                        )
                    if operation == "saved_event_review":
                        from game_market_intel.api.bff_news import (
                            continue_review_request,
                        )

                        assert value.report_id is not None
                        return await continue_review_request(
                            request,
                            runtime,
                            value.metadata,
                            value.report_id,
                            value.content_length,
                        )
                    if operation == "market_comparison":
                        from game_market_intel.api.bff_market_comparison import (
                            market_comparison_request,
                        )

                        assert value.report_id is not None
                        return await market_comparison_request(
                            request,
                            runtime,
                            value.metadata,
                            value.report_id,
                            value.content_length,
                        )
                    if operation == "news_read":
                        from game_market_intel.api.bff_news import news_request

                        assert value.report_id is not None
                        return await news_request(
                            request,
                            runtime,
                            value.metadata,
                            value.report_id,
                            value.content_length,
                        )
                    if operation in ("strategy_read", "strategy_execute"):
                        from game_market_intel.api.bff_strategy import strategy_request

                        assert value.report_id is not None
                        return await strategy_request(
                            request,
                            runtime,
                            value.metadata,
                            value.report_id,
                            value.content_length,
                            execute=operation == "strategy_execute",
                        )
                    body = await common.bounded_body(
                        request,
                        value.content_length,
                        mutation=operation
                        in (
                            "delete",
                            "pdf",
                            "presentation",
                            "translation_execute",
                            "artwork_prepare",
                        ),
                        fields=(
                            frozenset({"use"})
                            if operation == "artwork_prepare"
                            else frozenset(
                                {"prior_attempt", "mode"}
                                if value.selection is not None
                                else {"prior_attempt"}
                            )
                            if operation == "translation_execute"
                            else None
                        ),
                    )
                    if operation == "artwork_prepare":
                        use = body.get("use")
                        if type(use) is not str or use not in ("web", "pdf"):
                            raise common.RejectedRequest()
                        value = replace(
                            value, artwork_use="web" if use == "web" else "pdf"
                        )
                    if operation in ("translation_read", "translation_execute"):
                        from game_market_intel.api.bff_report_translation import (
                            translation_request,
                        )

                        prior = body.get("prior_attempt")
                        try:
                            parsed_prior = UUID(prior) if prior is not None else None
                            if parsed_prior is not None and str(parsed_prior) != prior:
                                raise ValueError
                        except ValueError:
                            raise common.RejectedRequest() from None
                        assert value.report_id is not None
                        return await translation_request(
                            request,
                            runtime,
                            value.metadata,
                            value.report_id,
                            execute=operation == "translation_execute",
                            prior_attempt=parsed_prior,
                            selection=value.selection,
                            mode=parse_mode(body.get("mode"))
                            if operation == "translation_execute" and value.selection
                            else None,
                        )
                    if operation == "pdf":
                        from game_market_intel.api.bff_report_pdf import download_pdf

                        assert value.report_id is not None
                        return await download_pdf(
                            request,
                            runtime,
                            value.metadata,
                            value.report_id,
                            selection=value.selection,
                            original=value.original_pdf,
                            reviewed_language=value.reviewed_language,
                        )
                    if operation == "presentation":
                        from game_market_intel.api.bff_report_presentation import (
                            prepare_presentation,
                        )

                        return await prepare_presentation(request, runtime, value)
                    return await common.await_worker(
                        partial(_operation, runtime, value, operation)
                    )
            except common.RejectedRequest as error:
                return safe_report_error(
                    error.status,
                    "forbidden" if error.status == 403 else "invalid_request",
                )
            except ClientDisconnect:
                return safe_report_error(400, "invalid_request")
            except Exception:
                return safe_report_error(503, "service_unavailable")

        return handle

    names: tuple[Operation, ...] = (
        "list",
        "read",
        "artifact",
        "delete",
        "pdf",
        "presentation",
        "translation_read",
        "translation_execute",
        "strategy_read",
        "strategy_execute",
        "artwork_read",
        "artwork_prepare",
        "news_read",
        "commercial_read",
        "saved_event_review",
        "market_comparison",
        "quality_study",
        "valley_quotes",
    )
    from game_market_intel import igdb_maintenance

    if igdb_maintenance.issuance.held():
        router.add_api_route(
            "/api/v1/quality-study/exact-lookup",
            endpoint("exact_lookup"),
            methods=["POST"],
            name="report_exact_lookup",
            response_model=None,
        )
    operations = zip(REPORT_HISTORY_OPERATIONS, names, strict=True)
    for (method, path), operation in operations:
        router.add_api_route(
            path,
            endpoint(operation),
            methods=[method],
            name="report_" + operation,
            response_model=None,
        )
    return router
