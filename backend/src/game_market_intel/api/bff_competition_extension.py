"""Drain one saved strategic product using its admitted A or B authority."""

from __future__ import annotations

import asyncio
import hashlib
import threading
from functools import partial
from uuid import UUID

from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_product_admission import product_admission_refusal
from game_market_intel.api.bff_product_extension import release_extension
from game_market_intel.api.bff_product_job_response import (
    job_admission_response,
    job_conflict_response,
)
from game_market_intel.api.bff_product_runtime import (
    product_request_context,
    product_status,
    product_status_response,
)
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_strategy import (
    ExecuteStrategy,
    _strategy,
    authorize_strategy,
    strategy_failure,
)
from game_market_intel.api.request_diagnostics import diagnostic_provider_response
from game_market_intel.authentication.business_session import (
    authorization_scope,
    bind_session,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
)
from game_market_intel.product_job_commands import (
    StoredProductCommand,
    StrategyJobCommand,
)
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.services.owned_competition_collection import _drain
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.storage.persistence_errors import PersistenceConflictError


async def _execute_admitted(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    execution: ExecuteStrategy,
    cancelled: threading.Event,
    start: ProductStart,
    original: bytes,
) -> Response:
    strategy = runtime.strategy
    if strategy is None or start.strategy_plan is None or cancelled.is_set():
        raise ResearchCostUnavailable()
    if start.competition_authority is None:
        # Explicit B inputs must never be silently downgraded to saved-only A.
        if isinstance(execution.request, CompetitionRequest):
            raise ResearchCostUnavailable()
        return await common.await_worker(
            partial(
                _strategy,
                runtime,
                metadata,
                report_id,
                execution,
                cancelled,
                expected_plan_sha256=start.strategy_plan.sha256,
                expected_original=original,
            )
        )
    if strategy.competition is None:
        raise ResearchCostUnavailable()
    request = execution.request
    competitive = CompetitionRequest.model_validate_json(
        request.model_dump_json()
        if isinstance(request, CompetitionRequest)
        else CompetitionRequest.model_validate(
            {**request.model_dump(), "version": "strategic-competition-request-v1"}
        ).model_dump_json()
    )
    latest = await common.await_worker(
        partial(strategy.service.read, start.attempt.owner_user_id, report_id)
    )
    previous = latest.latest_attempt
    if (
        latest.original != original
        or competitive.selections[0].report_id != report_id
        or competitive.selections[0].original_sha256
        != hashlib.sha256(original).hexdigest()
        or (previous.run_id if previous else None) != execution.prior_attempt
        or (previous is not None and previous.state not in {"completed", "failed"})
    ):
        raise ResearchCostUnavailable()
    completed = await strategy.competition.execute(
        start,
        report_id,
        competitive,
        client_factory=strategy.client_factory,
        prior=execution.prior_attempt,
        cancelled=cancelled.is_set,
        on_response=diagnostic_provider_response,
    )
    if (
        completed.model_receipt.state != "completed"
        or completed.model_receipt.plan != start.strategy_plan
    ):
        raise ResearchCostUnavailable()
    return await common.await_worker(
        partial(
            _strategy,
            runtime,
            metadata,
            report_id,
            None,
            cancelled,
            expected_original=original,
        )
    )


async def execute_strategy_product(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    execution: ExecuteStrategy,
    cancelled: threading.Event,
    request_id: UUID,
) -> Response:
    operation = partial(
        _submit_strategy_product,
        runtime,
        metadata,
        report_id,
        execution,
        cancelled,
        request_id,
    )
    products = runtime.products
    if products is not None and products.jobs is not None:
        return await products.submit_response(operation)
    return await operation()


async def _submit_strategy_product(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    execution: ExecuteStrategy,
    cancelled: threading.Event,
    request_id: UUID,
) -> Response:
    authorize = partial(authorize_strategy, runtime, metadata, execute=True)
    try:
        initial = await common.await_worker(partial(authorize, activity=True))
        if isinstance(initial, Response):
            return initial
        products, strategy = runtime.products, runtime.strategy
        if products is None or strategy is None or cancelled.is_set():
            raise ResearchCostUnavailable()
        # A worker's ContextVar writes do not propagate back to the event loop.
        # Bind the exact authenticated proof for all child workers and async IO.
        with authorization_scope():
            bind_session(initial)
            view = await common.await_worker(
                partial(strategy.service.read, initial.user_id, report_id)
            )
            context = product_request_context(
                initial.user_id, request_id, f"strategy:{report_id}", execution
            )
            if cancelled.is_set():
                raise ResearchCostUnavailable()
            if products.jobs is not None:
                target = execution.request.selections[0]
                if (
                    target.report_id != report_id
                    or target.original_sha256
                    != hashlib.sha256(view.original).hexdigest()
                ):
                    raise PersistenceConflictError()
                stored = StoredProductCommand(
                    command=StrategyJobCommand(
                        request=execution.request, prior_attempt=execution.prior_attempt
                    )
                )
                try:
                    accepted = await products.admit(
                        partial(products.jobs.accept_extension, context, stored)
                    )
                    queued = job_admission_response(accepted)
                except PersistenceConflictError:
                    queued = job_conflict_response()
                return release_extension(
                    queued,
                    initial,
                    await common.await_worker(partial(authorize, activity=False)),
                )
            try:
                start, interrupted = await _drain(
                    asyncio.create_task(
                        common.await_worker(
                            partial(
                                products.requests.begin_extension,
                                context,
                                report_id,
                                "strategy",
                            )
                        )
                    )
                )
            except Exception as error:
                refused = product_admission_refusal(error)
                if refused is None:
                    raise
                return release_extension(
                    refused,
                    initial,
                    await common.await_worker(partial(authorize, activity=False)),
                )
            if start.replayed:
                if interrupted:
                    raise asyncio.CancelledError()
                result = product_status_response(start.attempt)
            else:
                with product_execution_scope(context):
                    try:
                        # Admission may have committed while the caller cancelled.
                        # Retain its result and close it without starting paid work.
                        if interrupted:
                            raise asyncio.CancelledError()
                        result = await _execute_admitted(
                            runtime,
                            metadata,
                            report_id,
                            execution,
                            cancelled,
                            start,
                            view.original,
                        )
                        if result.status_code == 200:
                            await common.await_worker(
                                partial(products.completion.finish, context, None)
                            )
                    finally:
                        final, closing_cancelled = await _drain(
                            asyncio.create_task(
                                common.await_worker(
                                    partial(products.requests.close_unfinished, context)
                                )
                            )
                        )
                    if closing_cancelled:
                        raise asyncio.CancelledError()
                result.headers["X-GML-Product-Request"] = str(final.attempt_id)
                result.headers["X-GML-Product-State"] = product_status(final).state
            if cancelled.is_set():
                raise ResearchCostUnavailable()
            return release_extension(
                result,
                initial,
                await common.await_worker(partial(authorize, activity=False)),
            )
    except Exception as error:
        return strategy_failure(error)
