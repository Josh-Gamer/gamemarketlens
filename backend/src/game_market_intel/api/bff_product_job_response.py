"""Explicit durable acceptance/refusal envelopes; no guessed server outcome."""

from __future__ import annotations

import json

from starlette.responses import Response

from game_market_intel.api.bff_http_common import SECURITY_HEADERS
from game_market_intel.api.bff_product_status import job_status_response
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_jobs import ProductJobAccepted, ProductJobRejected


def job_admission_response(
    value: ProductJobAccepted | ProductJobRejected,
    attempt: ProductAttempt | None = None,
) -> Response:
    if isinstance(value, ProductJobAccepted):
        response = job_status_response(value.job, attempt)
        response.headers["Location"] = "/api/v1/research-products/" + str(
            value.job.request_id
        )
        response.headers["X-GML-Product-Request"] = str(value.job.request_id)
        return response
    status = (
        503
        if value.reason in {"closed", "daily_unconfigured"}
        else 409
        if value.reason in {"owner_busy", "saved_capacity"}
        else 429
    )
    return Response(
        json.dumps(
            {
                "data": {
                    "operation": "research_job_rejected",
                    "accepted": False,
                    "reason": value.reason,
                },
                "warnings": [],
                "errors": [{"code": "research_job_" + value.reason}],
            },
            separators=(",", ":"),
        ),
        status_code=status,
        media_type="application/json",
        headers=dict(SECURITY_HEADERS),
    )


def submission_busy_response() -> Response:
    # This HTTP operation never started. A repeated request ID may already have
    # a task, so do not emit accepted:false or discard an existing task receipt.
    return Response(
        '{"data":{"operation":"research_submission_busy","processed":false},'
        '"warnings":[],"errors":[{"code":"research_submission_busy"}]}',
        status_code=429,
        media_type="application/json",
        headers=dict(SECURITY_HEADERS),
    )


def job_conflict_response() -> Response:
    # A different input used this request ID. Do not claim the earlier job failed
    # or was never accepted, and never repeat it under a fresh automatic ID.
    return Response(
        '{"data":null,"warnings":[],"errors":[{"code":"research_job_conflict"}]}',
        status_code=409,
        media_type="application/json",
        headers=dict(SECURITY_HEADERS),
    )
