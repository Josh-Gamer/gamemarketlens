"""Saved strategic extension through authenticated UoWs and durable role permits."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol
from uuid import UUID, uuid4

from game_market_intel.authentication.business_session import (
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import ProviderResponseMetadata
from game_market_intel.research_reports.model_execution import ModelExecutionFactory
from game_market_intel.research_reports.model_queue import ModelQueue
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_figures import SavedStrategy
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    build_bundle,
)
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_provider import StrategyCostClient
from game_market_intel.research_reports.strategy_receipt import (
    StrategyAction,
    StrategyReceipt,
    StrategyStage,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from game_market_intel.storage.report_history_ports import (
    AuthenticatedAutomaticReportRepository,
)


class StrategyUnitOfWork(Protocol):
    @property
    def automatic_reports(self) -> AuthenticatedAutomaticReportRepository: ...
    @property
    def strategy(self) -> PostgresqlStrategyRepository: ...
    def __enter__(self) -> StrategyUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


@dataclass(frozen=True, slots=True, repr=False)
class StrategyView:
    original: bytes
    saved: SavedStrategy | None
    saved_receipt: StrategyReceipt | None
    latest_attempt: StrategyReceipt | None


class StrategyExecutionFailed(RuntimeError):
    def __init__(self, receipt: StrategyReceipt | None) -> None:
        super().__init__("Strategic research did not complete.")
        self.receipt = receipt


class _Execution:
    def __init__(
        self,
        factory: Callable[[UUID], StrategyUnitOfWork],
        report_id: str,
        binding: str,
        plan: StrategyPlan,
        operation: ResearchCostOperation,
    ) -> None:
        self.factory, self.report_id, self.binding = factory, report_id, binding
        self.plan, self.operation = plan, operation

    def command(
        self,
        action: StrategyAction,
        *,
        stage: StrategyStage | None = None,
        amount: int | None = None,
        payload: bytes | None = None,
    ) -> StrategyReceipt:
        operation = self.operation
        commit_attempted = False
        try:
            with (
                authorization_scope(operation.authorization),
                completion_scope(action in {"settle", "fail"}),
                self.factory(operation.owner) as uow,
            ):
                receipt = uow.strategy.command(
                    self.report_id,
                    operation.operation_id,
                    action,
                    binding=self.binding,
                    plan=self.plan,
                    stage=stage,
                    amount=amount,
                    payload=payload,
                )
                if receipt is None:
                    raise ResearchCostUnavailable()
                commit_attempted = True
                uow.commit()
            if action in {"complete", "fail"} and operation.execution is not None:
                operation.execution.finish()
            return receipt
        except Exception:
            if commit_attempted:
                raise ResearchCostUncertain() from None
            raise

    def dispatch(self, operation: ResearchCostOperation, stage: CostStage) -> None:
        if operation is not self.operation or stage == "translation":
            raise ResearchCostUnavailable()
        role: StrategyStage = "synthesis" if stage == "extraction" else "review"
        receipt = self.command("dispatch", stage=role)
        state = receipt.synthesis_state if role == "synthesis" else receipt.review_state
        if state != "dispatched":
            raise ResearchCostUnavailable()

    def settle(
        self, operation: ResearchCostOperation, stage: CostStage, amount: int
    ) -> None:
        if operation is not self.operation or stage == "translation":
            raise ResearchCostUnavailable()
        role: StrategyStage = "synthesis" if stage == "extraction" else "review"
        receipt = self.command("settle", stage=role, amount=amount)
        spent = receipt.synthesis_spent if role == "synthesis" else receipt.review_spent
        if spent != amount:
            raise ResearchCostUncertain()


class OwnedStrategyService:
    def __init__(
        self,
        factory: Callable[[UUID], StrategyUnitOfWork],
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_id: Callable[[], UUID] = uuid4,
        execution_factory: ModelExecutionFactory | None = None,
        queue: ModelQueue | None = None,
    ) -> None:
        self._queue = queue
        self._factory, self._clock, self._new_id = factory, clock, new_id
        self._execution_factory = execution_factory

    def read(
        self, owner: UUID, report_id: str, *, run_id: UUID | None = None
    ) -> StrategyView:
        with self._factory(owner) as uow:
            original = uow.automatic_reports.read_active_snapshot(report_id)
            latest = uow.strategy.command(report_id, None, "inspect")
            stored = uow.strategy.read_snapshot(report_id, run_id)
            originals = {report_id: original}
            if stored is not None:
                for selected in stored[0].reports:
                    if selected not in originals:
                        originals[selected] = (
                            uow.automatic_reports.read_active_snapshot(selected)
                        )
            uow.rollback()
        canonical = original.validate().report_json_bytes
        if stored is None:
            if run_id is not None:
                raise ResearchCostUnavailable()
            return StrategyView(canonical, None, None, latest)
        payload, receipt = stored
        saved = payload.validate(report_id, receipt)
        for subject in saved.artifact.bundle.scope.subjects:
            raw = (
                canonical
                if subject.original_report_id == report_id
                else originals[subject.original_report_id].validate().report_json_bytes
            )
            if hashlib.sha256(raw).hexdigest() != subject.original_sha256:
                raise ResearchCostUnavailable()
        return StrategyView(canonical, saved, receipt, latest)

    def available_plan(self, owner: UUID) -> StrategyPlan | None:
        with self._factory(owner) as uow:
            plan = uow.strategy.plan()
        if plan is not None:
            plan.require_current(owner, self._clock())
        return plan

    def execute(
        self,
        owner: UUID,
        report_id: str,
        request: StrategyRequest,
        *,
        client: OpenAIClient,
        prior: UUID | None = None,
        cancelled: Callable[[], bool] = lambda: False,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
    ) -> StrategyView:
        proof = current_authorization()
        if (
            proof is None
            or proof.owner != owner
            or request.selections[0].report_id != report_id
            or cancelled()
        ):
            raise ResearchCostUnavailable()
        started = time.monotonic()
        run_id = self._new_id()
        recorder = (
            self._execution_factory(run_id, owner, proof)
            if self._execution_factory is not None
            else None
        )
        binding = fingerprint([str(owner), request.model_dump(mode="json")])
        if self._queue is not None:
            self._queue.acquire(owner, "strategy", run_id, cancelled=cancelled)
        commit_attempted = False
        try:
            # Admission is checked again after leaving the durable queue.
            with self._factory(owner) as uow:
                plan = uow.strategy.plan()
                if plan is None:
                    raise ResearchCostUnavailable()
                plan.require_current(owner, self._clock())
                originals = {
                    row.report_id: uow.automatic_reports.read_active(
                        row.report_id
                    ).report_json_bytes
                    for row in request.selections
                }
                bundle = build_bundle(
                    request, originals, plan.source_grants, now=self._clock()
                )
                if (
                    bundle.synthetic != plan.cost.synthetic
                    or not any(row.model_allowed for row in bundle.evidence)
                    or cancelled()
                ):
                    raise ResearchCostUnavailable()
                receipt = uow.strategy.command(
                    report_id,
                    run_id,
                    "reserve",
                    binding=binding,
                    plan=plan,
                    request=request,
                    prior=prior,
                )
                if receipt is None or receipt.state != "reserved":
                    raise ResearchCostUnavailable()
                commit_attempted = True
                uow.commit()
        except Exception:
            if self._queue is not None:
                self._queue.cancel(owner, "strategy", run_id)
            if commit_attempted:
                raise ResearchCostUncertain() from None
            raise
        operation = ResearchCostOperation(
            run_id,
            owner,
            plan.cost,
            authorization=proof,
            execution=recorder,
        )
        execution = _Execution(self._factory, report_id, binding, plan, operation)

        def check() -> None:
            plan.require_current(owner, self._clock())
            if (
                cancelled()
                or time.monotonic() - started >= plan.deadline_seconds
                or self._clock() >= proof.deadline
            ):
                raise ResearchCostUnavailable()

        try:
            check()
            bounded = StrategyCostClient(
                client, execution, operation, plan, check=check, on_response=on_response
            )
            saved = generate_strategy(
                bundle,
                client=bounded,
                model=plan.cost.model,
                run_id=run_id,
                clock=self._clock,
                check=check,
            )
            check()
            if saved.artifact.bundle != bundle:
                raise ResearchCostUnavailable()
            receipt = execution.command(
                "complete", payload=saved.model_dump_json().encode("utf-8")
            )
            if receipt.state != "completed":
                raise ResearchCostUnavailable()
        except Exception:
            failed = None
            try:
                failed = execution.command("fail")
            except Exception:
                pass  # Unknown commit/usage remains held; never replay a provider call.
            raise StrategyExecutionFailed(failed) from None
        return self.read(owner, report_id, run_id=run_id)
