"""Bounded JSON, session checkpoints, owned disconnect and report publication."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from functools import partial
from typing import Any, cast
from uuid import UUID

from fastapi import Request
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
    capture_envelope,
    encode_envelope,
)
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    PreparedDirectReport,
)
from game_market_intel.api.bff_report_history_models import report_summary
from game_market_intel.api.request_diagnostics import refusal
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationRequestMetadata,
    http_origin_matches,
)
from game_market_intel.research_reports.model_dispatch_scope import (
    begin_dispatch_scope,
    end_dispatch_scope,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceError,
    PersistenceNotFoundError,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportCapacityFullError,
    AutomaticReportCommitUncertainError,
    AutomaticReportOwnerUnavailableError,
    AutomaticReportPostCommitCloseError,
    OwnedAutomaticReportPublicationResult,
    OwnedAutomaticReportSummary,
)

MAX_RESEARCH_BODY_BYTES = 65_536
MAX_JSON_DEPTH = 32
MAX_JSON_NODES = 4096


@dataclass(frozen=True, slots=True, repr=False)
class _Input:
    metadata: SessionMutationRequestMetadata
    content_length: int | None
    product_request_id: UUID | None = None
    standing_action: str | None = None


def _metadata(
    request: Request,
    runtime: BffDirectResearchRuntime,
    path: str,
    limit: int = MAX_RESEARCH_BODY_BYTES,
) -> _Input:
    if limit not in (65_536, 262_144):
        raise ValueError("Invalid research body limit.")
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
        if length > limit:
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
    raw_id = headers.get(b"idempotency-key")
    product_id = None
    if raw_id is not None:
        try:
            product_id = UUID(raw_id)
            if not product_id.int or str(product_id) != raw_id:
                raise ValueError
        except ValueError:
            raise common.RejectedRequest() from None
    return _Input(metadata, length, product_id, headers.get(b"x-gml-standing-action"))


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


def validate_json_object(
    body: bytes, limit: int = MAX_RESEARCH_BODY_BYTES
) -> dict[str, Any]:
    if limit not in (65_536, 262_144):
        raise ValueError("Invalid research body limit.")
    if len(body) > limit:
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
        return cast(dict[str, Any], value)
    except (ValueError, TypeError, UnicodeError, RecursionError, KeyError):
        raise common.RejectedRequest() from None


async def read_body(
    request: Request, length: int | None, limit: int = MAX_RESEARCH_BODY_BYTES
) -> bytes:
    if limit not in (32_768, 65_536, 262_144):
        raise ValueError("Invalid research body limit.")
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
                if type(chunk) is not bytes or len(body) + len(chunk) > limit:
                    raise common.RejectedRequest(413)
                body.extend(chunk)
                if not message.get("more_body", False):
                    break
    except TimeoutError:
        raise common.RejectedRequest(408) from None
    if length is not None and length != len(body):
        raise common.RejectedRequest()
    return bytes(body)


def safe_research_error(
    status: int,
    code: ResearchErrorCode,
    *,
    clear: bool = False,
    continuation_available: bool = False,
) -> Response:
    body = encode_envelope(
        ResearchEnvelope(data=None, errors=(ResearchError(code=code),)),
        MAX_ERROR_RESPONSE_BYTES,
    )
    if continuation_available and code == "source_age_gate_required":
        projection = json.loads(body)
        projection["errors"][0]["message"] = (
            "Steam requires an age-gate action. Explicitly begin browser continuation "
            "in this application session."
        )
        body = json.dumps(projection, ensure_ascii=True, separators=(",", ":")).encode(
            "utf-8"
        )
        if len(body) > MAX_ERROR_RESPONSE_BYTES:
            raise ValueError("Error response budget exceeded.")
    headers: dict[str, str] = dict(common.SECURITY_HEADERS)
    if clear:
        headers["Set-Cookie"] = common.clear_cookie(common.SESSION_COOKIE_NAME)
    response = Response(
        body, status_code=status, media_type="application/json", headers=headers
    )
    return refusal(response, code)


def _authorization(
    runtime: BffDirectResearchRuntime,
    metadata: SessionMutationRequestMetadata,
    *,
    business_activity: bool = False,
) -> SafeAuthenticatedSessionContext | Response:
    value = runtime.history.authentication.session.mutation_guard.authorize(
        metadata, business_activity=business_activity
    )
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
        response = safe_research_error(
            401,
            "authentication_required",
            clear=result.cookie_disposition == "clear_cookie",
        )
        return refusal(response, result.outcome)
    if result.outcome == "rejected":
        return safe_research_error(403, "forbidden")
    return safe_research_error(503, "service_unavailable")


def _publish(
    runtime: BffDirectResearchRuntime,
    context: SafeAuthenticatedSessionContext,
    prepared: PreparedDirectReport,
    parent: OwnedAutomaticReportSummary | None = None,
) -> Response:
    lineage = prepared.save_request.lineage
    if parent is None:
        if (
            lineage.refinement_kind != "initial"
            or lineage.parent_report_id is not None
            or lineage.refinement_note is not None
        ):
            return safe_research_error(503, "report_result_unavailable")
    elif (
        parent.owner_user_id != context.user_id
        or lineage.refinement_kind != "rerun_same_scope"
        or lineage.parent_report_id != parent.report_id
        or lineage.refinement_note is not None
        or prepared.result.operation != parent.operation
        or prepared.save_request.operation_metadata.report_family
        != parent.report_family
    ):
        return safe_research_error(409, "continuation_unavailable")
    status: CaptureStatus
    capacity_full = False
    try:
        published = runtime.history.reports.publish(
            context.user_id, prepared.save_request
        )
    except AutomaticReportCapacityFullError:
        status, capacity_full = "conflict", True
    except AutomaticReportCommitUncertainError:
        # A real commit ambiguity never becomes a definite capacity rejection.
        status = "commit_uncertain"
    except AutomaticReportPostCommitCloseError:
        status = "committed_response_unavailable"
    except PersistenceConflictError:
        if parent is not None:
            return safe_research_error(409, "continuation_unavailable")
        status = "conflict"
    except PersistenceNotFoundError:
        return safe_research_error(
            409 if parent is not None else 401,
            "continuation_unavailable"
            if parent is not None
            else "authentication_required",
        )
    except AutomaticReportOwnerUnavailableError:
        return safe_research_error(401, "authentication_required", clear=True)
    except PersistenceError:
        # An unavailable database cannot establish publication authorization.
        # Never return the prepared private report through a save-failure fallback.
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
                or (
                    parent is None
                    and (
                        summary.parent_report_id is not None
                        or summary.generation_number != 0
                        or summary.root_report_id != summary.report_id
                    )
                )
                or (
                    parent is not None
                    and (
                        summary.parent_report_id != parent.report_id
                        or summary.generation_number != parent.generation_number + 1
                        or summary.root_report_id != parent.root_report_id
                    )
                )
            ):
                raise ValueError
            status = "saved"
        except Exception:
            return safe_research_error(503, "report_publication_response_unavailable")
    if prepared.result.operation == "research_report_joint_game_evidence_run" and (
        status != "saved"
    ):
        return safe_research_error(
            409 if capacity_full else 503,
            "report_capacity_full"
            if capacity_full
            else "report_publication_response_unavailable",
        )
    try:
        body = encode_envelope(
            capture_envelope(
                prepared.result, prepared.warnings, status, capacity_full=capacity_full
            ),
            MAX_GENERATION_RESPONSE_BYTES,
        )
        gate = runtime.controlled_research
        # Dynamic research uses owner-bound durable manifests for continuation.
        # Its bootstrap selector is not the publishing account authority.
        if (
            status == "saved"
            and parent is None
            and gate is not None
            and runtime._trial is None
        ):
            publication = prepare_automatic_report_publication(prepared.save_request)
            gate.remember_parent(
                context.user_id,
                context.session_id,
                publication.report_id,
                publication.scope_sha256,
            )
        return Response(
            body, media_type="application/json", headers=dict(common.SECURITY_HEADERS)
        )
    except Exception:
        return safe_research_error(503, "report_publication_response_unavailable")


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
    dispatched, token = begin_dispatch_scope()
    work = asyncio.ensure_future(operation())
    observer = asyncio.create_task(_watch_disconnect(request))
    try:
        done, _ = await asyncio.wait(
            (work, observer), return_when=asyncio.FIRST_COMPLETED
        )
        if observer in done:
            try:
                observer.result()
            except ClientDisconnect:
                # Lost transport is not a cancellation of already-paid work.
                # Completion authorization and publication guards still run.
                if not dispatched.is_set():
                    raise
        return await work
    finally:
        observer.cancel()
        if not work.done():
            work.cancel()

        async def drain() -> None:
            await asyncio.gather(observer, work, return_exceptions=True)

        try:
            await common.await_owned(drain, check_cancelled=False)
        finally:
            end_dispatch_scope(token)


async def completion_authorization(
    runtime: BffDirectResearchRuntime,
    metadata: SessionMutationRequestMetadata,
    context: SafeAuthenticatedSessionContext,
    *,
    queued_submission: bool = False,
) -> SafeAuthenticatedSessionContext | Response:
    authorize = partial(_authorization, runtime, metadata)
    products = runtime.history.products
    completed = (
        await products.admit(authorize)
        if queued_submission and products is not None and products.jobs is not None
        else await common.await_worker(authorize)
    )
    if isinstance(completed, Response):
        return completed
    if (
        completed.user_id,
        completed.session_id,
        completed.credential_digest,
        completed.absolute_expires_at,
        completed.policy_version,
    ) != (
        context.user_id,
        context.session_id,
        context.credential_digest,
        context.absolute_expires_at,
        context.policy_version,
    ):
        return safe_research_error(401, "authentication_required", clear=True)
    return completed
