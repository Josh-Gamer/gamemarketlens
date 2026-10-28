"""Durable admission and replay before any product source/model dispatch."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    ProductStage,
    StageCharge,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.competition_product_authority import (
    CompetitionProductAuthority,
)
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostPolicy,
)
from game_market_intel.research_reports.joint_contract import SourceOutcome
from game_market_intel.research_reports.models import ResearchObject
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)


@dataclass(frozen=True, slots=True, repr=False)
class ProductStart:
    attempt: ProductAttempt
    replayed: bool
    strategy_plan: StrategyPlan | None
    competition_authority: CompetitionProductAuthority | None = None
    automatic_plan: AutomaticResearchPlan | None = None
    resumed: bool = False
    collection_run_id: UUID | None = None

    @property
    def context(self) -> ProductExecutionContext:
        return ProductExecutionContext(
            self.attempt.owner_user_id,
            self.attempt.attempt_id,
            self.attempt.request_sha256,
        )


def _charge(
    stage: ProductStage, cost_stage: CostStage, policy: ResearchCostPolicy
) -> StageCharge:
    return StageCharge(
        stage=stage,
        state="planned",
        reserved_units=policy.reserve(cost_stage),
        cost_policy=policy,
    )


def select_competition_authority(
    uow: PostgresqlAuthenticatedPersistenceUnitOfWork,
    *,
    enabled: bool,
    now: datetime,
    kind: Literal["report", "strategy"],
    model_plan: StrategyPlan | None,
) -> CompetitionProductAuthority | None:
    """Select the server catalog before reserving a new product.

    Disabled composition preserves A without reading a newer database function.
    An absent catalog permits A; a stale or malformed enabled catalog fails.
    """
    if not enabled or model_plan is None:
        return None
    authority = uow.strategy.competition_plan()
    if authority is not None:
        authority.require_current(uow.owner_user_id, now, kind, model_plan)
    return authority


class OwnedProductRequestService:
    """Admission only; B composition is disabled until its schema is admitted."""

    def __init__(
        self,
        factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
        *,
        clock: Callable[[], datetime],
        competition_enabled: bool = False,
        automatic_enabled: bool = False,
    ) -> None:
        if type(competition_enabled) is not bool or type(automatic_enabled) is not bool:
            raise PersistenceValidationError()
        self._factory, self._clock = factory, clock
        self._competition_enabled = competition_enabled
        self._automatic_enabled = automatic_enabled

    def read(self, owner: UUID, attempt_id: UUID) -> ProductAttempt | None:
        """Owned status only: no cleanup, policy refresh, write or dispatch."""
        with self._factory(owner) as uow:
            if uow.owner_user_id != owner:
                raise PersistenceValidationError()
            attempt = uow.daily_products.read(attempt_id)
            uow.rollback()
        return attempt

    def record_evidence_refusal(
        self,
        context: ProductExecutionContext,
        run_id: UUID,
        outcomes: tuple[SourceOutcome, ...],
    ) -> None:
        """Save explicit source refusal before the paid context fences its work."""
        with self._factory(context.owner_user_id) as uow:
            if uow.owner_user_id != context.owner_user_id:
                raise PersistenceValidationError()
            recorded = uow.daily_products.record_evidence_refusal(
                context, run_id, outcomes
            )
            if recorded is None:
                uow.rollback()
            else:
                uow.commit()

    def close_unfinished(self, context: ProductExecutionContext) -> ProductAttempt:
        """Close only after request-owned workers exit; SQL verifies every fence.

        This is not a cancellation or refund API. An executing linked operation
        makes the transaction fail; expiry/recovery retains its original risk.
        """
        # A closed journal cannot reopen. Observe it in a separate owned read
        # transaction so a completed task does not compete for the global lock.
        # An unfinished observation grants no write authority: re-read under the
        # original execution lock below before asking SQL to fence and close.
        prior = self.read(context.owner_user_id, context.attempt_id)
        if prior is None or prior.request_sha256 != context.request_sha256:
            raise PersistenceConflictError()
        if prior.closed_at is not None:
            return prior
        with self._factory(context.owner_user_id) as uow:
            if uow.owner_user_id != context.owner_user_id:
                raise PersistenceValidationError()
            uow.daily_products.lock_execution()
            attempt = uow.daily_products.read(context.attempt_id)
            if attempt is None or attempt.request_sha256 != context.request_sha256:
                raise PersistenceConflictError()
            if attempt.closed_at is not None:
                uow.rollback()
                return attempt
            closed = uow.daily_products.fail_after_fencing(context.attempt_id)
            uow.commit()
        return closed

    def begin_extension(
        self,
        context: ProductExecutionContext,
        report_id: str,
        kind: Literal["translation", "strategy"],
    ) -> ProductStart:
        from game_market_intel.services.product_extension_admission import (
            begin_extension,
        )

        return begin_extension(
            self._factory,
            self._clock,
            context,
            report_id,
            kind,
            competition_enabled=self._competition_enabled,
        )

    def begin(
        self,
        context: ProductExecutionContext,
        *,
        language: ReportLanguage | None,
        strategy_enabled: bool,
        selected: ResearchObject | None = None,
    ) -> ProductStart:
        """Only a newly committed attempt grants this caller permission to run.

        Replays return the original state even after policy changes or midnight.
        They never resume a model, recollect a source or obtain another queue slot.
        """
        with self._factory(context.owner_user_id) as uow:
            if uow.owner_user_id != context.owner_user_id:
                raise PersistenceValidationError()
            uow.daily_products.lock_execution()
            prior = uow.daily_products.read(context.attempt_id)
            if prior is not None:
                if (
                    prior.request_sha256 != context.request_sha256
                    or prior.kind != "report"
                ):
                    raise PersistenceConflictError()
                uow.rollback()
                return ProductStart(prior, True, None)
            root = uow.research_cost.policy()
            root.check_execution()
            if self._automatic_enabled:
                if not strategy_enabled or selected is None:
                    raise PersistenceValidationError()
                translation = (
                    uow.report_translation.policy() if language is not None else None
                )
                reserved = uow.daily_products.reserve_automatic(
                    context, selected, root, translation
                )
                execution = reserved.automatic_plan
                if (
                    reserved.replayed
                    or execution is None
                    or execution.owner_user_id != context.owner_user_id
                    or execution.attempt_id != context.attempt_id
                    or execution.request_sha256 != context.request_sha256
                    or execution.selected_object_sha256
                    != fingerprint(selected.model_dump(mode="json"))
                    or execution.root_cost != root
                    or execution.translation_cost != translation
                    or reserved.attempt.owner_user_id != context.owner_user_id
                    or reserved.attempt.attempt_id != context.attempt_id
                    or reserved.attempt.request_sha256 != context.request_sha256
                    or reserved.attempt.created_at != execution.created_at
                    or reserved.attempt.stages != execution.stages
                    or reserved.attempt.execution_budget != execution.budget
                ):
                    raise PersistenceConflictError()
                uow.commit()
                return ProductStart(
                    reserved.attempt,
                    False,
                    execution.model_plan,
                    automatic_plan=execution,
                )
            stages = [
                _charge("extraction", "extraction", root),
                _charge("synthesis", "synthesis", root),
            ]
            plan = uow.strategy.plan() if strategy_enabled else None
            if plan is not None:
                plan.require_current(context.owner_user_id, self._clock())
                stages.extend(
                    (
                        _charge("strategic_synthesis", "extraction", plan.cost),
                        _charge("strategic_review", "synthesis", plan.cost),
                    )
                )
            if language is not None:
                translation = uow.report_translation.policy()
                stages.append(_charge("language", "translation", translation))
            authority = select_competition_authority(
                uow,
                enabled=self._competition_enabled,
                now=self._clock(),
                kind="report",
                model_plan=plan,
            )
            reserved = uow.daily_products.reserve(
                context.attempt_id,
                context.request_sha256,
                "report",
                tuple(stages),
                execution_budget=authority.budget if authority is not None else None,
            )
            if reserved.replayed:
                # Canonical locks make a first-writer change here impossible.
                raise PersistenceConflictError()
            uow.commit()
        return ProductStart(reserved.attempt, False, plan, authority)
