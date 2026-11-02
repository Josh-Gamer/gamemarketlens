"""Short owned task transactions, independent of HTTP and background execution.

Inputs must already pass the existing product-specific validation. This boundary
publishes acceptance only after commit, never on a button click or a DB timeout.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import UUID

from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.product_jobs import (
    ProductJobAccepted,
    ProductJobPhase,
    ProductJobRejected,
    ProductJobStartRefused,
    PublicProductJob,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_phase import OwnedProductPhase
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)


class OwnedProductJobService:
    def __init__(
        self,
        factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
        *,
        competition_enabled: bool = False,
        on_change: Callable[[], None] | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if type(competition_enabled) is not bool:
            raise PersistenceValidationError()
        self._factory = factory
        self._competition_enabled = competition_enabled
        self._on_change = on_change
        # Inert until a v2 quote and the matching successor SQL are admitted.
        self.phases = OwnedProductPhase(factory, clock=clock)

    def accept_extension(
        self,
        context: ProductExecutionContext,
        stored: StoredProductCommand,
    ) -> ProductJobAccepted | ProductJobRejected:
        from game_market_intel.services.product_job_extension import accept_extension

        return accept_extension(
            self._owned, context, stored, competition_enabled=self._competition_enabled
        )

    def start_extension(
        self, claim: ProductJobClaim
    ) -> ProductStart | ProductJobStartRefused:
        from game_market_intel.services.product_job_extension import start_extension

        return start_extension(
            self._owned, claim, competition_enabled=self._competition_enabled
        )

    def start_report(
        self, claim: ProductJobClaim
    ) -> ProductStart | ProductJobStartRefused:
        """Commit one job-bound journal before handing it to existing execution.

        An unknown commit never authorizes dispatch or an automatic retry. The
        durable job and existing recovery machinery own that reconciliation.
        """
        command = claim.stored.command
        if not isinstance(command, ReportJobCommand):
            raise PersistenceValidationError()
        with self._owned(claim.context.owner_user_id) as uow:
            uow.daily_products.lock_execution()
            prior = uow.daily_products.read(claim.context.attempt_id)
            if prior is not None:
                if (
                    prior.owner_user_id != claim.context.owner_user_id
                    or prior.attempt_id != claim.context.attempt_id
                    or prior.request_sha256 != claim.context.request_sha256
                    or prior.kind != "report"
                ):
                    raise PersistenceConflictError()
                if prior.original is None and claim.quote.version not in {
                    "product-job-quote-v3",
                    "product-job-quote-v4",
                }:
                    uow.rollback()
                    return ProductStart(prior, True, None)
                # Commercial phases can precede the original report. The
                # restricted resume command must prove the untouched root and
                # terminal source journals before granting any continuation.
                continued = self._resume_report(uow, claim)
                uow.commit()
                return continued
            root = uow.research_cost.policy()
            translation = (
                uow.report_translation.policy()
                if command.report_language is not None
                else None
            )
            plan = uow.daily_products.prepare_automatic(
                claim.context, command.identity.scope.research_object, root, translation
            )
            receipt = uow.product_jobs.start(
                claim, started_at=plan.created_at, plan=plan
            )
            if isinstance(receipt, ProductJobStartRefused):
                uow.rollback()
                return receipt
            if receipt.replayed:
                uow.rollback()
                return ProductStart(receipt.attempt, True, None)
            uow.commit()
        return ProductStart(
            receipt.attempt, False, plan.model_plan, automatic_plan=plan
        )

    @staticmethod
    def _resume_report(
        uow: PostgresqlAuthenticatedPersistenceUnitOfWork, claim: ProductJobClaim
    ) -> ProductStart:
        receipt = uow.product_jobs.resume(claim)
        raw = uow.strategy.read_automatic_plan_bytes(claim.context)
        if raw is None:
            raise PersistenceConflictError()
        plan = AutomaticResearchPlan.model_validate_json(raw)
        # SQL checked the current uniform policy, source/cost authority and the
        # exact saved original. Reuse its immutable clock and stage inventory.
        plan.require_bound(claim.context, plan.policy, claim.lease.claimed_at)
        claim.quote.require_same_plan(ProductJobQuote.automatic(plan))
        attempt = receipt.attempt
        if (
            plan.created_at != attempt.created_at
            or plan.deadline_at != attempt.expires_at
            or plan.budget != attempt.execution_budget
            or tuple((s.stage, s.reserved_units, s.cost_policy) for s in plan.stages)
            != tuple((s.stage, s.reserved_units, s.cost_policy) for s in attempt.stages)
        ):
            raise PersistenceConflictError()
        return ProductStart(
            attempt,
            False,
            plan.model_plan,
            automatic_plan=plan,
            resumed=True,
            collection_run_id=receipt.collection_run_id,
        )

    @contextmanager
    def _owned(
        self, owner: UUID
    ) -> Iterator[PostgresqlAuthenticatedPersistenceUnitOfWork]:
        with self._factory(owner) as uow:
            if uow.owner_user_id != owner:
                raise PersistenceValidationError()
            yield uow

    def checkpoint(
        self,
        context: ProductExecutionContext,
        phase: ProductJobPhase,
        report_id: str | None = None,
    ) -> PublicProductJob:
        with self._owned(context.owner_user_id) as uow:
            # Take the shared execution locks before fresh authorization locks
            # the owner. Otherwise a checkpoint waiting for cost settlement can
            # hold the owner row and obstruct the independent lease heartbeat.
            uow.daily_products.lock_execution()
            result = uow.product_jobs.checkpoint(context, phase, report_id)
            uow.commit()
        return result

    def read(self, owner: UUID, request_id: UUID) -> PublicProductJob | None:
        with self._owned(owner) as uow:
            result = uow.product_jobs.read(request_id)
            uow.rollback()
        return result

    def list(
        self,
        owner: UUID,
        *,
        limit: int = 20,
        before: tuple[datetime, UUID] | None = None,
    ) -> tuple[PublicProductJob, ...]:
        with self._owned(owner) as uow:
            result = uow.product_jobs.list(limit=limit, before=before)
            uow.rollback()
        return result

    def cancel(self, owner: UUID, request_id: UUID) -> PublicProductJob | None:
        with self._owned(owner) as uow:
            result = uow.product_jobs.cancel(request_id)
            uow.commit()
        if result is not None and self._on_change is not None:
            self._on_change()
        return result

    def reauthorize(self, owner: UUID, request_id: UUID) -> PublicProductJob | None:
        with self._owned(owner) as uow:
            result = uow.product_jobs.reauthorize(request_id)
            uow.commit()
        return result

    def replay_request(
        self, context: ProductExecutionContext
    ) -> ProductJobAccepted | None:
        """Read-only retry lookup; never renews a deadline or issues a plan."""
        with self._owned(context.owner_user_id) as uow:
            result = uow.product_jobs.replay_request(context)
            uow.rollback()
        return result

    def replay(
        self,
        context: ProductExecutionContext,
        stored: StoredProductCommand,
    ) -> ProductJobAccepted | None:
        """Check exact replay before evaluating a fresh execution policy."""
        with self._owned(context.owner_user_id) as uow:
            result = (
                uow.product_jobs.replay(context, stored)
                if uow.product_jobs.read(context.attempt_id) is not None
                else None
            )
            uow.rollback()
        return result

    def accept_report_request(
        self,
        context: ProductExecutionContext,
        prepare: Callable[
            [PostgresqlAuthenticatedPersistenceUnitOfWork], StoredProductCommand
        ],
    ) -> ProductJobAccepted | ProductJobRejected:
        """Prepare identity, release its locks, then quote and atomically admit.

        Existing trial preparation takes the shared execution mutex. Commit its
        verified grant updates before compiling a candidate; no plan, queue hold
        or provider operation has been issued. The second owned transaction
        rechecks replay, current authority and cost before publishing acceptance.
        One-shot supplement IO keeps its independent preparation boundary.
        """
        with self._owned(context.owner_user_id) as uow:
            replay = uow.product_jobs.preflight(context)
            if replay is not None:
                if (
                    isinstance(replay, ProductJobAccepted)
                    and replay.job.kind != "report"
                ):
                    raise PersistenceConflictError()
                uow.rollback()
                return replay
            stored = prepare(uow)
            if not isinstance(stored.command, ReportJobCommand):
                raise PersistenceValidationError()
            uow.commit()
        with self._owned(context.owner_user_id) as uow:
            replay = uow.product_jobs.preflight(context)
            if replay is not None:
                if (
                    isinstance(replay, ProductJobAccepted)
                    and replay.job.kind != "report"
                ):
                    raise PersistenceConflictError()
                uow.rollback()
                return replay
            return self._admit_report(uow, context, stored)

    def accept_report(
        self, context: ProductExecutionContext, stored: StoredProductCommand
    ) -> ProductJobAccepted | ProductJobRejected:
        """Admit already validated input after independent supplement preparation.

        An exact existing task is returned before reading a new policy or cost.
        """
        if not isinstance(stored.command, ReportJobCommand):
            raise PersistenceValidationError()
        with self._owned(context.owner_user_id) as uow:
            if uow.product_jobs.read(context.attempt_id) is not None:
                replay = uow.product_jobs.replay(context, stored)
                uow.rollback()
                return replay
            return self._admit_report(uow, context, stored)

    @staticmethod
    def _admit_report(
        uow: PostgresqlAuthenticatedPersistenceUnitOfWork,
        context: ProductExecutionContext,
        stored: StoredProductCommand,
    ) -> ProductJobAccepted | ProductJobRejected:
        command = stored.command
        if not isinstance(command, ReportJobCommand):
            raise PersistenceValidationError()
        # Candidate compilation does not issue a plan or reserve execution.
        # Atomic admission revalidates the quote under its existing lock.
        root = uow.research_cost.policy()
        translation = (
            uow.report_translation.policy()
            if command.report_language is not None
            else None
        )
        candidate = uow.daily_products.prepare_automatic(
            context, command.identity.scope.research_object, root, translation
        )
        quote = ProductJobQuote.automatic(candidate)
        quote.require_command(stored, candidate.created_at)
        result = uow.product_jobs.admit(context, stored, quote)
        if isinstance(result, ProductJobAccepted) and not result.replayed:
            uow.commit()
        else:
            uow.rollback()
        return result

    def accept_validated(
        self,
        context: ProductExecutionContext,
        stored: StoredProductCommand,
        quote: ProductJobQuote,
    ) -> ProductJobAccepted | ProductJobRejected:
        with self._owned(context.owner_user_id) as uow:
            result = uow.product_jobs.admit(context, stored, quote)
            if isinstance(result, ProductJobAccepted) and not result.replayed:
                uow.commit()
            else:
                uow.rollback()
        return result
