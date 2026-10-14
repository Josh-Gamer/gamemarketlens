"""Commit automatic expansion through the existing owned accounting worker."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.competition_plan import (
    CollectionCall,
    CompetitionPlan,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.competition_accounting import (
    CompetitionCollectionAccounting,
)
from game_market_intel.services.owned_strategy import StrategyUnitOfWork
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.storage.postgresql.automatic_candidates import (
    AutomaticCollectionPhase,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


class AutomaticCollectionAccounting(CompetitionCollectionAccounting):
    """One append attempt; uncertainty stops dispatch and permits bound closure.

    The executor must drain an in-flight worker on cancellation, as required by
    the fixed-plan accounting parent. No SQL transaction crosses provider I/O.
    This is an execution adapter, not admission, activation or an automatic retry.
    """

    def __init__(
        self,
        factory: Callable[[UUID], StrategyUnitOfWork],
        executor: ResearchReportSyncExecutor,
        execution: AutomaticResearchPlan,
        target: AutomaticCollectionBinding,
        initial: AutomaticCollectionRun,
        operation: ResearchCostOperation,
        *,
        check: Callable[[], None],
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        initial = AutomaticCollectionRun.model_validate_json(initial.model_dump_json())
        if (
            target.phase != "target"
            or target.plan is None
            or target.execution_sha256 != execution.sha256
            or initial.owner_user_id != execution.owner_user_id
            or initial.run_id != operation.operation_id
            or initial.report_id != target.original_report_id
            or initial.plan != target.plan
            or initial.binding_sha256 != target.sha256
            or initial.automatic_budget != execution.budget
            or initial.state != "collecting"
            or initial.created_at < execution.created_at
            or initial.deadline_at > execution.deadline_at
            or operation.product
            != ProductExecutionContext(
                execution.owner_user_id, execution.attempt_id, execution.request_sha256
            )
        ):
            raise ResearchCostUnavailable()
        super().__init__(
            factory,
            executor,
            initial.report_id,
            target.sha256,
            target.plan,
            operation,
            check=check,
        )
        self._execution, self._target, self._initial = execution, target, initial
        self._clock = clock
        self._phase_lock = asyncio.Lock()
        self._append_attempted = False
        self._append_committed = False
        self._stopped = False

    def require_dispatch(self, call: CollectionCall) -> None:
        if self._stopped or (self._append_attempted and not self._append_committed):
            raise ResearchCostUnavailable()
        super().require_dispatch(call)

    def _validate_phase(self, phase: AutomaticCollectionPhase) -> None:
        binding, receipt = phase.binding, phase.receipt
        if (
            receipt.owner_user_id != self._initial.owner_user_id
            or receipt.run_id != self._initial.run_id
            or receipt.report_id != self._initial.report_id
            or receipt.created_at != self._initial.created_at
            or receipt.deadline_at != self._initial.deadline_at
            or receipt.automatic_budget != self._initial.automatic_budget
            or receipt.binding_sha256 != binding.sha256
            or receipt.plan != binding.plan
            or binding.execution_sha256 != self._execution.sha256
            or binding.original_report_id != self._target.original_report_id
            or binding.original_sha256 != self._target.original_sha256
            or (
                binding != self._target
                and (
                    binding.phase != "candidates"
                    or binding.parent_sha256 != self._target.sha256
                )
            )
        ):
            raise ResearchCostUncertain()

    def _adopt_phase(self, phase: AutomaticCollectionPhase) -> None:
        assert phase.binding.plan is not None
        self._binding, self._plan = phase.binding.sha256, phase.binding.plan
        self._append_committed = phase.binding.phase == "candidates"

    def _append(self, discovery: RetainedCompetitiveProfile | None) -> CompetitionPlan:
        operation = self._operation
        self._check()
        committing = False
        try:
            with (
                authorization_scope(operation.authorization),
                completion_scope(False),
                self._factory(operation.owner) as uow,
            ):
                uow.daily_products.lock_execution(required=True)
                prior = uow.strategy.read_automatic_phase(
                    self._execution, self._target, operation.operation_id
                )
                self._validate_phase(prior)
                if prior.binding != self._target or prior.receipt.state != "collecting":
                    raise ResearchCostUnavailable()
                phase = uow.strategy.append_automatic_phase(
                    self._execution,
                    self._target,
                    prior.receipt,
                    discovery,
                    now=self._clock(),
                )
                self._validate_phase(phase)
                if phase.binding.phase != "candidates":
                    raise ResearchCostUncertain()
                self._check()
                committing = True
                uow.commit()
            # Update even if cancellation discards the worker's return value.
            # Unknown acknowledgement never reaches this point.
            self._adopt_phase(phase)
            return self._plan
        except Exception:
            if committing:
                raise ResearchCostUncertain() from None
            raise

    async def freeze(
        self, discovery: RetainedCompetitiveProfile | None
    ) -> CompetitionPlan:
        async with self._phase_lock:
            if self._append_attempted or self._stopped:
                raise ResearchCostUnavailable()
            self._append_attempted = True
            try:
                plan = await self._executor.run(lambda: self._append(discovery))
                self._check()
                return plan
            except (Exception, asyncio.CancelledError):
                self._stopped = True
                raise

    def _reconcile_for_close(self) -> None:
        operation = self._operation
        try:
            with (
                authorization_scope(operation.authorization),
                completion_scope(True),
                self._factory(operation.owner) as uow,
            ):
                uow.daily_products.lock_execution(required=True)
                phase = uow.strategy.read_automatic_phase(
                    self._execution, self._target, operation.operation_id
                )
                self._validate_phase(phase)
                uow.rollback()
            self._adopt_phase(phase)
        except Exception as error:
            raise ResearchCostUncertain() from error

    async def close(self, *, expired: bool = False) -> AutomaticCollectionRun:
        async with self._phase_lock:
            self._stopped = True
            if self._append_attempted:
                # One read reconciles old/new phase solely for closure. It never
                # resumes acquisition or repeats the append after an unknown commit.
                await self._executor.run(self._reconcile_for_close)
            receipt = await super().close(expired=expired)
            if not isinstance(receipt, AutomaticCollectionRun):
                raise ResearchCostUncertain()
            return receipt
