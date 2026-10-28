"""Accept validated report input; return before sources or model execution."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from starlette.responses import Response

from game_market_intel.api.bff_available_report import AvailableReportRequest
from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_http_common import RejectedRequest, await_worker
from game_market_intel.api.bff_joint_supplement import prepare_supplement
from game_market_intel.api.bff_product_job_response import (
    job_admission_response,
    job_conflict_response,
)
from game_market_intel.api.bff_research_http_common import (
    _Input,
    completion_authorization,
)
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.product_job_commands import (
    QueuedSteamProjection,
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_jobs import ProductJobAccepted, ProductJobRejected
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_contract import digest
from game_market_intel.research_reports.joint_selection import (
    JointSelection,
    selection_for_scope,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.joint_steam_supplement import PreparedSteamSupplement
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    from game_market_intel.storage.postgresql.unit_of_work import (
        PostgresqlAuthenticatedPersistenceUnitOfWork,
    )


async def accept_report_job(
    runtime: BffDirectResearchRuntime,
    value: _Input,
    initial: SafeAuthenticatedSessionContext,
    product: ProductExecutionContext,
    selection: JointSelection,
    request: AvailableReportRequest | None,
) -> Response:
    """DB controls acceptance; one-shot Steam input is never consumed on replay.

    No generation lease, plan, provider client or HTTP completion wait is held.
    The worker rechecks live authorization and the frozen identity at dispatch.
    """
    products, trial = runtime.history.products, runtime._trial
    if products is None or products.jobs is None or trial is None:
        raise ResearchCostUnavailable()
    jobs = products.jobs
    requests = products.requests

    async def response(
        accepted: ProductJobAccepted | ProductJobRejected,
    ) -> Response:
        # A replay must explain the same saved outcome as status/library lookup.
        # This owner-bound read neither reacquires work nor changes accounting.
        attempt = (
            await await_worker(
                partial(requests.read, initial.user_id, accepted.job.request_id)
            )
            if isinstance(accepted, ProductJobAccepted)
            and accepted.job.state in {"failed", "partial"}
            else None
        )
        return job_admission_response(accepted, attempt)

    if request is None or request.steam_supplement is None:

        def prepare(
            uow: PostgresqlAuthenticatedPersistenceUnitOfWork,
        ) -> StoredProductCommand:
            identity = trial.validated_identity_in(uow, initial.user_id, selection)
            if selection_for_scope(identity.scope) != selection:
                raise PersistenceConflictError()
            return StoredProductCommand(
                command=ReportJobCommand(
                    identity=identity,
                    report_language=request.report_language if request else None,
                    steam_access_decision=request.steam_access_decision
                    if request
                    else None,
                )
            )

        try:
            result = await response(
                await products.admit(
                    partial(jobs.accept_report_request, product, prepare)
                )
            )
        except PersistenceConflictError:
            result = job_conflict_response()
        current = await completion_authorization(
            runtime, value.metadata, initial, queued_submission=True
        )
        return current if isinstance(current, Response) else result

    # One-shot supplement preparation stays outside any database transaction.
    try:
        replay = await products.admit(partial(jobs.replay_request, product))
        if replay is not None:
            if replay.job.kind != "report":
                raise PersistenceConflictError()
            result = await response(replay)
        else:
            identity = await await_worker(
                partial(trial.validated_identity, initial.user_id, selection)
            )
            if selection_for_scope(identity.scope) != selection:
                raise PersistenceConflictError()
            projection = None
            action = request.steam_supplement if request else None
            decision = request.steam_access_decision if request else None
            if action is not None:
                if decision is not None or action.handoff.handoff_stage != "submit":
                    raise RejectedRequest()
                prepared = await prepare_supplement(
                    runtime, initial.user_id, selection, action
                )
                if not isinstance(prepared, PreparedSteamSupplement):
                    raise PersistenceConflictError()
                projection = QueuedSteamProjection.from_prepared(prepared)
            stored = StoredProductCommand(
                command=ReportJobCommand(
                    identity=identity,
                    report_language=request.report_language if request else None,
                    steam_access_decision=decision,
                    steam_projection_sha256=(
                        digest(projection.model_dump(mode="json"))
                        if projection is not None
                        else None
                    ),
                ),
                steam_projection=projection,
            )
            result = await response(
                await products.admit(partial(jobs.accept_report, product, stored))
            )
    except PersistenceConflictError:
        result = job_conflict_response()
    current = await completion_authorization(
        runtime, value.metadata, initial, queued_submission=True
    )
    return current if isinstance(current, Response) else result
