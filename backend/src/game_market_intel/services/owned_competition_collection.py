"""Own one admitted competition collection from saved originals to publication.

This composes the dormant B components; production activation still requires the
successor schema and server-selected product plan. Source collection never joins
the model queue, marks a product successful, or regenerates comparison reports.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from game_market_intel.authentication.business_session import (
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.automatic_strategy_inputs import prepare_target
from game_market_intel.research_reports.competition_bindings import history_subject
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.product_execution import (
    current_product_execution,
    product_execution_scope,
)
from game_market_intel.research_reports.strategy_contract import (
    StrategyBundle,
    fingerprint,
)
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.services.automatic_collection_accounting import (
    AutomaticCollectionAccounting,
)
from game_market_intel.services.competition_accounting import (
    CompetitionCollectionAccounting,
)
from game_market_intel.services.competition_collection import (
    CandidateExpansion,
    collect_competition,
)
from game_market_intel.services.owned_strategy import StrategyUnitOfWork
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competition_profile_source import (
    CompetitiveProfileSource,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


@dataclass(frozen=True, slots=True, repr=False)
class CollectedCompetition:
    bundle: CompetitionBundle
    receipt: CompetitionCollectionRun


async def _drain[T](task: asyncio.Task[T]) -> tuple[T, bool]:
    """Keep the exact mutation outcome even after repeated caller cancellation."""
    cancelled = False
    while True:
        try:
            return await asyncio.shield(task), cancelled
        except asyncio.CancelledError:
            if task.cancelled():
                raise
            cancelled = True


class OwnedCompetitionCollection:
    def __init__(
        self,
        factory: Callable[[UUID], StrategyUnitOfWork],
        executor: ResearchReportSyncExecutor,
        source_gate: SourceAcquisitionGate,
        *,
        profiles: CompetitiveProfileSource | None,
        history: CompetitiveHistorySource | None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._factory, self._executor, self._gate = factory, executor, source_gate
        self._profiles, self._history, self._clock = profiles, history, clock

    def _prepare(
        self,
        operation: ResearchCostOperation,
        request: CompetitionRequest,
        plan: CompetitionPlan,
        check: Callable[[], None],
    ) -> tuple[StrategyBundle, dict[str, bytes], dict[str, str]]:
        check()
        with (
            authorization_scope(operation.authorization),
            completion_scope(False),
            self._factory(operation.owner) as uow,
        ):
            uow.daily_products.lock_execution(required=True)
            snapshots = {
                row.report_id: uow.automatic_reports.read_active_snapshot(row.report_id)
                for row in request.selections
            }
            uow.rollback()
        # Full validation and history binding run on the worker after SQL closes.
        originals = {
            key: snapshot.validate().report_json_bytes
            for key, snapshot in snapshots.items()
        }
        base = build_bundle(
            request, originals, plan.model_plan.source_grants, now=self._clock()
        )
        subjects = {
            row.request.sha256: history_subject(base, row.request, originals)
            for row in plan.histories
        }
        check()
        return base, originals, subjects

    def _register(
        self,
        report_id: str,
        operation: ResearchCostOperation,
        request: CompetitionRequest,
        plan: CompetitionPlan,
        binding: str,
        translation_required: bool,
        check: Callable[[], None],
    ) -> CompetitionCollectionRun:
        product = operation.product
        if product is None:
            raise ResearchCostUnavailable()
        check()
        committing = False
        try:
            with (
                authorization_scope(operation.authorization),
                product_execution_scope(product),
                completion_scope(False),
                self._factory(operation.owner) as uow,
            ):
                uow.daily_products.lock_execution(required=True)
                receipt = uow.strategy.register_collection(
                    report_id,
                    operation.operation_id,
                    product,
                    original_sha256=request.selections[0].original_sha256,
                    binding=binding,
                    plan=plan,
                    translation_required=translation_required,
                )
                # Registration is idempotent, but executing it again is not a
                # permit to repeat already dispatched calls or reopen a result.
                if receipt.state != "collecting" or any(
                    row.state != "reserved" for row in receipt.collection_receipts
                ):
                    raise ResearchCostUnavailable()
                check()
                committing = True
                uow.commit()
            return receipt
        except Exception:
            if committing:
                raise ResearchCostUncertain() from None
            raise

    async def execute(
        self,
        report_id: str,
        operation: ResearchCostOperation,
        request: CompetitionRequest,
        plan: CompetitionPlan,
        *,
        translation_required: bool,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> CollectedCompetition:
        proof = current_authorization()
        if (
            proof is None
            or proof != operation.authorization
            or proof.owner != operation.owner
            or operation.product is None
            or current_product_execution(operation.owner) != operation.product
            or operation.execution is None
            or operation.policy != plan.model_plan.cost
            or not plan.supports_collection_lifecycle
            or request.selections[0].report_id != report_id
            or type(translation_required) is not bool
            or not self._gate.scheduled
            or (bool(plan.profiles) and self._profiles is None)
            or (bool(plan.histories) and self._history is None)
        ):
            raise ResearchCostUnavailable()

        def check() -> None:
            plan.require_current(operation.owner, self._clock())
            if cancelled() or self._clock() >= proof.admission_deadline:
                raise ResearchCostUnavailable()

        check()
        base, originals, subjects = await self._executor.run(
            lambda: self._prepare(operation, request, plan, check)
        )
        binding = fingerprint(
            [str(operation.owner), request.model_dump(mode="json"), plan.sha256]
        )
        accounting = CompetitionCollectionAccounting(
            self._factory,
            self._executor,
            report_id,
            binding,
            plan,
            operation,
            check=check,
        )
        # The DB binds this run to the exact product, original and current plan.
        # Unknown commit acknowledgement never starts collection or retries.
        started = asyncio.get_running_loop().time()
        source_seconds = CompetitionBudget(
            len(plan.profiles), len(plan.histories)
        ).source_work_seconds
        receipt, was_cancelled = await _drain(
            asyncio.create_task(
                self._executor.run(
                    lambda: self._register(
                        report_id,
                        operation,
                        request,
                        plan,
                        binding,
                        translation_required,
                        check,
                    )
                )
            )
        )
        return await self._collect_registered(
            operation,
            request,
            plan,
            accounting,
            receipt,
            base,
            originals,
            subjects,
            started=started,
            source_seconds=source_seconds,
            was_cancelled=was_cancelled,
            check=check,
        )

    async def _collect_registered(
        self,
        operation: ResearchCostOperation,
        request: CompetitionRequest,
        plan: CompetitionPlan,
        accounting: CompetitionCollectionAccounting,
        receipt: CompetitionCollectionRun,
        base: StrategyBundle,
        originals: dict[str, bytes],
        subjects: dict[str, str],
        *,
        started: float,
        source_seconds: int,
        was_cancelled: bool,
        check: Callable[[], None],
        candidate_expansion: CandidateExpansion | None = None,
    ) -> CollectedCompetition:
        # Both fixed and automatic plans share cancellation, deadlines and
        # publication. Registration does not create a second product lifecycle.
        if was_cancelled:
            await _drain(asyncio.create_task(accounting.close()))
            raise asyncio.CancelledError()
        try:
            check()
            # Do not grant a fresh full budget after registration/network delay.
            remaining = min(
                (
                    receipt.deadline_at - timedelta(seconds=30) - self._clock()
                ).total_seconds(),
                started + source_seconds - asyncio.get_running_loop().time(),
            )
            if remaining <= 0:
                raise ResearchCostUnavailable()
        except Exception:
            await _drain(asyncio.create_task(accounting.close()))
            raise

        bundle = await collect_competition(
            request,
            base,
            plan,
            accounting,
            profiles=self._profiles,
            history=self._history,
            history_subjects=subjects,
            source_gate=self._gate,
            operation=operation.operation_id,
            source_deadline=asyncio.get_running_loop().time() + remaining,
            clock=self._clock,
            check=check,
            candidate_expansion=candidate_expansion,
        )
        # Collector owns failure closure through provider cleanup. From here we
        # own publication: drain cancellation, and never close an unknown save.
        try:
            saved, was_cancelled = await _drain(
                asyncio.create_task(
                    accounting.publish(
                        bundle,
                        expected_base=base,
                        originals=originals,
                        clock=self._clock,
                    )
                )
            )
        except (ResearchCostUncertain, asyncio.CancelledError):
            raise
        except Exception:
            await _drain(asyncio.create_task(accounting.close()))
            raise
        if was_cancelled:
            raise asyncio.CancelledError()
        return CollectedCompetition(bundle, saved)

    def _register_automatic(
        self,
        operation: ResearchCostOperation,
        execution: AutomaticResearchPlan,
        target: AutomaticCollectionBinding,
        original: bytes,
        check: Callable[[], None],
    ) -> AutomaticCollectionRun:
        product = operation.product
        if product is None:
            raise ResearchCostUnavailable()
        check()
        prepared = prepare_target(execution, target, original)
        committing = False
        try:
            with (
                authorization_scope(operation.authorization),
                product_execution_scope(product),
                completion_scope(False),
                self._factory(operation.owner) as uow,
            ):
                uow.daily_products.lock_execution(required=True)
                receipt = uow.strategy.register_automatic_target(
                    prepared, operation.operation_id
                )
                if receipt.state != "collecting" or any(
                    row.state != "reserved" for row in receipt.collection_receipts
                ):
                    raise ResearchCostUnavailable()
                check()
                committing = True
                uow.commit()
            return receipt
        except Exception:
            if committing:
                raise ResearchCostUncertain() from None
            raise

    async def execute_automatic(
        self,
        operation: ResearchCostOperation,
        request: CompetitionRequest,
        execution: AutomaticResearchPlan,
        target: AutomaticCollectionBinding,
        *,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> CollectedCompetition:
        """Compose an admitted automatic source phase, without model admission.

        The product owner must persist the execution before calling this path.
        SQL rechecks that journal, current policy, original, session and budget;
        a supplied plan alone cannot authorize collection or resume a prior run.
        """
        proof, product, plan = current_authorization(), operation.product, target.plan
        if (
            proof is None
            or proof != operation.authorization
            or proof.owner != operation.owner
            or product is None
            or current_product_execution(operation.owner) != product
            or operation.execution is None
            or operation.policy != execution.model_plan.cost
            or target.phase != "target"
            or target.execution_sha256 != execution.sha256
            or plan is None
            or plan.model_plan != execution.model_plan
            or len(request.selections) != 1
            or request.selections[0].report_id != target.original_report_id
            or request.selections[0].original_sha256 != target.original_sha256
            or request.choices
            or request.maximum_comparisons != execution.policy.maximum_comparisons
            or request.history_days != execution.policy.history_days
            or request.as_of < execution.created_at
            or not self._gate.scheduled
            or (bool(plan.profiles) and self._profiles is None)
            or (bool(plan.histories) and self._history is None)
        ):
            raise ResearchCostUnavailable()

        def check() -> None:
            execution.require_bound(product, execution.policy, self._clock())
            plan.require_current(operation.owner, self._clock())
            if cancelled() or self._clock() >= proof.admission_deadline:
                raise ResearchCostUnavailable()

        def prepare() -> tuple[StrategyBundle, dict[str, bytes], dict[str, str]]:
            base, originals, subjects = self._prepare(operation, request, plan, check)
            expected = bind_target_collection(
                execution,
                product,
                execution.policy,
                report_id=target.original_report_id,
                original_sha256=target.original_sha256,
                original_bytes=originals[target.original_report_id],
                now=self._clock(),
            )
            if target != expected:
                raise ResearchCostUnavailable()
            return base, originals, subjects

        check()
        base, originals, subjects = await self._executor.run(prepare)
        started = asyncio.get_running_loop().time()
        source_seconds = CompetitionBudget(
            execution.budget.profiles, execution.budget.histories
        ).source_work_seconds
        receipt, was_cancelled = await _drain(
            asyncio.create_task(
                self._executor.run(
                    lambda: self._register_automatic(
                        operation,
                        execution,
                        target,
                        originals[target.original_report_id],
                        check,
                    )
                )
            )
        )
        accounting = AutomaticCollectionAccounting(
            self._factory,
            self._executor,
            execution,
            target,
            receipt,
            operation,
            check=check,
            clock=self._clock,
        )
        return await self._collect_registered(
            operation,
            request,
            plan,
            accounting,
            receipt,
            base,
            originals,
            subjects,
            started=started,
            source_seconds=source_seconds,
            was_cancelled=was_cancelled,
            check=check,
            candidate_expansion=accounting,
        )
