"""Explicit third-call translation and read-only status, with release revalidation."""

from __future__ import annotations

import asyncio
import hashlib
import json
import threading
from functools import partial
from typing import Literal
from uuid import UUID

from fastapi import Request
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_product_extension import (
    TranslationProductInput,
    execute_extension,
    extension_request_id,
    release_extension,
)
from game_market_intel.api.bff_product_job_response import (
    job_admission_response,
    job_conflict_response,
)
from game_market_intel.api.bff_product_runtime import product_request_context
from game_market_intel.api.bff_report_history_models import MAX_DETAIL_RESPONSE_BYTES
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_report_languages import (
    LanguageSelection,
    language_response,
)
from game_market_intel.api.request_diagnostics import diagnostic_translation_failure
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
)
from game_market_intel.product_job_commands import (
    StoredProductCommand,
    TranslationJobCommand,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.model_dispatch_scope import (
    begin_dispatch_scope,
    end_dispatch_scope,
)
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.research_reports.translation_revision import TranslationMode
from game_market_intel.services.owned_report_translation import (
    TranslationExecutionFailed,
    TranslationView,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceNotFoundError,
)


def response(view: TranslationView) -> Response:
    attempt = view.attempt
    language = view.report.descriptor.report_language
    state = attempt.progress if attempt else "pending" if language else "not_requested"
    data = {
        "report_id": view.report.report.report_id,
        "language": language,
        "state": state,
        "attempt_id": str(attempt.attempt_id) if attempt else None,
        "retry_allowed": bool(attempt and attempt.allows_explicit_retry),
        "report": view.report.model_dump(mode="json") if view.saved else None,
    }
    body = json.dumps(
        {"data": data, "warnings": [], "errors": []},
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(body) > MAX_DETAIL_RESPONSE_BYTES:
        raise ValueError("Translation response is unavailable.")
    return Response(
        body, media_type="application/json", headers=dict(common.SECURITY_HEADERS)
    )


def _translation(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    action: Literal["read", "execute"],
    prior_attempt: UUID | None,
    cancelled: threading.Event,
    selection: LanguageSelection | None = None,
    mode: TranslationMode | None = None,
    initial_context: SafeAuthenticatedSessionContext | None = None,
    product_request_id: UUID | None = None,
) -> Response:
    from game_market_intel.api.bff_report_history_http import (
        _failure,
        safe_report_error,
    )

    session = runtime.authentication.session

    def authorize(activity: bool) -> SafeAuthenticatedSessionContext | Response:
        if action == "execute":
            result = session.mutation_guard.authorize(
                metadata, business_activity=activity
            )
            if type(result) is not SessionMutationAuthorizationResult:
                raise ValueError("Translation authorization is unavailable.")
            if result.outcome != "authorized":
                return _failure(result.outcome, result.cookie_disposition)
            context = result.context
        else:
            resolution = session.current_session.resolve(
                metadata.session_cookie,
                correlation_id=metadata.correlation_id,
                business_activity=activity,
            )
            if type(resolution) is not CurrentSessionResolution:
                raise ValueError("Translation authentication is unavailable.")
            if resolution.outcome != "authenticated":
                return _failure(resolution.outcome, resolution.cookie_disposition)
            context = resolution.context
        if type(context) is not SafeAuthenticatedSessionContext:
            raise ValueError("Translation authentication is unavailable.")
        if initial_context is not None and (
            context.user_id,
            context.session_id,
            context.credential_digest,
            context.absolute_expires_at,
            context.policy_version,
        ) != (
            initial_context.user_id,
            initial_context.session_id,
            initial_context.credential_digest,
            initial_context.absolute_expires_at,
            initial_context.policy_version,
        ):
            return safe_report_error(401, "authentication_required", clear=True)
        bind_session(context)
        return context

    try:
        context = authorize(True)
        if isinstance(context, Response):
            return context
        translation = runtime.translation
        if translation is None or cancelled.is_set():
            return safe_report_error(503, "service_unavailable")

        def read(owner: UUID) -> TranslationView:
            return translation.read(
                owner,
                report_id,
                language=selection.language if selection else None,
                revision=selection.revision if selection else None,
            )

        view = read(context.user_id)
        if action == "execute" and product_request_id is not None:
            if runtime.products is None:
                raise RuntimeError("Product coordination is unavailable.")
            selected = selection.language if selection else None
            command = TranslationProductInput(
                report_id=report_id,
                language=selected,
                mode=mode,
                prior_attempt=prior_attempt,
                revision=selection.revision if selection else None,
                before=selection.before if selection else None,
            )
            product = product_request_context(
                context.user_id, product_request_id, "translation", command
            )
            if runtime.products.jobs is not None:
                if not translation.language_versions:
                    return safe_report_error(503, "service_unavailable")
                stored = StoredProductCommand(
                    command=TranslationJobCommand(
                        report_id=report_id,
                        original_sha256=hashlib.sha256(view.original).hexdigest(),
                        language=selected
                        or view.report.descriptor.report_language
                        or "en",
                        mode=mode or ("retry" if prior_attempt is not None else "add"),
                        prior_attempt=prior_attempt,
                    )
                )
                try:
                    result = job_admission_response(
                        runtime.products.jobs.accept_extension(product, stored)
                    )
                except PersistenceConflictError:
                    result = job_conflict_response()
                return release_extension(result, context, authorize(False))
            return execute_extension(
                runtime.products,
                product,
                report_id,
                "translation",
                selected or view.report.descriptor.report_language or "en",
                lambda _: _translation(
                    runtime,
                    metadata,
                    report_id,
                    action,
                    prior_attempt,
                    cancelled,
                    selection,
                    mode,
                ),
                context,
                lambda: authorize(False),
            )
        # Generation owns only the first attempt. A replay never retries an
        # existing failure, pending attempt, unknown charge or saved version.
        initial_exists = initial_context is not None and (
            view.saved is not None
            or view.attempt is not None
            or view.blocking_attempt is not None
        )
        if action == "execute" and not initial_exists:
            try:
                view = translation.execute(
                    context.user_id,
                    report_id,
                    prior_attempt=prior_attempt,
                    cancelled=cancelled.is_set,
                    language=selection.language if selection else None,
                    mode=mode,
                )
            except TranslationExecutionFailed as error:
                diagnostic_translation_failure(
                    error,
                    progress=error.attempt.progress if error.attempt else None,
                )
                # Reconcile persisted status; this never repeats the model request.
                view = read(context.user_id)
        if cancelled.is_set():
            return safe_report_error(503, "service_unavailable")
        current = authorize(False)
        if isinstance(current, Response):
            return current
        if (
            current.user_id != context.user_id
            or current.session_id != context.session_id
            or current.credential_digest != context.credential_digest
            or current.policy_version != context.policy_version
        ):
            return safe_report_error(401, "authentication_required", clear=True)
        final = read(current.user_id)
        if final.original != view.original or cancelled.is_set():
            return safe_report_error(503, "service_unavailable")
        if selection is not None:
            latest = translation.read(
                current.user_id, report_id, language=selection.language
            )
            revisions = translation.service.revisions(
                current.user_id,
                report_id,
                selection.language,
                before=selection.before,
            )
            return language_response(final, selection.language, latest, revisions)
        return response(final)
    except SessionAuthorizationRequired:
        return safe_report_error(401, "authentication_required", clear=True)
    except PersistenceNotFoundError:
        return safe_report_error(404, "report_not_found")
    except ModelQueueUnavailable as error:
        if error.reason == "queue_full":
            return safe_report_error(409, "research_queue_full")
        if error.reason == "queue_duplicate":
            return safe_report_error(409, "research_queue_duplicate")
        return safe_report_error(409, "research_queue_expired")
    except ResearchCostUnavailable as risk_error:
        diagnostic_translation_failure(risk_error)
        if risk_error.reason == "owner_risk_cooldown":
            return safe_report_error(429, "research_owner_risk_cooldown")
        if risk_error.reason == "owner_risk_rate_limit":
            return safe_report_error(429, "research_owner_risk_rate_limit")
        if risk_error.reason == "risk_cooldown":
            return safe_report_error(429, "research_risk_cooldown")
        if risk_error.reason == "risk_budget":
            return safe_report_error(409, "research_risk_budget")
        if risk_error.reason == "owner_risk_pending":
            return safe_report_error(409, "research_owner_risk_pending")
        if risk_error.reason == "risk_capacity":
            return safe_report_error(409, "research_risk_capacity")
        return safe_report_error(503, "service_unavailable")
    except Exception as error:
        diagnostic_translation_failure(error)
        return safe_report_error(503, "service_unavailable")


async def translation_request(
    request: Request,
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    *,
    execute: bool,
    prior_attempt: UUID | None,
    selection: LanguageSelection | None = None,
    mode: TranslationMode | None = None,
) -> Response:
    product_id = (
        extension_request_id(request, required=runtime.products is not None)
        if execute
        else None
    )
    cancelled = threading.Event()
    dispatched, token = begin_dispatch_scope()
    operation = partial(
        _translation,
        runtime,
        metadata,
        report_id,
        "execute" if execute else "read",
        prior_attempt,
        cancelled,
        selection,
        mode,
        product_request_id=product_id,
    )
    products = runtime.products
    task = asyncio.create_task(
        products.submit_response(partial(products.admit, operation))
        if execute and products is not None and products.jobs is not None
        else common.await_worker(operation)
    )

    async def observe_disconnect() -> None:
        while not task.done():
            if await request.is_disconnected():
                if not dispatched.is_set():
                    cancelled.set()
                return
            await asyncio.sleep(0.05)

    watcher = asyncio.create_task(observe_disconnect())
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        cancelled.set()
        await common.await_owned(lambda: task, check_cancelled=False)
        raise
    finally:
        cancelled.set()
        watcher.cancel()
        try:
            await asyncio.gather(watcher, return_exceptions=True)
        finally:
            end_dispatch_scope(token)
