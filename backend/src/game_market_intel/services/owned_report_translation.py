"""One independent translation over an already saved owner-authorized report."""

from __future__ import annotations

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
from game_market_intel.research_reports.cost_provider import (
    CostBoundOpenAIClient,
    ProviderResponseMetadata,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_translation import translate_joint_report
from game_market_intel.research_reports.model_execution import (
    ModelExecutionFactory,
    ModelRequestBinding,
)
from game_market_intel.research_reports.model_queue import ModelQueue
from game_market_intel.research_reports.original_report_language import (
    original_has_language,
)
from game_market_intel.research_reports.product_execution import (
    current_product_execution,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.report_language import (
    ReportLanguage,
    missing_reader_translations,
    translation_sources,
)
from game_market_intel.research_reports.report_translation_record import (
    SavedReportTranslation,
    TranslationBinding,
)
from game_market_intel.research_reports.translation_attempt import TranslationAttempt
from game_market_intel.research_reports.translation_revision import (
    TranslationMode,
    TranslationRevision,
)
from game_market_intel.storage.postgresql.daily_product import (
    PostgresqlDailyProductRepository,
)
from game_market_intel.storage.postgresql.model_execution import (
    PostgresqlModelExecutionRepository,
)
from game_market_intel.storage.postgresql.product_request_registration import (
    bind_product_operation,
    confirm_product_registration,
    register_product_request,
)
from game_market_intel.storage.postgresql.report_translation import (
    PostgresqlReportTranslationRepository,
    TranslationAction,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.report_history_ports import (
    AuthenticatedAutomaticReportRepository,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)


class TranslationUnitOfWork(Protocol):
    @property
    def daily_products(self) -> PostgresqlDailyProductRepository: ...
    @property
    def automatic_reports(self) -> AuthenticatedAutomaticReportRepository: ...
    @property
    def model_executions(self) -> PostgresqlModelExecutionRepository: ...
    @property
    def report_translation(self) -> PostgresqlReportTranslationRepository: ...
    def __enter__(self) -> TranslationUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


@dataclass(frozen=True, slots=True, repr=False)
class TranslationView:
    original: bytes
    report: JointReportExport
    attempt: TranslationAttempt | None
    saved: SavedReportTranslation | None
    latest_complete: bool | None = None
    blocking_attempt: TranslationAttempt | None = None


class TranslationExecutionFailed(RuntimeError):
    """Safe receipt only; provider/private exception text is never returned."""

    def __init__(self, attempt: TranslationAttempt | None) -> None:
        super().__init__("Report translation did not complete.")
        self.attempt = attempt


class _Execution:
    """Per-attempt capability, bound to the original proof and confirmed reserve."""

    def __init__(
        self,
        factory: Callable[[UUID], TranslationUnitOfWork],
        binding: TranslationBinding,
        operation: ResearchCostOperation,
        *,
        language: ReportLanguage | None = None,
    ) -> None:
        self.factory, self.binding, self.operation = factory, binding, operation
        self.language = language

    def command(
        self,
        action: TranslationAction,
        *,
        amount: int | None = None,
        payload: bytes | None = None,
        registration: ModelRequestBinding | None = None,
    ) -> TranslationAttempt:
        if registration is not None and (
            action != "dispatch" or registration.stage != "translation"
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
                result = uow.report_translation.command(
                    self.binding.report_id,
                    operation.operation_id,
                    action,
                    binding=self.binding,
                    policy=operation.policy,
                    amount=amount,
                    payload=payload,
                    language=self.language,
                )
                if result is None:
                    raise ResearchCostUnavailable()
                if registration is not None:
                    if result.receipt.progress != "dispatched":
                        raise ResearchCostUnavailable()
                    register_product_request(
                        uow, operation, "translation", registration
                    )
                if action == "settle" and operation.product is not None:
                    if amount is None:
                        raise ResearchCostUnavailable()
                    uow.daily_products.settle_bound(
                        operation.product,
                        "translation",
                        operation.operation_id,
                        "translation",
                        amount,
                    )
                commit_attempted = True
                uow.commit()
            if registration is not None:
                confirm_product_registration(operation, registration)
            if action in {"complete", "fail"} and operation.execution is not None:
                operation.execution.finish()
            return result.receipt
        except Exception:
            if commit_attempted:
                raise ResearchCostUncertain() from None
            raise

    def dispatch(self, operation: ResearchCostOperation, stage: CostStage) -> None:
        if operation is not self.operation or stage != "translation":
            raise ResearchCostUnavailable()
        receipt = self.command("dispatch")
        if receipt.progress != "dispatched":
            raise ResearchCostUnavailable()

    def dispatch_product(
        self, operation: ResearchCostOperation, binding: ModelRequestBinding
    ) -> None:
        if operation is not self.operation or binding.stage != "translation":
            raise ResearchCostUnavailable()
        self.command("dispatch", registration=binding)

    def settle(
        self, operation: ResearchCostOperation, stage: CostStage, amount: int
    ) -> None:
        if operation is not self.operation or stage != "translation":
            raise ResearchCostUnavailable()
        receipt = self.command("settle", amount=amount)
        if receipt.progress != "settled" or receipt.settled_usd_nano != amount:
            raise ResearchCostUncertain()


class OwnedReportTranslationService:
    def __init__(
        self,
        factory: Callable[[UUID], TranslationUnitOfWork],
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_id: Callable[[], UUID] = uuid4,
        execution_factory: ModelExecutionFactory | None = None,
        queue: ModelQueue | None = None,
    ) -> None:
        self._queue = queue
        self._factory, self._clock, self._new_id = factory, clock, new_id
        self._execution_factory = execution_factory

    def read(self, owner: UUID, report_id: str) -> TranslationView:
        """Read-only reconciliation; never reserve, dispatch or retry."""
        with self._factory(owner) as uow:
            captured = uow.automatic_reports.read_active_snapshot(
                report_id, shared_read=True
            )
            stored = uow.report_translation.command(report_id, None, "inspect")
            payload = uow.report_translation.read_snapshot(report_id, shared_read=True)
            uow.rollback()
        canonical = captured.validate().report_json_bytes
        original = JointReportExport.model_validate_json(canonical)
        if original.descriptor.report_language is None:
            return TranslationView(canonical, original, None, None)
        # Old lookup bounds remain; artifact validation uses its own version.
        TranslationBinding.for_original(
            owner, canonical, version="joint-report-translation-v1"
        )
        saved = payload.validate(canonical) if payload is not None else None
        attempt = stored.receipt if stored is not None else None
        if (saved is not None) != (
            attempt is not None and attempt.progress == "completed"
        ):
            raise ResearchCostUnavailable()
        if saved is not None and (
            attempt is None or saved.attempt_id != attempt.attempt_id
        ):
            raise ResearchCostUnavailable()
        reader = saved.reader_view(owner, canonical) if saved else original
        return TranslationView(canonical, reader, attempt, saved)

    def read_initial(self, owner: UUID, report_id: str) -> TranslationView:
        with self._factory(owner) as uow:
            captured = uow.automatic_reports.read_active_snapshot(
                report_id, shared_read=True
            )
            uow.rollback()
        canonical = captured.validate().report_json_bytes
        original = JointReportExport.model_validate_json(canonical)
        return self.read_language(
            owner, report_id, original.descriptor.report_language or "en"
        )

    def read_language(
        self,
        owner: UUID,
        report_id: str,
        language: ReportLanguage,
        *,
        revision: UUID | None = None,
    ) -> TranslationView:
        """Capture one consistent read, then validate after rollback and close."""
        with self._factory(owner) as uow:
            captured = uow.automatic_reports.read_active_snapshot(
                report_id, shared_read=True
            )
            latest = uow.report_translation.command(
                report_id, None, "inspect", language=language
            )
            payload = uow.report_translation.read_snapshot(
                report_id, language=language, revision=revision, shared_read=True
            )
            attempt = latest.receipt if latest is not None else None
            recorded = (
                uow.report_translation.command(
                    report_id, payload.attempt_id, "inspect", language=language
                )
                if payload is not None
                else None
            )
            latest_payload = None
            if attempt is not None and attempt.progress == "completed":
                latest_payload = (
                    payload
                    if payload is not None and payload.attempt_id == attempt.attempt_id
                    else uow.report_translation.read_snapshot(
                        report_id,
                        language=language,
                        revision=attempt.attempt_id,
                        shared_read=True,
                    )
                )
            active = uow.report_translation.command(report_id, None, "inspect")
            uow.rollback()
        canonical = captured.validate().report_json_bytes
        original = JointReportExport.model_validate_json(canonical)
        TranslationBinding.for_original(
            owner, canonical, version="joint-report-translation-v1", language=language
        )
        saved = payload.validate(canonical) if payload is not None else None
        if revision is not None and saved is None:
            raise ResearchCostUnavailable()
        if saved is not None:
            if (
                recorded is None
                or recorded.receipt.progress != "completed"
                or recorded.receipt.binding != saved.binding
                or attempt is None
            ):
                raise ResearchCostUnavailable()
        elif attempt is not None and attempt.progress == "completed":
            raise ResearchCostUnavailable()
        latest_complete = None
        if attempt is not None and attempt.progress == "completed":
            latest_saved = (
                saved
                if latest_payload is payload
                else latest_payload.validate(canonical)
                if latest_payload is not None
                else None
            )
            if latest_saved is None or latest_saved.binding != attempt.binding:
                raise ResearchCostUnavailable()
            latest_complete = not missing_reader_translations(
                latest_saved.presentation,
                original.report.structured_facts,
                original.report.report_claims,
                original.critic_evidence,
            )
        blocker = (
            active.receipt
            if active is not None
            and active.receipt.progress
            in {"reserved", "dispatched", "settled", "uncertain"}
            and not active.receipt.replacement_allowed
            else None
        )
        selected = saved.reader_view(owner, canonical) if saved else original
        if saved is None and original_has_language(original, language):
            selected = JointReportExport.model_validate_json(
                original.model_copy(
                    update={"reader_language": language}
                ).model_dump_json()
            )
        return TranslationView(
            canonical, selected, attempt, saved, latest_complete, blocker
        )

    def revisions(
        self,
        owner: UUID,
        report_id: str,
        language: ReportLanguage,
        *,
        before: UUID | None = None,
    ) -> tuple[TranslationRevision, ...]:
        with self._factory(owner) as uow:
            captured = uow.automatic_reports.read_active_snapshot(
                report_id, shared_read=True
            )
            revisions = uow.report_translation.revisions(
                report_id, language, before=before, shared_read=True
            )
            uow.rollback()
        captured.validate()
        return revisions

    def execute(
        self,
        owner: UUID,
        report_id: str,
        *,
        client: OpenAIClient,
        prior_attempt: UUID | None = None,
        cancelled: Callable[[], bool] = lambda: False,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
        language: ReportLanguage | None = None,
        mode: TranslationMode | None = None,
    ) -> TranslationView:
        """One explicit action, atomically compared with its previous attempt."""
        if cancelled() or (
            (language is None and mode is not None)
            or (language is not None and mode not in {"add", "retry", "retranslate"})
        ):
            raise ResearchCostUnavailable()
        proof = current_authorization()
        if proof is None or proof.owner != owner:
            raise ResearchCostUnavailable()
        if language is not None and mode == "add" and prior_attempt is None:
            initial = self.read_language(owner, report_id, language)
            if initial.attempt is None and original_has_language(
                initial.report, language
            ):
                return initial
        if (
            current_product_execution(owner) is not None
            and self._execution_factory is None
        ):
            raise ResearchCostUnavailable()
        attempt_id = self._new_id()
        recorder = (
            self._execution_factory(attempt_id, owner, proof)
            if self._execution_factory is not None
            else None
        )
        product = bind_product_operation(
            self._factory, owner, "translation", attempt_id
        )
        # Parse the authorized snapshot before taking a model queue permit.
        # This grants no execution authority; the locked recheck remains below.
        with self._factory(owner) as uow:
            captured = uow.automatic_reports.read_active_snapshot(report_id)
            uow.rollback()
        if type(captured) is not StoredAutomaticReportSnapshot:
            raise ResearchCostUnavailable()
        canonical = captured.validate().report_json_bytes
        binding = TranslationBinding.for_original(owner, canonical, language=language)
        original = binding.require_original(owner, canonical)
        if self._queue is not None:
            self._queue.acquire(owner, "translation", attempt_id, cancelled=cancelled)
        commit_attempted = False
        try:
            # Recheck every captured field under the original admission locks;
            # detached validation grants no permission to use a changed report.
            with self._factory(owner) as uow:
                uow.daily_products.lock_execution(required=product is not None)
                current = uow.automatic_reports.read_active_snapshot(report_id)
                if type(current) is not StoredAutomaticReportSnapshot:
                    raise ResearchCostUnavailable()
                if not captured.unchanged(current):
                    raise ResearchCostUnavailable()
                if language is not None and mode == "retry":
                    previous = uow.report_translation.command(
                        report_id, prior_attempt, "inspect", language=language
                    )
                    if (
                        previous is not None
                        and previous.receipt.progress == "completed"
                    ):
                        old = uow.report_translation.read_version(
                            TranslationBinding.for_original(
                                owner,
                                canonical,
                                version="joint-report-translation-v1",
                                language=language,
                            ),
                            canonical,
                            revision=previous.receipt.attempt_id,
                        )
                        if old is None or not missing_reader_translations(
                            old.presentation,
                            original.report.structured_facts,
                            original.report.report_claims,
                            original.critic_evidence,
                        ):
                            raise ResearchCostUnavailable()
                policy = uow.report_translation.policy()
                stored = uow.report_translation.command(
                    report_id,
                    attempt_id,
                    "reserve",
                    binding=binding,
                    policy=policy,
                    prior_attempt=prior_attempt,
                    language=language,
                    mode=mode,
                )
                if stored is None or stored.receipt.progress != "reserved":
                    raise ResearchCostUnavailable()
                if product is not None:
                    uow.daily_products.operation(product, "translation", attempt_id)
                commit_attempted = True
                uow.commit()
        except Exception:
            if self._queue is not None:
                self._queue.cancel(owner, "translation", attempt_id)
            if commit_attempted:
                raise ResearchCostUncertain() from None
            raise
        operation = ResearchCostOperation(
            attempt_id,
            owner,
            policy,
            authorization=proof,
            execution=recorder,
        )
        execution = _Execution(self._factory, binding, operation, language=language)

        def check_cancelled() -> None:
            if cancelled():
                raise ResearchCostUnavailable()

        try:
            units = translation_sources(
                original.report.structured_facts,
                original.report.report_claims,
                original.critic_evidence,
            )
            model = (
                CostBoundOpenAIClient(
                    client, execution, operation, on_response=on_response
                )
                if any(unit.model_eligible for unit in units)
                else None
            )
            presentation = translate_joint_report(
                original,
                binding.language,
                client=model,
                model=policy.model,
                before_stage=check_cancelled,
            )
            check_cancelled()
            saved = SavedReportTranslation(
                binding=binding,
                attempt_id=attempt_id,
                completed_at=self._clock(),
                model=policy.model,
                policy_version=policy.version,
                presentation=presentation,
            )
            receipt = execution.command(
                "complete",
                payload=saved.artifact_bytes(owner=owner, canonical=canonical),
            )
            if receipt.progress != "completed":
                raise ResearchCostUnavailable()
        except Exception:
            failed: TranslationAttempt | None = None
            try:
                failed = execution.command("fail")
            except Exception:
                # A failed cleanup is not proof that dispatch or commit failed.
                pass
            raise TranslationExecutionFailed(failed) from None
        # Independent read and current authorization gate after the model request.
        return (
            self.read(owner, report_id)
            if language is None
            else self.read_language(owner, report_id, language)
        )
