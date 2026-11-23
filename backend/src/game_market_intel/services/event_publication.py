"""Publish mixed C results through owned recapture, then one atomic handoff."""

from __future__ import annotations

import json
from dataclasses import dataclass, replace

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.event_absence import (
    EventAbsenceEvidence,
    EventAbsenceSeal,
    SavedEventAbsence,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_review import NewsEventArtifact
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.saved_events import (
    EventJournalSeal,
    EventSaveEvidence,
    SavedEventOutcome,
    SavedEventWeb,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.services.news_publication import DurableNewsPublication
from game_market_intel.services.owned_product_phase import ProductPhaseProgress
from game_market_intel.services.product_accounting_pause import ProductAccountingPause
from game_market_intel.storage.event_snapshot import StoredEventSnapshot
from game_market_intel.storage.postgresql.news_outcome import (
    EventPublicationCapture,
    ReviewedEventHandoff,
)


@dataclass(frozen=True, slots=True, repr=False)
class PublishedEventPhase:
    snapshot: StoredEventSnapshot
    progress: ProductPhaseProgress


def prepare_event_publication(
    before: AutomaticNewsInput,
    captured: EventPublicationCapture,
    artifact: NewsEventArtifact | None,
    *,
    policy: UniformResearchPolicy,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    worker: ProductJobExecution,
    accounting_wait: OfficialWebAccountingWait | None = None,
) -> StoredEventSnapshot:
    """Full graph validation after capture closes, before the write transaction."""
    ledger = captured.ledger
    completion = ledger.completion
    if artifact is not None:
        if completion is None:
            raise ResearchCostUnavailable()
        evidence = EventSaveEvidence(
            before=before,
            policy=policy,
            quote=quote,
            checkpoint=checkpoint,
            worker=worker,
            journal=captured.collection,
            projections=ledger.projections,
            web=captured.web,
            completion=completion,
            accounting_wait=accounting_wait,
        )
        reviewed = SavedEventOutcome(
            collection=captured.collection,
            web=tuple(
                SavedEventWeb.capture(
                    row,
                    funding=policy.official_web is not None
                    and policy.official_web.event_model_funding is not None,
                )
                for row in captured.web
            ),
            model=completion.binding,
            artifact=artifact,
            completed_at=ledger.captured_at,
        )
        seal: EventJournalSeal | EventAbsenceSeal = reviewed.validate_creation(evidence)
        payload = reviewed.to_bytes()
        attempt = ledger.attempt
        model = completion.complete(artifact)
    else:
        if completion is not None:
            raise ResearchCostUnavailable()
        absence = EventAbsenceEvidence(
            before=before,
            policy=policy,
            quote=quote,
            checkpoint=checkpoint,
            worker=worker,
            journal=captured.collection,
            projections=ledger.projections,
            web=captured.web,
            attempt=ledger.attempt,
            accounting_wait=accounting_wait,
        )
        saved = SavedEventAbsence.capture(absence, now=ledger.captured_at)
        seal = saved.validate_creation(absence)
        payload = saved.to_bytes()
        attempt = ledger.attempt.accept_news_absence(saved.proof)
        model = None
    original = before.attempt.original
    if original is None:
        raise ResearchCostUnavailable()
    snapshot = StoredEventSnapshot.capture(
        payload,
        owner=worker.product.owner_user_id,
        report_id=original.report_id,
        context=worker.product,
        seal=seal,
        attempt=attempt,
        model_completion=model,
    )
    snapshot.validate(before.original_bytes, now=ledger.captured_at)
    return snapshot


class DurableEventPublication(DurableNewsPublication):
    """Reuse single-publication, lease and commit-ambiguity protection."""

    def _capture_events(
        self, journal: NewsCollectionRun, *, reviewed: bool
    ) -> EventPublicationCapture:
        self._active()
        with self._factory(self._context.owner_user_id) as uow:
            detached = uow.news_outcomes.capture_events(journal, reviewed=reviewed)
        return detached.validate()

    def _publish_events(
        self,
        journal: NewsCollectionRun,
        expected: StoredEventSnapshot,
        before: AutomaticNewsInput,
        quote: ProductJobQuote,
        previous: ProductJobCheckpoint,
    ) -> PublishedEventPhase | ProductAccountingPause:
        self._active()
        worker = self._worker
        if worker is None or expected.context != self._context:
            raise ResearchCostUnavailable()
        committing = False
        try:
            with self._factory(self._context.owner_user_id) as uow:
                handoff = uow.news_outcomes.publish_events(
                    journal,
                    expected.payload,
                    expected.seal,
                    kind="reviewed"
                    if expected.model_completion is not None
                    else "no_evidence",
                )
                if isinstance(handoff, ReviewedEventHandoff):
                    checkpoint, wait, actual = (
                        handoff.checkpoint,
                        handoff.waiting,
                        handoff.snapshot,
                    )
                else:
                    checkpoint, wait = handoff, None
                    actual = uow.news_outcomes.read_events(
                        self._context, expected.report_id, journal.run_id
                    )
                if actual != expected:
                    raise ResearchCostUnavailable()
                checkpoint.require_bound(
                    self._context, quote, before.execution, actual.attempt
                )
                checkpoint.require_continuation(previous)
                if (
                    len(checkpoint.completed) != len(previous.completed) + 1
                    or checkpoint.completed[-1].phase != "news"
                    or checkpoint.completed[-1].reference.content_sha256
                    != actual.seal.outcome_sha256
                    or actual.attempt.closed_at is not None
                    or actual.attempt.result is not None
                ):
                    raise ResearchCostUnavailable()
                needs_lookup = any(
                    "reservation_at_review" in item
                    and item["reservation_at_review"].get("log_lookup") != "unavailable"
                    for item in json.loads(expected.payload)["web"]
                )
                if needs_lookup != (wait is not None):
                    raise ResearchCostUnavailable()
                if wait is not None and (
                    wait.checkpoint_sha256
                    != fingerprint(checkpoint.model_dump(mode="json"))
                    or not checkpoint.completed
                    or checkpoint.current is not None
                    or checkpoint.next_phase != "strategy"
                    or checkpoint.completed[-1].completed_at != wait.opened_at
                    or checkpoint.completed[-1].reference.operation_id
                    != wait.news_run_id
                ):
                    raise ResearchCostUnavailable()
                progress = ProductPhaseProgress(
                    before.execution, actual.attempt, checkpoint
                )
                # Atomic handoff can release this worker. Its committed receipt,
                # not another check of the old lease, conveys the pause.
                committing = True
                uow.commit()
            self._published = True
            if wait is not None:
                return ProductAccountingPause(
                    before.execution, checkpoint, wait, (worker.worker_id, worker.fence)
                )
            if progress.awaiting_authentication:
                progress = replace(
                    progress, released_worker=(worker.worker_id, worker.fence)
                )
            return PublishedEventPhase(actual, progress)
        except BaseException as error:
            if committing:
                self._uncertain = True
                raise ResearchCostUncertain() from error
            raise

    async def publish_events(
        self,
        before: AutomaticNewsInput,
        journal: NewsCollectionRun,
        artifact: NewsEventArtifact | None,
        *,
        policy: UniformResearchPolicy,
        quote: ProductJobQuote,
        checkpoint: ProductJobCheckpoint,
        accounting_wait: OfficialWebAccountingWait | None = None,
    ) -> PublishedEventPhase | ProductAccountingPause:
        async with self._lock:
            self._active()
            worker = self._worker
            if (
                worker is None
                or before.execution.version != "automatic-research-plan-v7"
            ):
                raise ResearchCostUnavailable()
            checkpoint.require_bound(
                self._context, quote, before.execution, before.attempt
            )
            if checkpoint.current is None or checkpoint.current.phase != "news":
                raise ResearchCostUnavailable()
            captured = await self._executor.run(
                lambda: self._capture_events(journal, reviewed=artifact is not None)
            )
            expected = await self._executor.run(
                lambda: prepare_event_publication(
                    before,
                    captured,
                    artifact,
                    policy=policy,
                    quote=quote,
                    checkpoint=checkpoint,
                    worker=worker,
                    accounting_wait=accounting_wait,
                )
            )
            return await self._executor.run(
                lambda: self._publish_events(
                    journal, expected, before, quote, checkpoint
                )
            )
