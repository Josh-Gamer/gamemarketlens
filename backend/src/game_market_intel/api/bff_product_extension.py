"""One durable request for an explicit saved-report translation or analysis."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from fastapi import Request
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_product_runtime import (
    BffProductRuntime,
    product_status,
    product_status_response,
)
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.research_reports.models import ReportId
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.translation_revision import TranslationMode
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.product_extension_admission import ExtensionKind
from game_market_intel.sources.itad_projection import Closed


class TranslationProductInput(Closed):
    report_id: ReportId
    language: ReportLanguage | None
    mode: TranslationMode | None
    prior_attempt: UUID | None
    revision: UUID | None
    before: UUID | None


def extension_request_id(request: Request, *, required: bool) -> UUID | None:
    headers, _ = common.raw_headers(request)
    raw = headers.get(b"idempotency-key")
    if raw is None:
        if required:
            raise common.RejectedRequest()
        return None
    try:
        value = UUID(raw)
        if not value.int or str(value) != raw:
            raise ValueError
        return value if required else None
    except ValueError:
        raise common.RejectedRequest() from None


def execute_extension(
    runtime: BffProductRuntime,
    context: ProductExecutionContext,
    report_id: str,
    kind: ExtensionKind,
    language: ReportLanguage | None,
    operation: Callable[[ProductStart], Response],
    initial: SafeAuthenticatedSessionContext,
    authorize: Callable[[], SafeAuthenticatedSessionContext | Response],
) -> Response:
    start: ProductStart | Response
    try:
        start = runtime.requests.begin_extension(context, report_id, kind)
    except Exception as error:
        from game_market_intel.api.bff_product_admission import (
            product_admission_refusal,
        )

        refused = product_admission_refusal(error)
        if refused is None:
            raise
        start = refused
    if isinstance(start, Response):
        result = start
    elif start.replayed:
        result = product_status_response(start.attempt)
    else:
        with product_execution_scope(context):
            try:
                result = operation(start)
                if result.status_code == 200:
                    runtime.completion.finish(context, language)
            finally:
                # The synchronous caller owns and drains all paid work before
                # this point; SQL independently refuses any unfenced operation.
                final = runtime.requests.close_unfinished(context)
        result.headers["X-GML-Product-Request"] = str(final.attempt_id)
        result.headers["X-GML-Product-State"] = product_status(final).state
    return release_extension(result, initial, authorize())


def release_extension(
    result: Response,
    initial: SafeAuthenticatedSessionContext,
    current: SafeAuthenticatedSessionContext | Response,
) -> Response:
    """Replays and fresh results share the same current-session release fence."""
    if isinstance(current, Response):
        return current
    if (
        current.user_id,
        current.session_id,
        current.credential_digest,
        current.absolute_expires_at,
        current.policy_version,
    ) != (
        initial.user_id,
        initial.session_id,
        initial.credential_digest,
        initial.absolute_expires_at,
        initial.policy_version,
    ):
        from game_market_intel.api.bff_report_history_http import safe_report_error

        return safe_report_error(401, "authentication_required", clear=True)
    return result
