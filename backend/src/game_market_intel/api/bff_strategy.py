"""Protected strategic generation/read with bounded input and release revalidation."""

from __future__ import annotations

import asyncio
import hashlib
import json
import threading
from datetime import UTC, datetime
from functools import partial
from uuid import UUID

from fastapi import Request
from pydantic import ValidationError
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_product_extension import extension_request_id
from game_market_intel.api.bff_report_history_models import MAX_DETAIL_RESPONSE_BYTES
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.request_diagnostics import (
    diagnostic_result_failure,
    diagnostic_stage,
)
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
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_dispatch_scope import (
    begin_dispatch_scope,
    end_dispatch_scope,
)
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.research_reports.strategy_inputs import StrategyRequest
from game_market_intel.research_reports.strategy_presentation import present_strategy
from game_market_intel.services.experiment_timing import stop_cause
from game_market_intel.services.owned_strategy import (
    StrategyExecutionFailed,
    StrategyView,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError


class ReportAuthorizationResponse(Exception):
    """Stop projection while preserving the authoritative authentication result."""

    def __init__(self, response: Response) -> None:
        super().__init__("Saved report authorization was not confirmed.")
        self.response = response


class ExecuteStrategy(Closed):
    request: StrategyRequest | CompetitionRequest
    prior_attempt: UUID | None = None


async def read_body(request: Request, length: int | None) -> ExecuteStrategy:
    if length is not None and length > 16_384:
        raise common.RejectedRequest(413)
    content = bytearray()
    try:
        async with asyncio.timeout(common.BODY_DEADLINE_SECONDS):
            async for chunk in request.stream():
                if len(content) + len(chunk) > 16_384:
                    raise common.RejectedRequest(413)
                content.extend(chunk)
        if length is not None and length != len(content):
            raise common.RejectedRequest()

        def distinct_pairs(rows: list[tuple[str, object]]) -> dict[str, object]:
            result: dict[str, object] = {}
            for key, value in rows:
                if key in result:
                    raise ValueError
                result[key] = value
            return result

        raw = json.loads(content.decode("utf-8"), object_pairs_hook=distinct_pairs)
        return ExecuteStrategy.model_validate_json(json.dumps(raw, allow_nan=False))
    except TimeoutError:
        raise common.RejectedRequest(408) from None
    except (ValueError, ValidationError, UnicodeError, RecursionError):
        raise common.RejectedRequest() from None


def response(
    report_id: str,
    view: StrategyView,
    *,
    available: bool,
    closed: bool = False,
    now: datetime | None = None,
) -> Response:
    attempt = view.latest_attempt
    saved = view.saved
    data = {
        "report_id": report_id,
        "original_sha256": hashlib.sha256(view.original).hexdigest(),
        "state": attempt.state if attempt else "closed" if closed else "not_requested",
        "attempt_id": str(attempt.run_id) if attempt else None,
        "saved_attempt_id": str(view.saved_receipt.run_id)
        if view.saved_receipt
        else None,
        "execution_available": available
        and (
            attempt is None
            or attempt.state in {"completed", "failed"}
            or attempt.replacement_allowed
        ),
        "analysis": present_strategy(
            saved, now=now if now is not None else datetime.now(UTC)
        ).model_dump(mode="json")
        if saved
        else None,
        "cost": {
            "unit": "usd_nano",
            "synthetic": attempt.plan.cost.synthetic,
            "reserved": attempt.synthesis_reserved + attempt.review_reserved,
            "synthesis_spent": attempt.synthesis_spent,
            "review_spent": attempt.review_spent,
            "synthesis_state": attempt.synthesis_state,
            "review_state": attempt.review_state,
            "slot_released": attempt.slot_released,
        }
        if attempt
        else None,
    }
    body = json.dumps(
        {"data": data, "warnings": [], "errors": []},
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(body) > MAX_DETAIL_RESPONSE_BYTES:
        raise ValueError("Strategic response is unavailable.")
    return Response(
        body, media_type="application/json", headers=dict(common.SECURITY_HEADERS)
    )


def authorize_strategy(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    *,
    execute: bool,
    activity: bool,
) -> SafeAuthenticatedSessionContext | Response:
    from game_market_intel.api.bff_report_history_http import _failure

    session = runtime.authentication.session
    if execute:
        result = session.mutation_guard.authorize(metadata, business_activity=activity)
        if type(result) is not SessionMutationAuthorizationResult:
            raise ValueError("Strategic authorization is unavailable.")
        if result.outcome != "authorized":
            # The study callback wraps this response in an opaque exception.
            # Record only what the guard established, before HTTP conversion.
            if result.outcome in (
                "anonymous",
                "invalid_session",
                "account_unavailable",
                "deletion_pending",
            ):
                stop_cause("session")
            elif result.outcome == "rejected":
                stop_cause("permission")
            elif result.outcome == "service_unavailable":
                stop_cause("unavailable")
            return _failure(result.outcome, result.cookie_disposition)
        context = result.context
    else:
        resolution = session.current_session.resolve(
            metadata.session_cookie,
            correlation_id=metadata.correlation_id,
            business_activity=activity,
        )
        if type(resolution) is not CurrentSessionResolution:
            raise ValueError("Strategic authentication is unavailable.")
        if resolution.outcome != "authenticated":
            return _failure(resolution.outcome, resolution.cookie_disposition)
        context = resolution.context
    if type(context) is not SafeAuthenticatedSessionContext:
        raise ValueError("Strategic authentication is unavailable.")
    bind_session(context)
    return context


def _strategy(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    execution: ExecuteStrategy | None,
    cancelled: threading.Event,
    *,
    expected_plan_sha256: str | None = None,
    expected_original: bytes | None = None,
) -> Response:
    from game_market_intel.api.bff_report_history_http import safe_report_error

    def authorize(activity: bool) -> SafeAuthenticatedSessionContext | Response:
        return authorize_strategy(
            runtime, metadata, execute=execution is not None, activity=activity
        )

    try:
        context = authorize(True)
        if isinstance(context, Response):
            return context
        strategy = runtime.strategy

        def read(owner: UUID) -> StrategyView:
            if strategy is not None:
                return strategy.service.read(owner, report_id)
            canonical = runtime.reports.read(owner, report_id).report_json_bytes
            return StrategyView(canonical, None, None, None)

        # A completed product execution returns here with its pinned original.
        # Only a standalone read can skip the first strategy snapshot.
        standalone_read = execution is None and expected_original is None
        if standalone_read:
            # Pin the owner's original before rechecking its current release.
            diagnostic_stage("strategy_original_read")
            original = runtime.reports.read(
                context.user_id, report_id
            ).report_json_bytes
        else:
            original = read(context.user_id).original
        if execution is not None:
            if (
                strategy is None
                or isinstance(execution.request, CompetitionRequest)
                or cancelled.is_set()
            ):
                return safe_report_error(503, "service_unavailable")
            try:
                view = strategy.execute(
                    context.user_id,
                    report_id,
                    execution.request,
                    prior=execution.prior_attempt,
                    cancelled=cancelled.is_set,
                    expected_plan_sha256=expected_plan_sha256,
                )
            except StrategyExecutionFailed as error:
                diagnostic_result_failure(error)
                view = read(context.user_id)  # Reconcile without repeating a call.
            original = view.original
        if cancelled.is_set():
            return safe_report_error(503, "service_unavailable")
        if standalone_read:
            diagnostic_stage("strategy_session_recheck")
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
        if standalone_read:
            diagnostic_stage("strategy_validated_read")
        final = read(current.user_id)
        if standalone_read:
            diagnostic_stage("strategy_release")
        if (
            final.original != original
            or (expected_original is not None and final.original != expected_original)
            or cancelled.is_set()
        ):
            return safe_report_error(503, "service_unavailable")
        available = False
        if strategy is not None:
            try:
                available = strategy.service.available_plan(current.user_id) is not None
            except ValueError:
                pass  # Expired new-use authority does not delete a saved version.
        return response(
            report_id,
            final,
            available=available,
            closed=strategy is None,
            now=runtime.pdf_clock(),
        )
    except Exception as error:
        return strategy_failure(error)


def strategy_failure(error: Exception) -> Response:
    from game_market_intel.api.bff_report_history_http import safe_report_error

    if isinstance(error, ReportAuthorizationResponse):
        return error.response
    if isinstance(error, SessionAuthorizationRequired):
        return safe_report_error(401, "authentication_required", clear=True)
    if isinstance(error, PersistenceNotFoundError):
        return safe_report_error(404, "report_not_found")
    if isinstance(error, ModelQueueUnavailable):
        if error.reason == "queue_full":
            return safe_report_error(409, "research_queue_full")
        if error.reason == "queue_duplicate":
            return safe_report_error(409, "research_queue_duplicate")
        return safe_report_error(409, "research_queue_expired")
    if isinstance(error, ResearchCostUnavailable):
        diagnostic_result_failure(error)
        if error.reason == "owner_risk_cooldown":
            return safe_report_error(429, "research_owner_risk_cooldown")
        if error.reason == "owner_risk_rate_limit":
            return safe_report_error(429, "research_owner_risk_rate_limit")
        if error.reason == "risk_cooldown":
            return safe_report_error(429, "research_risk_cooldown")
        if error.reason == "risk_budget":
            return safe_report_error(409, "research_risk_budget")
        if error.reason == "owner_risk_pending":
            return safe_report_error(409, "research_owner_risk_pending")
        if error.reason == "risk_capacity":
            return safe_report_error(409, "research_risk_capacity")
        return safe_report_error(503, "service_unavailable")
    diagnostic_result_failure(error)
    return safe_report_error(503, "service_unavailable")


async def strategy_request(
    request: Request,
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    length: int | None,
    *,
    execute: bool,
) -> Response:
    product_id = (
        extension_request_id(request, required=runtime.products is not None)
        if execute
        else None
    )
    execution = await read_body(request, length) if execute else None
    if not execute:
        await common.bounded_body(request, length, mutation=False)
    cancelled = threading.Event()
    dispatched, token = begin_dispatch_scope()
    if execution is not None and product_id is not None:
        from game_market_intel.api.bff_competition_extension import (
            execute_strategy_product,
        )

        operation = execute_strategy_product(
            runtime, metadata, report_id, execution, cancelled, product_id
        )
    else:
        operation = common.await_worker(
            partial(_strategy, runtime, metadata, report_id, execution, cancelled)
        )
    task = asyncio.create_task(operation)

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
    except ClientDisconnect:
        cancelled.set()
        raise
    finally:
        cancelled.set()
        watcher.cancel()
        try:
            await asyncio.gather(watcher, return_exceptions=True)
        finally:
            end_dispatch_scope(token)
