"""Consume one existing regeneration intent into durable, owned parent binding."""

from __future__ import annotations

from functools import partial

from starlette.responses import Response

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_product_job_response import (
    job_admission_response,
    job_conflict_response,
)
from game_market_intel.api.bff_report_continuation_models import (
    BffRegenerationRunRequest,
)
from game_market_intel.api.bff_report_continuation_runtime import (
    BffReportContinuationRuntime,
)
from game_market_intel.api.bff_research_http_common import (
    _Input,
    completion_authorization,
)
from game_market_intel.api.report_regeneration import RegenerationIntentRunRequest
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.product_job_commands import (
    QueuedReportParent,
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_contract import JointDescriptor
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_report_continuations import (
    ContinuationUnavailable,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError


async def accept_regeneration_job(
    runtime: BffReportContinuationRuntime,
    value: _Input,
    initial: SafeAuthenticatedSessionContext,
    product: ProductExecutionContext,
    request: RegenerationIntentRunRequest,
) -> Response:
    direct = runtime.direct
    products, trial = direct.history.products, direct._trial
    if products is None or products.jobs is None or trial is None:
        raise ResearchCostUnavailable()
    jobs = products.jobs
    owner = initial.user_id
    try:
        replay = await products.admit(partial(jobs.replay_request, product))
        if replay is not None:
            if replay.job.kind != "report":
                raise PersistenceConflictError()
            response = job_admission_response(replay)
        else:
            flow = runtime.registry.claim_intent(
                owner, initial.session_id, request.regeneration_intent_id, "direct"
            )
            try:
                binding = flow.binding
                if binding is None or not isinstance(
                    binding.regeneration_descriptor, JointDescriptor
                ):
                    raise ContinuationUnavailable()
                descriptor = binding.regeneration_descriptor
                if descriptor.steam_supplement is not None:
                    raise ContinuationUnavailable()
                summary = await await_worker(
                    partial(runtime.check_parent, owner, binding)
                )
                await await_worker(
                    partial(
                        runtime.check_parent_access, owner, initial.session_id, binding
                    )
                )
                parent = await await_worker(
                    partial(
                        direct.history.reports.read, owner, binding.parent_report_id
                    )
                )
                identity = await await_worker(
                    partial(
                        trial.validated_identity,
                        owner,
                        selection_for_scope(descriptor.scope),
                    )
                )
                if parent.report != summary or identity.scope != descriptor.scope:
                    raise PersistenceConflictError()
                stored = StoredProductCommand(
                    command=ReportJobCommand(
                        identity=identity,
                        report_language=descriptor.report_language,
                        parent=QueuedReportParent(
                            report_id=binding.parent_report_id,
                            original_sha256=parent.json_sha256,
                        ),
                        steam_access_decision=(
                            request.steam_access_decision
                            if isinstance(request, BffRegenerationRunRequest)
                            else None
                        ),
                    )
                )
                response = job_admission_response(
                    await products.admit(partial(jobs.accept_report, product, stored))
                )
            finally:
                # Never reactivate consumed intent after refusal, disconnect or an
                # unknown commit. An accepted original request remains replayable.
                runtime.registry.finish(flow)
    except PersistenceConflictError:
        response = job_conflict_response()
    current = await completion_authorization(direct, value.metadata, initial)
    return current if isinstance(current, Response) else response
