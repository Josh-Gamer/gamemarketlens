"""Publish C on short owned transactions, preserving independent source results."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any, Literal, Protocol
from uuid import UUID

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_news_plan import (
    verify_unplanned_news_absence,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.news_collection_completion import (
    verify_news_absence,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_review import NewsEventArtifact
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.saved_news import (
    AbsentSavedNews,
    NewsJournalSeal,
    NewsSaveEvidence,
    ReviewedSavedNews,
    SavedNewsOutcome,
)
from game_market_intel.services.owned_product_phase import ProductPhaseProgress
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.news_snapshot import StoredNewsSnapshot
from game_market_intel.storage.postgresql.news_outcome import (
    NewsPublicationCapture,
    PostgresqlNewsOutcomeRepository,
)


@dataclass(frozen=True, slots=True, repr=False)
class PublishedNewsPhase:
    snapshot: StoredNewsSnapshot
    progress: ProductPhaseProgress


class NewsPublicationUnitOfWork(Protocol):
    @property
    def news_outcomes(self) -> PostgresqlNewsOutcomeRepository: ...
    def __enter__(self) -> NewsPublicationUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


def prepare_news_publication(
    before: AutomaticNewsInput,
    journal: NewsCollectionRun,
    captured: NewsPublicationCapture,
    artifact: NewsEventArtifact | None,
) -> tuple[SavedNewsOutcome, NewsSaveEvidence, NewsJournalSeal]:
    """Pure graph validation after the read UoW closes; not durable authority.

    'before' is the authentic pre-C capture, never a reset settled attempt.
    For absence, 'after' is a prospective value only. SQL independently closes
    untouched stages, and publication must read back the actual matching state.
    """
    context = ProductExecutionContext(
        journal.owner_user_id, journal.attempt_id, journal.request_sha256
    )
    completion = captured.completion
    finished = captured.captured_at
    model_completion = None
    if artifact is not None:
        if completion is None:
            raise ResearchCostUnavailable()
        model_completion = completion.complete(artifact)
        after = captured.attempt
        outcome: ReviewedSavedNews | AbsentSavedNews = ReviewedSavedNews(
            model=completion.binding, artifact=artifact
        )
    else:
        if completion is not None or captured.attempt != before.attempt:
            raise ResearchCostUnavailable()
        plan = journal.binding.plan
        proof = (
            verify_news_absence(
                before.execution,
                plan,
                captured.attempt,
                journal.collection_receipts,
                now=finished,
            )
            if plan is not None
            else verify_unplanned_news_absence(
                before.execution, journal.binding, captured.attempt, now=finished
            )
        )
        after = captured.attempt.accept_news_absence(proof)
        outcome = AbsentSavedNews(proof=proof)
    original = before.attempt.original
    if original is None or journal.state != "known":
        raise ResearchCostUnavailable()
    value = SavedNewsOutcome(
        owner_user_id=context.owner_user_id,
        attempt_id=context.attempt_id,
        request_sha256=context.request_sha256,
        original=original,
        binding=journal.binding,
        collection=journal.collection_receipts,
        completed_at=finished,
        outcome=outcome,
    )
    initial_ids = {
        row.igdb_id
        for row in (before.target.plan.profiles if before.target.plan else ())
    }
    identities = (
        tuple(
            row
            for row in before.bundle.news_identities or ()
            if row.content.igdb_id not in initial_ids
        )
        if before.bundle is not None
        else ()
    )
    evidence = NewsSaveEvidence(
        execution=before.execution,
        context=context,
        before=before.attempt,
        after=after,
        target_receipts=before.prior_receipts or (),
        discovery=before.discovery,
        candidate_receipts=(
            before.collection.collection_receipts if before.collection else None
        ),
        competitor_identities=identities,
        collection=journal.collection_receipts,
        projections=captured.projections,
        model_completion=model_completion,
    )
    seal = value.validate_creation(before.original_bytes, evidence)
    return value, evidence, seal


class DurableNewsPublication:
    """A successful save also hands off; commit ambiguity never retries dispatch.

    This object owns one publication. Recovered workers query the stored outcome
    and checkpoint, rather than replaying providers through an old object.
    """

    def __init__(
        self,
        factory: Callable[[UUID], NewsPublicationUnitOfWork],
        executor: ResearchReportSyncExecutor,
        context: ProductExecutionContext,
        *,
        check: Callable[[], None],
    ) -> None:
        self._factory, self._executor, self._context = factory, executor, context
        self._check = check
        self._worker = current_product_job_execution(context.owner_user_id)
        self._uncertain = False
        self._published = False
        self._lock = asyncio.Lock()
        self._active()

    def _active(self) -> None:
        if self._uncertain:
            raise ResearchCostUncertain()
        if self._published:
            raise ResearchCostUnavailable()
        if (
            self._worker is None
            or self._worker.product != self._context
            or current_product_job_execution(self._context.owner_user_id)
            != self._worker
            or current_authorization() != self._worker.authorization
        ):
            raise SessionAuthorizationRequired()
        self._check()

    def _capture(
        self, journal: NewsCollectionRun, *, reviewed: bool
    ) -> NewsPublicationCapture:
        self._active()
        with self._factory(self._context.owner_user_id) as uow:
            return uow.news_outcomes.capture(journal, reviewed=reviewed)

    def _publish(
        self,
        journal: NewsCollectionRun,
        saved: SavedNewsOutcome,
        evidence: NewsSaveEvidence,
        payload: bytes,
        seal: NewsJournalSeal,
        before: AutomaticNewsInput,
        quote: ProductJobQuote,
        previous: ProductJobCheckpoint,
    ) -> PublishedNewsPhase:
        self._active()
        worker = self._worker
        if worker is None:
            raise SessionAuthorizationRequired()
        committing = False
        try:
            with self._factory(self._context.owner_user_id) as uow:
                checkpoint = uow.news_outcomes.publish(
                    journal, payload, seal, kind=saved.outcome.kind
                )
                actual = uow.news_outcomes.read(
                    self._context, saved.original.report_id, journal.run_id
                )
                if (
                    actual.payload != payload
                    or actual.seal != seal
                    or actual.attempt != evidence.after
                    or actual.model_completion != evidence.model_completion
                ):
                    raise ResearchCostUnavailable()
                checkpoint.require_bound(
                    self._context, quote, before.execution, actual.attempt
                )
                checkpoint.require_continuation(previous)
                if (
                    len(checkpoint.completed) != len(previous.completed) + 1
                    or checkpoint.completed[-1].phase != "news"
                    or checkpoint.completed[-1].reference.content_sha256 != saved.sha256
                    or actual.attempt.closed_at is not None
                    or actual.attempt.result is not None
                ):
                    raise ResearchCostUnavailable()
                progress = ProductPhaseProgress(
                    before.execution, actual.attempt, checkpoint
                )
                # Handoff may intentionally pause and fence this worker. Do not
                # recheck its old lease after the atomic transition.
                committing = True
                uow.commit()
            self._published = True
            if progress.awaiting_authentication:
                progress = replace(
                    progress, released_worker=(worker.worker_id, worker.fence)
                )
            return PublishedNewsPhase(actual, progress)
        except BaseException as error:
            if committing:
                self._uncertain = True
                raise ResearchCostUncertain() from error
            raise

    async def publish(
        self,
        before: AutomaticNewsInput,
        journal: NewsCollectionRun,
        artifact: NewsEventArtifact | None,
        *,
        quote: ProductJobQuote,
        checkpoint: ProductJobCheckpoint,
    ) -> PublishedNewsPhase:
        async with self._lock:
            self._active()
            checkpoint.require_bound(
                self._context, quote, before.execution, before.attempt
            )
            if checkpoint.current is None or checkpoint.current.phase != "news":
                raise ResearchCostUnavailable()
            if (
                journal.owner_user_id != self._context.owner_user_id
                or journal.attempt_id != self._context.attempt_id
                or journal.request_sha256 != self._context.request_sha256
            ):
                raise ResearchCostUnavailable()
            journal = NewsCollectionRun.model_validate_json(journal.model_dump_json())
            captured = await self._executor.run(
                lambda: self._capture(journal, reviewed=artifact is not None)
            )

            saved, evidence, seal = await self._executor.run(
                lambda: prepare_news_publication(before, journal, captured, artifact)
            )
            payload = saved.to_bytes()
            return await self._executor.run(
                lambda: self._publish(
                    journal, saved, evidence, payload, seal, before, quote, checkpoint
                )
            )
