"""Complete a product only after its exact saved artifacts validate and re-open.

No model or source clients live here. Capture and validate outside the write
transaction, then compare a fresh owned snapshot under canonical lock ordering.
The final journal write cannot race deletion or substitute a newer extension.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    VerifiedOriginalLanguage,
    VerifiedProductResult,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.original_report_language import (
    original_has_language,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.report_language import (
    ReportLanguage,
    missing_reader_translations,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.strategy_versions import original_bundle
from game_market_intel.storage.competition_snapshot import StoredCompetitionSnapshot
from game_market_intel.storage.news_strategy_snapshot import StoredNewsStrategySnapshot
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceNotFoundError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from game_market_intel.storage.report_extension_snapshot import (
    StoredStrategyPayload,
    StoredTranslationSnapshot,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)


@dataclass(frozen=True, slots=True, repr=False)
class _SavedProduct:
    attempt: ProductAttempt
    originals: dict[str, StoredAutomaticReportSnapshot]
    translation: StoredTranslationSnapshot | None
    strategy: (
        tuple[
            StoredStrategyPayload
            | StoredCompetitionSnapshot
            | StoredNewsStrategySnapshot,
            StrategyReceipt,
        ]
        | None
    )

    def unchanged(self, other: _SavedProduct) -> bool:
        return (
            self.attempt == other.attempt
            and self.translation == other.translation
            and self.strategy == other.strategy
            and self.originals.keys() == other.originals.keys()
            and all(
                value.unchanged(other.originals[key])
                for key, value in self.originals.items()
            )
        )


class OwnedProductCompletionService:
    def __init__(
        self,
        factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
    ) -> None:
        self._factory = factory

    @staticmethod
    def _capture(
        uow: PostgresqlAuthenticatedPersistenceUnitOfWork,
        context: ProductExecutionContext,
        language: ReportLanguage | None,
        interrupted_checkpoint: ProductJobCheckpoint | None = None,
    ) -> _SavedProduct:
        if uow.owner_user_id != context.owner_user_id:
            raise PersistenceValidationError()
        attempt = uow.daily_products.read(context.attempt_id)
        if attempt is None:
            raise PersistenceNotFoundError()
        if (
            attempt.request_sha256 != context.request_sha256
            or attempt.original is None
            or (attempt.closed_at is not None and attempt.result is None)
        ):
            raise PersistenceConflictError()
        if interrupted_checkpoint is not None:
            current = ProductJobCheckpoint.model_validate_json(
                uow.product_jobs.execution_phase(context, "read")
            )
            if (
                current != interrupted_checkpoint
                or current.current is None
                or current.current.phase != "translation"
                or not current.completed
                or current.completed[-1].reference.kind != "strategy_omitted"
                or current.owner_user_id != context.owner_user_id
                or current.request_id != context.attempt_id
                or current.request_sha256 != context.request_sha256
                or current.completed[-1].reference.report_id
                != attempt.original.report_id
            ):
                raise PersistenceConflictError()
        report = attempt.original.report_id

        original = uow.automatic_reports.read_active_snapshot(report)
        if type(original) is not StoredAutomaticReportSnapshot:
            raise PersistenceValidationError()
        originals = {report: original}
        translation = None
        strategy = None
        for stage in attempt.stages:
            if (
                interrupted_checkpoint is not None
                and stage.stage in {"strategic_synthesis", "strategic_review"}
                and stage.state == "planned"
                and stage.execution is None
            ):
                continue
            if stage.stage == "language":
                if language is None:
                    raise PersistenceValidationError()
                if stage.state in {"planned", "native_language"}:
                    continue
            if (
                stage.stage in {"news_research", "news_review"}
                and stage.state == "no_evidence"
            ):
                # This is only a routing hint. The independently saved C absence
                # must still validate below; it never authorizes missing custody.
                continue
            if stage.state != "settled" or stage.execution is None:
                raise PersistenceConflictError()
            operation = stage.execution.request.operation_id
            if stage.stage == "language":
                translation = uow.report_translation.read_snapshot(
                    report, language=language, revision=operation
                )
                if translation is None:
                    raise PersistenceConflictError()
            elif stage.stage == "strategic_synthesis":
                strategy = uow.strategy.read_product_snapshot(report, operation)
                if (
                    strategy is None
                    or strategy[1].owner_user_id != context.owner_user_id
                ):
                    raise PersistenceConflictError()
                for selected in strategy[0].reports:
                    if selected not in originals:
                        snapshot = uow.automatic_reports.read_active_snapshot(selected)
                        if type(snapshot) is not StoredAutomaticReportSnapshot:
                            raise PersistenceValidationError()
                        originals[selected] = snapshot
        if language is not None and not any(
            s.stage == "language" for s in attempt.stages
        ):
            raise PersistenceValidationError()
        return _SavedProduct(attempt, originals, translation, strategy)

    def prepare_original_language(
        self,
        context: ProductExecutionContext,
        language: ReportLanguage,
        *,
        interrupted_checkpoint: ProductJobCheckpoint | None = None,
    ) -> ProductAttempt | None:
        """Seal proven native reader language without declaring complete success.

        Partial analysis does not require a needless translation. This receipt
        changes no fee, source evidence, phase clock or complete-report counter.
        None means the original still needs translation, never a failed product.
        """
        if language not in {"en", "zh-CN", "zh-TW"}:
            raise PersistenceValidationError()
        with self._factory(context.owner_user_id) as uow:
            captured = self._capture(uow, context, language, interrupted_checkpoint)
            uow.rollback()
        attempt = captured.attempt
        original = attempt.original
        assert original is not None
        detail = captured.originals[original.report_id].validate()
        if (
            detail.report.owner_user_id != context.owner_user_id
            or detail.json_sha256 != original.content_sha256
            or detail.report.report_family != "joint_game_evidence"
            or attempt.kind != "report"
            or attempt.result is not None
            or captured.translation is not None
        ):
            raise PersistenceValidationError()
        exported = JointReportExport.model_validate_json(detail.report_json_bytes)
        if exported.descriptor.report_language != language:
            raise PersistenceValidationError()
        stage = next(s for s in attempt.stages if s.stage == "language")
        if not original_has_language(exported, language):
            if stage.native_language is not None:
                raise PersistenceValidationError()
            return None
        native = stage.native_language
        if native is not None and (
            native.language != language or native.original != original
        ):
            raise PersistenceValidationError()
        committing = False
        try:
            with self._factory(context.owner_user_id) as uow:
                uow.daily_products.lock_execution(required=True)
                current = self._capture(uow, context, language, interrupted_checkpoint)
                if not captured.unchanged(current):
                    raise PersistenceConflictError()
                if native is None:
                    native = VerifiedOriginalLanguage(
                        original=original,
                        language=language,
                        verified_at=uow.daily_products.saved_verification_time(),
                    )
                updated = uow.daily_products.accept_original_language(context, native)
                committing = True
                uow.commit()
        except Exception:
            if committing:
                # Reconcile the journal after an unknown commit, never dispatch
                # a replacement translation based on a lost acknowledgement.
                from game_market_intel.research_reports.cost_policy import (
                    ResearchCostUncertain,
                )

                raise ResearchCostUncertain() from None
            raise
        return updated

    def finish(
        self, context: ProductExecutionContext, language: ReportLanguage | None
    ) -> ProductAttempt:
        with self._factory(context.owner_user_id) as uow:
            captured = self._capture(uow, context, language)
            uow.rollback()
        attempt = captured.attempt
        original = attempt.original
        assert original is not None
        details = {key: value.validate() for key, value in captured.originals.items()}
        detail = details[original.report_id]
        if (
            detail.report.owner_user_id != context.owner_user_id
            or detail.json_sha256 != original.content_sha256
        ):
            raise PersistenceValidationError()
        canonical = detail.report_json_bytes
        native = None
        needs_native = False
        exported = (
            JointReportExport.model_validate_json(canonical)
            if detail.report.report_family == "joint_game_evidence"
            else None
        )
        if (
            attempt.kind == "report"
            and exported is not None
            and exported.descriptor.report_language != language
        ):
            raise PersistenceValidationError()
        if language is not None:
            if exported is None:
                raise PersistenceValidationError()
            if captured.translation is not None:
                translated = captured.translation.validate(canonical)
                if any(
                    unit.model_eligible
                    for unit in missing_reader_translations(
                        translated.presentation,
                        exported.report.structured_facts,
                        exported.report.report_claims,
                        exported.critic_evidence,
                    )
                ):
                    # Valid saved units remain readable, with actual charges
                    # settled. The caller closes this request as partial; it must
                    # not consume a complete-report success or publish success.
                    raise PersistenceConflictError()
            else:
                if not original_has_language(exported, language):
                    raise PersistenceConflictError()
                stage = next(s for s in attempt.stages if s.stage == "language")
                native = stage.native_language
                needs_native = native is None
                if native is not None and native.language != language:
                    raise PersistenceValidationError()
        has_news = any(
            stage.stage in {"news_research", "news_review"} for stage in attempt.stages
        )
        if has_news != (
            captured.strategy is not None
            and isinstance(captured.strategy[0], StoredNewsStrategySnapshot)
        ):
            raise PersistenceConflictError()
        if captured.strategy is not None:
            payload, receipt = captured.strategy
            if (
                isinstance(
                    payload, (StoredCompetitionSnapshot, StoredNewsStrategySnapshot)
                )
                and payload.product != context
            ):
                raise PersistenceValidationError()
            saved = (
                payload.validate(original.report_id, receipt, canonical=canonical)
                if isinstance(payload, StoredNewsStrategySnapshot)
                else payload.validate(original.report_id, receipt)
            )
            if isinstance(payload, StoredNewsStrategySnapshot):
                if payload.news.attempt != attempt:
                    raise PersistenceConflictError()
                assert isinstance(saved, SavedSemanticResearch)
                assert isinstance(saved.artifact.bundle, NewsStrategyBundle)
                news_artifact = saved.artifact.bundle.news_view.artifact
                if news_artifact is not None and (
                    news_artifact.review.coverage == "incomplete"
                    or news_artifact.excluded_candidate_count > 0
                    or bool(news_artifact.excluded_review_ids)
                    or (
                        news_artifact.schema_version == "news-event-artifact-v3"
                        and news_artifact.publication_candidates
                        != news_artifact.reviewable_events
                    )
                ):
                    raise PersistenceConflictError()
            if isinstance(saved, SavedSemanticResearch) and saved.artifact.partial:
                # Settled model costs and independently valid saved units remain.
                # The product owner closes partial, never a full success.
                raise PersistenceConflictError()
            for stage in attempt.stages:
                if stage.stage in {"strategic_synthesis", "strategic_review"}:
                    spent = (
                        receipt.synthesis_spent
                        if stage.stage == "strategic_synthesis"
                        else receipt.review_spent
                    )
                    if (
                        stage.cost_policy != receipt.plan.cost
                        or stage.actual_units != spent
                    ):
                        raise PersistenceValidationError()
            for subject in original_bundle(saved).scope.subjects:
                if (
                    details[subject.original_report_id].json_sha256
                    != subject.original_sha256
                ):
                    raise PersistenceValidationError()
        # No validation, model IO or delayed snapshot work under these locks.
        with self._factory(context.owner_user_id) as uow:
            uow.daily_products.lock_execution()
            current = self._capture(uow, context, language)
            if not captured.unchanged(current):
                raise PersistenceConflictError()
            if attempt.result is not None:
                uow.rollback()
                return attempt
            # Saved evidence and journal closure share the database clock.
            verified_at = uow.daily_products.saved_verification_time()
            if needs_native:
                assert language is not None
                native = VerifiedOriginalLanguage(
                    original=original, language=language, verified_at=verified_at
                )
            if native is not None:
                uow.daily_products.accept_original_language(context, native)
            result = VerifiedProductResult(
                owner_user_id=context.owner_user_id,
                attempt_id=context.attempt_id,
                report_id=original.report_id,
                content_sha256=original.content_sha256,
                verified_at=verified_at,
            )
            complete = uow.daily_products.complete(result)
            uow.commit()
        return complete
