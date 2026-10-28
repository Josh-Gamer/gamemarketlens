"""Owner- and session-bound product status; no dispatch, cleanup or fee writes."""

from __future__ import annotations

import json
from dataclasses import dataclass
from uuid import UUID

from fastapi import Request
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_product_runtime import product_status_response
from game_market_intel.authentication.business_session import bind_session
from game_market_intel.authentication.current_session import (
    CurrentSessionResolution,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import http_origin_matches
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_jobs import PublicProductJob
from game_market_intel.product_reading_outcome import saved_reading_outcome
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError

PRODUCT_STATUS_PATH = "/api/v1/research-products/{request_id}"


def request_identity(request: Request) -> UUID:
    raw_id = request.path_params.get("request_id")
    try:
        identity = UUID(raw_id) if isinstance(raw_id, str) else UUID(int=0)
        if not identity.int or str(identity) != raw_id:
            raise ValueError
        return identity
    except ValueError:
        raise common.RejectedRequest() from None


def reading_outcome(
    job: PublicProductJob, attempt: ProductAttempt | None
) -> str | None:
    """Describe recorded execution, never infer full success from settled charges."""
    if (
        job.state != "partial"
        or attempt is None
        or attempt.attempt_id != job.request_id
        or attempt.original is None
        or attempt.original.report_id != job.report_id
    ):
        return None
    return saved_reading_outcome(attempt)


def evidence_refusal(
    job: PublicProductJob, attempt: ProductAttempt | None
) -> dict[str, object] | None:
    """Use an explicit bound receipt, never infer refusal from a failed job."""
    if (
        job.state != "failed"
        or job.kind != "report"
        or job.report_id is not None
        or job.cancellation_requested_at is not None
        or job.closed_at is None
        or job.execution_deadline is None
        or job.closed_at >= job.execution_deadline
        or attempt is None
        or attempt.kind != job.kind
        or attempt.attempt_id != job.request_id
        or attempt.created_at != job.execution_started_at
        or attempt.closed_at is None
        or attempt.closed_at > job.closed_at
        or attempt.original is not None
        or attempt.result is not None
        or attempt.evidence_refusal is None
        or attempt.dispatched
        or attempt.held_units
        or attempt.spent_units
    ):
        return None
    return attempt.evidence_refusal.public()


def public_job(
    job: PublicProductJob, attempt: ProductAttempt | None = None
) -> dict[str, object]:
    value = job.model_dump(mode="json")
    refusal = evidence_refusal(job, attempt)
    if refusal is not None:
        value["evidence_refusal"] = refusal
    return value


def job_status_response(
    job: PublicProductJob, attempt: ProductAttempt | None = None
) -> Response:
    outcome = reading_outcome(job, attempt)
    return _job_response(
        {
            "operation": "research_job_status",
            **public_job(job, attempt),
            "status_url": "/api/v1/research-products/" + str(job.request_id),
            **({"reading_outcome": outcome} if outcome is not None else {}),
        },
        status=200 if job.terminal else 202,
    )


def _job_response(data: dict[str, object], *, status: int = 200) -> Response:
    return Response(
        json.dumps(
            {"data": data, "warnings": [], "errors": []},
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ),
        status_code=status,
        media_type="application/json",
        headers=dict(common.SECURITY_HEADERS),
    )


@dataclass(frozen=True, slots=True, repr=False)
class ProductStatusInput:
    request_id: UUID | None
    session_cookie: str | None
    correlation_id: UUID


def metadata(
    request: Request, runtime: BffDirectResearchRuntime, *, list_jobs: bool = False
) -> ProductStatusInput:
    headers, fields = common.raw_headers(request)
    identity = None if list_jobs else request_identity(request)
    path = "/api/v1/research-products" + ("/" + str(identity) if identity else "")
    scope = request.scope
    origin = runtime.history.authentication.session.expected_origin
    host = headers.get(b"host")
    if (
        request.method != "GET"
        or scope.get("scheme") != "https"
        or scope.get("query_string", b"")
        or scope.get("root_path", "")
        or scope.get("path") != path
        or scope.get("raw_path", path.encode()) != path.encode()
        or b"content-type" in headers
        or common.content_length(headers, maximum=0) not in (None, 0)
        or host is None
        or not http_origin_matches(
            origin, origin="https://" + host, referer=None, sec_fetch_site="same-origin"
        )
    ):
        raise common.RejectedRequest()
    if not http_origin_matches(
        origin,
        origin=headers.get(b"origin"),
        referer=headers.get(b"referer"),
        sec_fetch_site=headers.get(b"sec-fetch-site"),
    ):
        raise common.RejectedRequest(403)
    cookies = common.cookie_values(
        fields,
        str(scope.get("http_version", "1.1")),
        names=(common.SESSION_COOKIE_NAME, common.TRANSACTION_COOKIE_NAME),
    )
    return ProductStatusInput(
        identity,
        cookies.get(common.SESSION_COOKIE_NAME),
        runtime.history.authentication.session.correlation_id(),
    )


def read_status(
    runtime: BffDirectResearchRuntime, value: ProductStatusInput
) -> Response:
    from game_market_intel.api.bff_report_history_http import _failure
    from game_market_intel.api.bff_research_http_common import safe_research_error

    session = runtime.history.authentication.session

    def authorize() -> SafeAuthenticatedSessionContext | Response:
        resolution = session.current_session.resolve(
            value.session_cookie,
            correlation_id=value.correlation_id,
            business_activity=False,
        )
        if type(resolution) is not CurrentSessionResolution:
            raise ValueError("Product status authentication is unavailable.")
        if resolution.outcome != "authenticated":
            return _failure(resolution.outcome, resolution.cookie_disposition)
        context = resolution.context
        if type(context) is not SafeAuthenticatedSessionContext:
            raise ValueError("Product status authentication is unavailable.")
        bind_session(context)
        return context

    before = authorize()
    if isinstance(before, Response):
        return before
    products = runtime.history.products
    if products is None:
        return safe_research_error(503, "service_unavailable")
    jobs = products.retained_jobs or products.jobs
    if value.request_id is None:
        response = _job_response(
            {
                "operation": "research_job_list",
                "available": jobs is not None,
                "jobs": (
                    [
                        public_job(
                            job,
                            products.requests.read(before.user_id, job.request_id)
                            if job.state == "failed"
                            else None,
                        )
                        for job in jobs.list(before.user_id)
                    ]
                    if jobs is not None
                    else []
                ),
            }
        )
    else:
        job = jobs.read(before.user_id, value.request_id) if jobs is not None else None
        if job is not None:
            attempt = (
                products.requests.read(before.user_id, value.request_id)
                if job.state in {"partial", "failed"}
                else None
            )
            response = job_status_response(job, attempt)
        else:
            attempt = products.requests.read(before.user_id, value.request_id)
            if attempt is None:
                raise PersistenceNotFoundError()
            response = product_status_response(attempt)
    after = authorize()
    if isinstance(after, Response):
        return after
    if (
        before.user_id != after.user_id
        or before.session_id != after.session_id
        or before.credential_digest != after.credential_digest
        or before.policy_version != after.policy_version
    ):
        return safe_research_error(401, "authentication_required", clear=True)
    return response
