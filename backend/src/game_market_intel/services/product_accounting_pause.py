"""Acknowledged accounting handoff, distinct from authentication or success."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    WEB_ACCOUNTING_WAIT_SECONDS,
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.persistence_errors import PersistenceConflictError


@dataclass(frozen=True, slots=True, repr=False)
class ProductAccountingPause:
    """Returned only after the writer acknowledges fencing this exact worker.

    This receipt contains no new execution permission or model/source allowance.
    SQL owns persistence and rechecks the input; the worker only stops renewal.
    """

    execution: AutomaticResearchPlan
    checkpoint: ProductJobCheckpoint
    waiting: OfficialWebAccountingWait
    released_worker: tuple[UUID, int]

    def require_pause(
        self, claim: ProductJobClaim, started: AutomaticResearchPlan
    ) -> None:
        phase = self.checkpoint.current
        if self.waiting.after_event_review:
            completed = self.checkpoint.completed
            if (
                phase is not None
                or self.checkpoint.next_phase != "strategy"
                or not completed
                or completed[-1].phase != "news"
                or completed[-1].reference.kind != "news"
                or completed[-1].reference.operation_id != self.waiting.news_run_id
                or completed[-1].completed_at != self.waiting.opened_at
                or started.policy.official_web is None
                or started.policy.official_web.event_model_funding is None
            ):
                raise PersistenceConflictError()
            phase = completed[-1]
        elif phase is not None and self.waiting.deadline_at >= phase.deadline_at:
            raise PersistenceConflictError()
        if (
            self.execution != started
            or self.waiting.context != claim.context
            or self.waiting.policy != started.budget.official_web_accounting_wait
            or self.waiting.plan_sha256 != started.sha256
            or self.waiting.checkpoint_sha256
            != fingerprint(self.checkpoint.model_dump(mode="json"))
            or self.waiting.closed_at is not None
            or self.waiting.lookups
            or self.released_worker != (claim.lease.worker_id, claim.lease.fence)
            or started.budget.official_web_accounting_seconds
            != WEB_ACCOUNTING_WAIT_SECONDS
            or (
                self.checkpoint.owner_user_id,
                self.checkpoint.request_id,
                self.checkpoint.request_sha256,
            )
            != (
                claim.context.owner_user_id,
                claim.context.attempt_id,
                claim.context.request_sha256,
            )
            or self.checkpoint.quote_sha256 != claim.quote.sha256
            or self.checkpoint.plan_sha256 != started.sha256
            or phase is None
            or phase.phase != "news"
            or not phase.started_at
            <= self.waiting.opened_at
            < self.waiting.deadline_at
            <= phase.deadline_at
            <= started.deadline_at
        ):
            raise PersistenceConflictError()
