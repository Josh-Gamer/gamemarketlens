"""Commit one exact commercial phase seal; no redispatch or checkpoint advance.

The executor must drain its transaction worker on cancellation. A lost commit
acknowledgement remains unknown until separately read back, never auto-retried.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.gamalytic_collection_accounting import (
    GamalyticCollectionUnitOfWork,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)


async def publish_owned_gamalytic_result(
    factory: Callable[[UUID], GamalyticCollectionUnitOfWork],
    executor: ResearchReportSyncExecutor,
    result: GamalyticPhaseResult,
    *,
    check: Callable[[], None],
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> GamalyticPhaseResult:
    result = GamalyticPhaseResult.model_validate_json(result.model_dump_json())
    phase = result.binding
    context = ProductExecutionContext(
        phase.owner_user_id, phase.attempt_id, phase.request_sha256
    )
    worker = current_product_job_execution(context.owner_user_id)
    if worker is None or worker.product != context:
        raise SessionAuthorizationRequired()

    def active() -> None:
        if (
            current_product_job_execution(context.owner_user_id) != worker
            or current_authorization() != worker.authorization
        ):
            raise SessionAuthorizationRequired()
        if not result.completed_at <= clock() < phase.preview.phase.deadline_at:
            raise ResearchCostUnavailable()
        check()

    def publish() -> GamalyticPhaseResult:
        active()
        committing = False
        try:
            with (
                authorization_scope(worker.authorization),
                completion_scope(False),
                factory(context.owner_user_id) as uow,
            ):
                saved = uow.gamalytic_collection.publish_phase_result(result)
                if saved != result:
                    raise ResearchCostUnavailable()
                active()
                committing = True
                uow.commit()
            return saved
        except Exception:
            if committing:
                raise ResearchCostUncertain() from None
            raise

    active()
    return await executor.run(publish)
