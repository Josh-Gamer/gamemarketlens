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
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.report_language import translation_sources
from game_market_intel.research_reports.report_translation_record import (
    SavedReportTranslation,
    TranslationBinding,
)
from game_market_intel.research_reports.translation_attempt import TranslationAttempt
from game_market_intel.storage.postgresql.report_translation import (
    PostgresqlReportTranslationRepository,
    TranslationAction,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.report_history_ports import (
    AuthenticatedAutomaticReportRepository,
)


class TranslationUnitOfWork(Protocol):
    @property
    def automatic_reports(self) -> AuthenticatedAutomaticReportRepository: ...
    @property
    def report_translation(self) -> PostgresqlReportTranslationRepository: ...
    def __enter__(self) -> TranslationUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


@dataclass(frozen=True, slots=True, repr=False)
class TranslationView:
    original: bytes
    report: JointReportExport
    attempt: TranslationAttempt | None
    saved: SavedReportTranslation | None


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
    ) -> None:
        self.factory, self.binding, self.operation = factory, binding, operation

    def command(
        self,
        action: TranslationAction,
        *,
        amount: int | None = None,
        payload: bytes | None = None,
    ) -> TranslationAttempt:
        operation = self.operation
        commit_attempted = False
        try:
            with (
                authorization_scope(operation.authorization),
                completion_scope(action in {"settle", "fail"}),
                self.factory(operation.owner) as uow,
            ):
                result = uow.report_translation.command(
                    self.binding.report_id,
                    operation.operation_id,
                    action,
                    binding=self.binding,
                    policy=operation.policy,
                    amount=amount,
                    payload=payload,
                )
                if result is None:
                    raise ResearchCostUnavailable()
                commit_attempted = True
                uow.commit()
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
    ) -> None:
        self._factory, self._clock, self._new_id = factory, clock, new_id

    def read(self, owner: UUID, report_id: str) -> TranslationView:
        """Read-only reconciliation; never reserve, dispatch or retry."""
        with self._factory(owner) as uow:
            detail = uow.automatic_reports.read_active(report_id)
            canonical = detail.report_json_bytes
            original = JointReportExport.model_validate_json(canonical)
            if original.descriptor.report_language is None:
                return TranslationView(canonical, original, None, None)
            # The lookup must not apply new unit limits to an old saved report.
            # read_artifact verifies the returned bytes against their own version.
            binding = TranslationBinding.for_original(
                owner, canonical, version="joint-report-translation-v1"
            )
            stored = uow.report_translation.command(report_id, None, "inspect")
            saved = uow.report_translation.read(
                binding, canonical, version="joint-report-translation-v1"
            )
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

    def execute(
        self,
        owner: UUID,
        report_id: str,
        *,
        client: OpenAIClient,
        prior_attempt: UUID | None = None,
        cancelled: Callable[[], bool] = lambda: False,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
    ) -> TranslationView:
        """One author action; only a known failed prior permits a new attempt."""
        if cancelled():
            raise ResearchCostUnavailable()
        proof = current_authorization()
        if proof is None or proof.owner != owner:
            raise ResearchCostUnavailable()
        attempt_id = self._new_id()
        commit_attempted = False
        try:
            with self._factory(owner) as uow:
                canonical = uow.automatic_reports.read_active(
                    report_id
                ).report_json_bytes
                binding = TranslationBinding.for_original(owner, canonical)
                original = binding.require_original(owner, canonical)
                policy = uow.report_translation.policy()
                stored = uow.report_translation.command(
                    report_id,
                    attempt_id,
                    "reserve",
                    binding=binding,
                    policy=policy,
                    prior_attempt=prior_attempt,
                )
                if stored is None or stored.receipt.progress != "reserved":
                    raise ResearchCostUnavailable()
                commit_attempted = True
                uow.commit()
        except Exception:
            if commit_attempted:
                raise ResearchCostUncertain() from None
            raise
        operation = ResearchCostOperation(
            attempt_id, owner, policy, authorization=proof
        )
        execution = _Execution(self._factory, binding, operation)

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
        return self.read(owner, report_id)
