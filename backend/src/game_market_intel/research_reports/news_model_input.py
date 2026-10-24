"""Prepare C model input from owned, permission-filtered saved source custody.

No provider, queue, model permit or fee mutation occurs here. The worker must
capture through authenticated repositories, close its read transaction, and
recapture the exact seals in the durable model admission transaction. This
preparation neither admits a call nor turns missing saved bytes into absence.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from game_market_intel.daily_product_usage import VerifiedNewsAbsence
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_news_phase import prepare_news_phase
from game_market_intel.research_reports.automatic_news_plan import (
    verify_unplanned_news_absence,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
    NewsProjectionOutcome,
    verify_news_absence,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_evidence import (
    NewsExcerptUse,
    RetainedNewsExcerpt,
)
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.steam_news import NEWS_ITEMS


def known_news_records(
    journal: NewsCollectionRun,
    projections: tuple[RetainedNewsProjection, ...],
    *,
    now: datetime,
) -> tuple[RetainedNewsExcerpt, ...]:
    """Derive every model-permitted item; keep safe omissions distinct from loss."""
    utc(now)
    journal = NewsCollectionRun.model_validate_json(journal.model_dump_json())
    if (
        journal.state != "known"
        or journal.closed_at is None
        or journal.updated_at > now
        or len(projections)
        != sum(
            isinstance(row.outcome, NewsProjectionOutcome)
            for row in journal.collection_receipts
        )
    ):
        raise ValueError("News model preparation lacks a complete known journal.")
    plan = journal.binding.plan
    sources = plan.sources if plan else ()
    remaining = iter(projections)
    records: list[RetainedNewsExcerpt] = []
    for source, receipt in zip(sources, journal.collection_receipts, strict=True):
        if not isinstance(receipt.outcome, NewsProjectionOutcome):
            # Classified ordinary failures and queue omissions are retained in
            # the journal. They cannot discard another source's valid projection.
            continue
        projection = RetainedNewsProjection.model_validate_json(
            next(remaining).model_dump_json()
        )
        prior = NewsCollectionReceipt.model_validate(
            {**receipt.model_dump(), "outcome": None}
        )
        if (
            projection.snapshot_sha256 != receipt.outcome.snapshot_sha256
            or projection.classify(prior, source, now=receipt.updated_at) != receipt
        ):
            raise ValueError("News model input differs from saved source custody.")
        projection.require_source(source, now=now)
        permission = source.permission
        if not permission.model_text:
            continue
        assert plan is not None
        for item in projection.items:
            use = NewsExcerptUse(
                owner_user_id=str(journal.owner_user_id),
                product_request_id=str(journal.attempt_id),
                request_sha256=fingerprint(source.request.model_dump(mode="json")),
                item_sha256=fingerprint(item.model_dump(mode="json")),
                gid=item.gid,
                authorization_reference=permission.authorization_reference,
                storage=True,
                model_text=True,
                display=permission.display,
                export=permission.export,
                synthetic=plan.cost.synthetic,
                custody="report_manual_deletion"
                if permission.retention_until is None
                else "external_deadline",
                retention_until=permission.retention_until,
            )
            record = RetainedNewsExcerpt(
                request=projection.request,
                item=item,
                use=use,
                retrieved_at=projection.retrieved_at,
                response_sha256=projection.response_sha256,
                response_bytes=projection.response_bytes,
            )
            record.require_retained(str(journal.owner_user_id), now)
            records.append(record)
    if len(records) > NEWS_ITEMS or len(
        {(row.request.subject_id, row.item.gid) for row in records}
    ) != len(records):
        raise ValueError("News model input exceeds its shared item inventory.")
    return tuple(sorted(records, key=lambda row: row.sha256))


@dataclass(frozen=True, slots=True, repr=False)
class PreparedNewsInput:
    """Checked input and explicit absence, never a durable dispatch capability."""

    journal: NewsCollectionRun
    projections: tuple[RetainedNewsProjection, ...]
    records: tuple[RetainedNewsExcerpt, ...]
    absence: VerifiedNewsAbsence | None
    prepared_at: datetime

    def _model_current(self, now: datetime) -> None:
        utc(now)
        if (
            now < self.prepared_at
            or self.absence is not None
            or not self.records
            or known_news_records(self.journal, self.projections, now=now)
            != self.records
        ):
            raise ValueError("News model input is absent, changed or expired.")

    def require_model_wait(self, now: datetime) -> None:
        """Check before queue entry, without holding a model or database permit."""
        self._model_current(now)
        plan = self.journal.binding.plan
        assert plan is not None
        plan.require_model_wait(now)

    def model_binding(self, operation_id: UUID, *, now: datetime) -> NewsModelBinding:
        """Calculate after queue claim; durable admission must still recapture."""
        self._model_current(now)
        plan = self.journal.binding.plan
        assert plan is not None
        return plan.model_binding(operation_id, self.records, now=now)


def prepare_news_model_input(
    captured: AutomaticNewsInput,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    journal: NewsCollectionRun,
    projections: tuple[RetainedNewsProjection, ...],
    *,
    now: datetime,
) -> PreparedNewsInput:
    """Rebuild from fixed phase, saved original and complete source observations."""
    binding = prepare_news_phase(
        captured, context, current_policy, quote, checkpoint, now=now
    )
    journal = NewsCollectionRun.model_validate_json(journal.model_dump_json())
    if (
        (journal.owner_user_id, journal.attempt_id, journal.request_sha256)
        != (context.owner_user_id, context.attempt_id, context.request_sha256)
        or journal.binding != binding
        or journal.execution_sha256 != captured.execution.sha256
    ):
        raise ValueError("News model input differs from its current owned phase.")
    projections = tuple(
        RetainedNewsProjection.model_validate_json(row.model_dump_json())
        for row in projections
    )
    records = known_news_records(journal, projections, now=now)
    absence = None
    if not records:
        absence = (
            verify_news_absence(
                captured.execution,
                binding.plan,
                captured.attempt,
                journal.collection_receipts,
                now=now,
            )
            if binding.plan is not None
            else verify_unplanned_news_absence(
                captured.execution, binding, captured.attempt, now=now
            )
        )
    return PreparedNewsInput(journal, projections, records, absence, now)
