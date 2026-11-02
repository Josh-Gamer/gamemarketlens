"""Owned C phase progress from sealed SQL custody, independent of HTTP.

This adapter is not composed into the deployed worker. It does not dispatch,
retry sources/models, renew clocks or change fees. A known source gap can be a
finished phase; unknown dispatch and safety failures cannot be skipped.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal
from uuid import UUID

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_commands import ReportJobCommand
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)


@dataclass(frozen=True, slots=True, repr=False)
class ProductPhaseProgress:
    execution: AutomaticResearchPlan
    attempt: ProductAttempt
    checkpoint: ProductJobCheckpoint
    released_worker: tuple[UUID, int] | None = None

    @property
    def awaiting_authentication(self) -> bool:
        return (
            self.checkpoint.current is None and self.checkpoint.next_phase is not None
        )

    def require_authentication_pause(
        self, claim: ProductJobClaim, started: AutomaticResearchPlan
    ) -> None:
        """Validate a committed handoff receipt, never create execution authority.

        Phase writers supply the released worker only after commit acknowledgement.
        A checkpoint read or session exception cannot stand in for that receipt.
        """
        if (
            self.execution != started
            or not self.awaiting_authentication
            or not self.checkpoint.completed
            or self.released_worker != (claim.lease.worker_id, claim.lease.fence)
            or self.attempt.closed_at is not None
            or self.attempt.result is not None
        ):
            raise PersistenceConflictError()
        try:
            self.checkpoint.require_bound(
                claim.context, claim.quote, self.execution, self.attempt
            )
        except (ValueError, TypeError):
            raise PersistenceConflictError() from None


PhaseAction = Literal[
    "enter",
    "commercial_target",
    "research",
    "competition_collection",
    "commercial_comparisons",
    "news",
    "strategy",
    "translation",
]


class OwnedProductPhase:
    def __init__(
        self,
        factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
        *,
        clock: Callable[[], datetime],
    ) -> None:
        self._factory, self._clock = factory, clock

    def _check(self, claim: ProductJobClaim) -> None:
        worker = current_product_job_execution(claim.context.owner_user_id)
        if (
            worker is None
            or worker.product != claim.context
            or worker.worker_id != claim.lease.worker_id
            or worker.fence != claim.lease.fence
            or worker.authorization != claim.authorization
            or current_authorization() != claim.authorization
            or claim.authorization.admission_deadline <= self._clock()
        ):
            raise SessionAuthorizationRequired()
        if not isinstance(
            claim.stored.command, ReportJobCommand
        ) or claim.quote.version not in {
            "product-job-quote-v2",
            "product-job-quote-v3",
            "product-job-quote-v4",
        }:
            raise PersistenceConflictError()

    @staticmethod
    def _decode(
        claim: ProductJobClaim,
        plan_bytes: bytes | None,
        attempt: ProductAttempt | None,
        checkpoint_bytes: bytes,
    ) -> ProductPhaseProgress:
        if plan_bytes is None or attempt is None:
            raise PersistenceConflictError()
        try:
            plan = AutomaticResearchPlan.model_validate_json(plan_bytes)
            checkpoint = ProductJobCheckpoint.model_validate_json(checkpoint_bytes)
            checkpoint.require_bound(claim.context, claim.quote, plan, attempt)
        except (ValueError, TypeError):
            raise PersistenceConflictError() from None
        if attempt.closed_at is not None or attempt.result is not None:
            raise PersistenceConflictError()
        return ProductPhaseProgress(plan, attempt, checkpoint)

    def read(self, claim: ProductJobClaim) -> ProductPhaseProgress:
        self._check(claim)
        with self._factory(claim.context.owner_user_id) as work:
            if work.owner_user_id != claim.context.owner_user_id:
                raise PersistenceConflictError()
            raw = work.product_jobs.execution_phase(claim.context, "read")
            plan = work.strategy.read_automatic_plan_bytes(claim.context)
            attempt = work.daily_products.read(claim.context.attempt_id)
            work.rollback()
        # Parse the bounded receipt only after the read transaction closes.
        result = self._decode(claim, plan, attempt, raw)
        self._check(claim)
        return result

    def advance(
        self,
        claim: ProductJobClaim,
        previous: ProductPhaseProgress,
        action: PhaseAction,
    ) -> ProductPhaseProgress:
        """Advance exactly one saved boundary, or enter a proven paused phase.

        Lost acknowledgements remain uncertain; the worker must reconcile the
        committed checkpoint rather than invoke the finished sources again.
        Authentication pauses are returned as durable outcomes, not exceptions.
        """
        self._check(claim)
        before = previous.checkpoint
        before.require_bound(
            claim.context, claim.quote, previous.execution, previous.attempt
        )
        if (
            action == "enter"
            and (before.current is not None or before.next_phase is None)
        ) or (
            action != "enter"
            and (before.current is None or before.current.phase != action)
        ):
            raise PersistenceConflictError()
        committing = False
        try:
            with self._factory(claim.context.owner_user_id) as work:
                if work.owner_user_id != claim.context.owner_user_id:
                    raise PersistenceConflictError()
                # Same established policy -> fees -> account -> job lock order.
                work.daily_products.lock_execution(required=True)
                snapshot = work.product_jobs.capture_phase(claim.context)
                current = self._decode(
                    claim, snapshot.plan, snapshot.attempt, snapshot.checkpoint
                )
                if current != previous:
                    raise PersistenceConflictError()
                self._check(claim)
                raw = work.product_jobs.execution_phase(claim.context, action)
                # Handoffs never mutate the captured plan or fee journal. A
                # committed authentication pause fences this worker, so do not
                # demand another protected read under its now-invalid lease.
                after = self._decode(
                    claim,
                    current.execution.model_dump_json().encode("utf-8"),
                    current.attempt,
                    raw,
                )
                after.checkpoint.require_continuation(before)
                if (
                    after.execution != previous.execution
                    or after.attempt != previous.attempt
                    or len(after.checkpoint.completed)
                    != len(before.completed) + (action != "enter")
                    or (
                        action == "enter"
                        and (
                            after.checkpoint.current is None
                            or after.checkpoint.current.phase != before.next_phase
                        )
                    )
                ):
                    raise PersistenceConflictError()
                committing = True
                work.commit()
        except Exception:
            if committing:
                raise ResearchCostUncertain() from None
            raise
        # A pause deliberately fences this worker. Only an acknowledged commit
        # produces this local receipt; it is not a new lease or persisted input.
        return (
            replace(after, released_worker=(claim.lease.worker_id, claim.lease.fence))
            if after.awaiting_authentication
            else after
        )
