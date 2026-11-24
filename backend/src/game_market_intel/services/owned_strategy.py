"""Saved strategic extension through authenticated UoWs and durable role permits."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol, overload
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
from game_market_intel.research_reports.market_price_changes import (
    SavedAnalysisRef,
    SavedAnalysisVersion,
    SavedPriceComparison,
    compare_price_history,
    price_comparison_scope,
    target_history,
)
from game_market_intel.research_reports.market_price_chart import (
    SavedChartComparison,
    compared_chart,
    target_price_figure,
)
from game_market_intel.research_reports.model_execution import (
    ModelExecutionFactory,
    ModelRequestBinding,
)
from game_market_intel.research_reports.model_queue import ModelQueue
from game_market_intel.research_reports.product_execution import (
    current_product_execution,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_history_figures import HistoryFigure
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
from game_market_intel.research_reports.strategy_versions import (
    SavedResearch,
    original_bundle,
)
from game_market_intel.sources.itad_history_contract import HistorySnapshot
from game_market_intel.storage.competition_snapshot import StoredCompetitionSnapshot
from game_market_intel.storage.news_strategy_snapshot import StoredNewsStrategySnapshot
from game_market_intel.storage.postgresql.daily_product import (
    PostgresqlDailyProductRepository,
)
from game_market_intel.storage.postgresql.model_execution import (
    PostgresqlModelExecutionRepository,
)
from game_market_intel.storage.postgresql.news_outcome import (
    PostgresqlNewsOutcomeRepository,
)
from game_market_intel.storage.postgresql.product_request_registration import (
    bind_product_operation,
    confirm_product_registration,
    register_product_request,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from game_market_intel.storage.report_history_ports import (
    AuthenticatedAutomaticReportRepository,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)


class StrategyUnitOfWork(Protocol):
    @property
    def daily_products(self) -> PostgresqlDailyProductRepository: ...
    @property
    def automatic_reports(self) -> AuthenticatedAutomaticReportRepository: ...
    @property
    def model_executions(self) -> PostgresqlModelExecutionRepository: ...
    @property
    def strategy(self) -> PostgresqlStrategyRepository: ...
    @property
    def news_outcomes(self) -> PostgresqlNewsOutcomeRepository: ...
    def __enter__(self) -> StrategyUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


@dataclass(frozen=True, slots=True, repr=False)
class _OwnedPriceAnalysis:
    version: SavedAnalysisVersion
    history: HistorySnapshot | None
    figure: HistoryFigure | None


@dataclass(frozen=True, slots=True, repr=False)
class StrategyView:
    """Owned original and its validated strategy result."""

    original: bytes
    saved: SavedResearch | None
    saved_receipt: StrategyReceipt | None
    latest_attempt: StrategyReceipt | None


class StrategyExecutionFailed(RuntimeError):
    def __init__(self, receipt: StrategyReceipt | None) -> None:
        super().__init__("Strategic research did not complete.")
        self.receipt = receipt


class StrategyModelExecution:
    def __init__(
        self,
        factory: Callable[[UUID], StrategyUnitOfWork],
        report_id: str,
        binding: str,
        plan: StrategyPlan,
        operation: ResearchCostOperation,
        *,
        before_transport: Callable[[], None] = lambda: None,
    ) -> None:
        self.factory, self.report_id, self.binding = factory, report_id, binding
        self.plan, self.operation = plan, operation
        self._before_transport = before_transport

    def command(
        self,
        action: StrategyAction,
        *,
        stage: StrategyStage | None = None,
        amount: int | None = None,
        payload: bytes | None = None,
        registration: ModelRequestBinding | None = None,
    ) -> StrategyReceipt:
        if registration is not None and (
            action != "dispatch"
            or registration.stage == "translation"
            or stage
            != ("synthesis" if registration.stage == "extraction" else "review")
        ):
            raise ResearchCostUnavailable()
        operation = self.operation
        commit_attempted = False
        try:
            with (
                authorization_scope(operation.authorization),
                completion_scope(action in {"settle", "fail"}),
                self.factory(operation.owner) as uow,
            ):
                uow.daily_products.lock_execution(
                    required=operation.product is not None
                )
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
                if registration is not None:
                    state = (
                        receipt.synthesis_state
                        if stage == "synthesis"
                        else receipt.review_state
                    )
                    if state != "dispatched":
                        raise ResearchCostUnavailable()
                    register_product_request(uow, operation, "strategy", registration)
                if action == "settle" and operation.product is not None:
                    if stage is None or amount is None:
                        raise ResearchCostUnavailable()
                    uow.daily_products.settle_bound(
                        operation.product,
                        "strategy",
                        operation.operation_id,
                        "extraction" if stage == "synthesis" else "synthesis",
                        amount,
                    )
                commit_attempted = True
                uow.commit()
            if registration is not None:
                confirm_product_registration(operation, registration)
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

    def dispatch_product(
        self, operation: ResearchCostOperation, binding: ModelRequestBinding
    ) -> None:
        if operation is not self.operation or binding.stage == "translation":
            raise ResearchCostUnavailable()
        role: StrategyStage = "synthesis" if binding.stage == "extraction" else "review"
        self.command("dispatch", stage=role, registration=binding)
        try:
            self._before_transport()
        except Exception:
            # Registration committed, but this owner has not invoked transport.
            # Preserve the exact no-invocation proof; failed acknowledgement is
            # unknown and must not be replaced by a normal failure close.
            try:
                if operation.execution is None:
                    raise ResearchCostUnavailable()
                operation.execution.abandon_before_invocation(binding)
            except Exception:
                raise ResearchCostUncertain() from None
            raise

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
            original = uow.automatic_reports.read_active_snapshot(
                report_id, shared_read=True
            )
            latest = uow.strategy.command(report_id, None, "inspect")
            # read_strategy joins the same owner/report's attempts. With no
            # attempt, no saved payload can be selected. The current authorized
            # transaction fences that owner until rollback; avoid extra queries
            # holding this lock on historical reports with no strategic work.
            stored = (
                uow.strategy.read_product_snapshot(report_id, run_id, shared_read=True)
                if latest is not None
                else None
            )
            originals = {report_id: original}
            if stored is not None:
                for selected in stored[0].reports:
                    if selected not in originals:
                        originals[selected] = (
                            uow.automatic_reports.read_active_snapshot(
                                selected, shared_read=True
                            )
                        )
            uow.rollback()
        canonical = original.validate().report_json_bytes
        if stored is None:
            if run_id is not None:
                raise ResearchCostUnavailable()
            return StrategyView(canonical, None, None, latest)
        payload, receipt = stored
        if receipt.owner_user_id != owner:
            raise ResearchCostUnavailable()
        saved: SavedResearch
        if isinstance(payload, StoredNewsStrategySnapshot):
            saved = payload.validate(
                report_id, receipt, canonical=canonical, now=self._clock()
            )
        elif isinstance(payload, StoredCompetitionSnapshot):
            saved = payload.validate(report_id, receipt, now=self._clock())
        else:
            saved = payload.validate(report_id, receipt)
        for subject in original_bundle(saved).scope.subjects:
            raw = (
                canonical
                if subject.original_report_id == report_id
                else originals[subject.original_report_id].validate().report_json_bytes
            )
            if hashlib.sha256(raw).hexdigest() != subject.original_sha256:
                raise ResearchCostUnavailable()
        return StrategyView(canonical, saved, receipt, latest)

    @overload
    def compare_saved_prices(
        self, owner: UUID, baseline: SavedAnalysisRef, update: SavedAnalysisRef
    ) -> SavedPriceComparison: ...

    @overload
    def compare_saved_prices(
        self, owner: UUID, baseline: str, update: str
    ) -> SavedPriceComparison | None: ...

    def compare_saved_prices(
        self,
        owner: UUID,
        baseline: SavedAnalysisRef | str,
        update: SavedAnalysisRef | str,
    ) -> SavedPriceComparison | None:
        pair = self._saved_price_pair(owner, baseline, update)
        if pair is None:
            return None
        first, second = pair
        return compare_price_history(
            first.version,
            second.version,
            first.history,
            second.history,
            now=self._clock(),
        )

    def compare_saved_price_charts(
        self,
        owner: UUID,
        baseline: str | SavedAnalysisRef,
        update: str | SavedAnalysisRef,
    ) -> SavedChartComparison | None:
        pair = self._saved_price_pair(owner, baseline, update)
        if pair is None:
            return None
        first, second = pair
        scope = price_comparison_scope(
            first.version,
            second.version,
            first.history,
            second.history,
            now=self._clock(),
        )
        return compared_chart(scope, first.figure, second.figure)

    def _saved_price_pair(
        self,
        owner: UUID,
        baseline: SavedAnalysisRef | str,
        update: SavedAnalysisRef | str,
    ) -> tuple[_OwnedPriceAnalysis, _OwnedPriceAnalysis] | None:
        if baseline == update:
            raise ValueError("Select two distinct saved versions.")

        def read_version(
            selection: SavedAnalysisRef | str,
        ) -> tuple[
            str,
            SavedAnalysisVersion | None,
            HistorySnapshot | None,
            HistoryFigure | None,
        ]:
            report = selection if isinstance(selection, str) else selection.report_id
            run = None if isinstance(selection, str) else selection.run_id
            view = self.read(owner, report, run_id=run)
            original = hashlib.sha256(view.original).hexdigest()
            receipt = view.saved_receipt
            if run is None and receipt is None and view.saved is None:
                return original, None, None, None
            if (
                view.saved is None
                or receipt is None
                or receipt.owner_user_id != owner
                or receipt.report_id != report
                or (run is not None and receipt.run_id != run)
                or receipt.artifact_sha256 is None
            ):
                raise ResearchCostUnavailable()
            version = SavedAnalysisVersion(
                selection=SavedAnalysisRef(report_id=report, run_id=receipt.run_id),
                original_sha256=original,
                artifact_sha256=receipt.artifact_sha256,
            )
            return (
                original,
                version,
                target_history(view.saved),
                target_price_figure(view.saved),
            )

        left = read_version(baseline)
        right = read_version(update)
        for selection, expected in ((baseline, left), (update, right)):
            if read_version(selection)[:2] != expected[:2]:
                raise ResearchCostUnavailable()
        _, first, before, old_figure = left
        _, second, after, new_figure = right
        if first is None or second is None:
            return None
        return (
            _OwnedPriceAnalysis(first, before, old_figure),
            _OwnedPriceAnalysis(second, after, new_figure),
        )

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
        expected_plan_sha256: str | None = None,
    ) -> StrategyView:
        proof = current_authorization()
        if (
            proof is None
            or proof.owner != owner
            or request.selections[0].report_id != report_id
            or cancelled()
        ):
            raise ResearchCostUnavailable()
        if (
            current_product_execution(owner) is not None
            and self._execution_factory is None
        ):
            raise ResearchCostUnavailable()
        run_id = self._new_id()
        recorder = (
            self._execution_factory(run_id, owner, proof)
            if self._execution_factory is not None
            else None
        )
        binding = fingerprint([str(owner), request.model_dump(mode="json")])
        product = bind_product_operation(self._factory, owner, "strategy", run_id)
        # Parse authorized snapshots before taking a scarce model queue permit.
        # Time-sensitive bundle/source checks still run after queueing.
        with self._factory(owner) as uow:
            plan = uow.strategy.plan()
            if plan is None or (
                expected_plan_sha256 is not None and plan.sha256 != expected_plan_sha256
            ):
                raise ResearchCostUnavailable()
            captured = {
                row.report_id: uow.automatic_reports.read_active_snapshot(row.report_id)
                for row in request.selections
            }
            uow.rollback()
        plan.require_current(owner, self._clock())
        originals = {}
        for key, snapshot in captured.items():
            if type(snapshot) is not StoredAutomaticReportSnapshot:
                raise ResearchCostUnavailable()
            originals[key] = snapshot.validate().report_json_bytes
        if self._queue is not None:
            self._queue.acquire(owner, "strategy", run_id, cancelled=cancelled)
        commit_attempted = False
        try:
            bundle = build_bundle(
                request, originals, plan.source_grants, now=self._clock()
            )
            if (
                bundle.synthetic != plan.cost.synthetic
                or not any(row.model_allowed for row in bundle.evidence)
                or cancelled()
            ):
                raise ResearchCostUnavailable()
            # Validation is not authority: recheck all inputs under original locks.
            with self._factory(owner) as uow:
                uow.daily_products.lock_execution(required=product is not None)
                if uow.strategy.plan() != plan:
                    raise ResearchCostUnavailable()
                plan.require_current(owner, self._clock())
                for key, snapshot in captured.items():
                    current = uow.automatic_reports.read_active_snapshot(key)
                    if (
                        type(snapshot) is not StoredAutomaticReportSnapshot
                        or type(current) is not StoredAutomaticReportSnapshot
                        or not snapshot.unchanged(current)
                    ):
                        raise ResearchCostUnavailable()
                if cancelled():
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
                if product is not None:
                    uow.daily_products.operation(product, "strategy", run_id)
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
        execution = StrategyModelExecution(
            self._factory, report_id, binding, plan, operation
        )
        # Queueing and admission do not consume the plan's execution allowance.
        # Current plan/session/cancellation guards remain checked at every stage.
        started = time.monotonic()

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
                client,
                execution,
                operation,
                plan,
                check=check,
                on_response=on_response,
                execution_deadline=started + plan.deadline_seconds,
            )
            saved = generate_strategy(
                bundle,
                client=bounded,
                model=plan.cost.model,
                run_id=run_id,
                clock=self._clock,
                check=check,
                semantic=plan.semantic,
                plan=plan,
            )
            check()
            payload = saved.model_dump_json().encode("utf-8")
            if (
                saved.artifact.bundle != bundle
                or len(payload) > plan.saved_artifact_bytes
            ):
                raise ResearchCostUnavailable()
            receipt = execution.command("complete", payload=payload)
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
