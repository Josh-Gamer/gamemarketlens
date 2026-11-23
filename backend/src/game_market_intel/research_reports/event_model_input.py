"""Reconstruct mixed C input from the original checkpoint and saved journals.

No source call, fee posting, queue admission or publication occurs here. The SQL
admission owner must independently recapture these exact records and accounting.
In particular, an empty Steam inventory cannot prove absence of webpage evidence.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from uuid import UUID, uuid5

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_news_phase import prepare_news_phase
from game_market_intel.research_reports.automatic_official_web_search import (
    WEB_SEARCH_WINDOW_SECONDS,
    PreparedOfficialWebSearch,
    prepare_official_web_search,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.event_evidence import RetainedEventExcerpt
from game_market_intel.research_reports.event_model_scope import EventModelScope
from game_market_intel.research_reports.event_subjects import EventSubject
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_model_input import known_news_records
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.research_reports.news_provider import (
    NewsModelBinding,
    bind_event_models,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
    WebPagePermission,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.official_web_evidence import (
    retained_official_web_excerpts,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    official_web_log_batch_parameters,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.official_web_projection import (
    WebExtractSnapshot,
    WebSearchSnapshot,
)
from game_market_intel.sources.official_web_source import WebResponseObservation


def _content_seal(journal: OfficialWebCollectionRecord) -> str:
    # Settlement may append money/credit evidence without changing source bytes.
    # Successful extraction uses the same seal as its retained page records.
    return fingerprint(
        [journal.binding.sha256, journal.snapshot.model_dump(mode="json")]
        if journal.snapshot is not None
        else [
            journal.binding.sha256,
            journal.state,
            journal.completed_at.isoformat() if journal.completed_at else None,
            journal.failure,
            journal.release_reason,
        ]
    )


def _awaiting_money(row: OfficialWebCollectionRecord) -> bool:
    return (
        row.state == "finished" and row.money is None and row.budget_assessment is None
    )


def _journal_hashes(rows: tuple[OfficialWebCollectionRecord, ...]) -> tuple[str, ...]:
    return tuple(fingerprint(row.model_dump(mode="json")) for row in rows)


def _records(
    journal: NewsCollectionRun,
    projections: tuple[RetainedNewsProjection, ...],
    web: tuple[OfficialWebCollectionRecord, ...],
    now: datetime,
) -> tuple[RetainedEventExcerpt, ...]:
    records: list[RetainedEventExcerpt] = list(
        known_news_records(journal, projections, now=now)
    )
    for source in web:
        if isinstance(source.snapshot, WebExtractSnapshot):
            records.extend(
                row
                for row in retained_official_web_excerpts(source, now=now)
                if row.use.model_text
            )
    return tuple(sorted(records, key=lambda row: row.sha256))


@dataclass(frozen=True, slots=True, repr=False)
class PreparedEventInput:
    """Derived source custody; current durable authority is still mandatory."""

    journal: NewsCollectionRun
    projections: tuple[RetainedNewsProjection, ...]
    web: tuple[OfficialWebCollectionRecord, ...]
    records: tuple[RetainedEventExcerpt, ...]
    scope: EventModelScope
    cost: ResearchCostPolicy
    authorization_reference: str
    prepared_at: datetime
    subjects: tuple[EventSubject, ...] = ()
    funded_journal_hashes: tuple[str, ...] = ()

    def with_source_reservations(
        self, current: AutomaticNewsInput, policy: UniformResearchPolicy, now: datetime
    ) -> PreparedEventInput:
        """Check the independently captured product against each original reservation.

        This permits constructing the event model input only. The database must
        still check current execution, unposted receipts and both spending limits
        at paid admission. No date or ledger entry changes here.
        """
        self.require_source_custody(now)
        execution, attempt = current.execution, current.attempt
        execution.require_bound(self.scope.context, policy, now)
        attempt.require_live(now)
        web_policy = policy.official_web
        if (
            not self.records
            or attempt.closed_at is not None
            or web_policy is None
            or web_policy.event_model_funding != "full-source-reservation-v1"
            or self.scope.parent_execution_sha256 != execution.sha256
            or self.journal.execution_sha256 != execution.sha256
            or tuple(item.reservation for item in attempt.source_charges)
            != web_policy.reservations
        ):
            raise ValueError("Event funding differs from the admitted product.")
        pending = tuple(row for row in self.web if _awaiting_money(row))
        if not pending:
            return self
        # A finished, unusable response supplies no model evidence. Its original
        # hold remains in the independently read ledger. Only correlatable calls
        # belong to a supplier Logs query.
        identifiable = tuple(
            row for row in pending if not row.uncorrelatable_event_response
        )
        if identifiable:
            official_web_log_batch_parameters(identifiable)
        identities = [
            row.observation.receipt.request_id
            for row in self.web
            if isinstance(row.observation, WebResponseObservation)
            and row.observation.receipt.request_id is not None
        ]
        if len(identities) != len(set(identities)):
            raise ValueError("Duplicate supplier response identity.")
        for row in self.web:
            snapshot = row.snapshot
            if (
                row.exceeded_quote
                or (
                    snapshot is not None
                    and (
                        snapshot.usage.status == "invalid"
                        or (
                            snapshot.usage.reported_credits is not None
                            and snapshot.usage.reported_credits
                            > row.binding.supplier_quote.maximum_credits
                        )
                    )
                )
                or apply_official_web_journal(
                    attempt, row, policy_sha256=policy.sha256, now=now
                )
                != attempt
            ):
                raise ValueError(
                    "Event funding differs from the posted source journal."
                )
        for row in pending:
            snapshot = row.snapshot
            quote = row.binding.supplier_quote
            if (
                (
                    not row.unusable_event_response
                    and (snapshot is None or row.failure is not None)
                )
                or row.credits is not None
                or row.held_usd_nano != quote.reserve_usd_nano
                or row.held_credits != quote.maximum_credits
            ):
                raise ValueError(
                    "Event funding requires a known response and its full hold."
                )
        if {row.binding.operation_id for row in self.web} != {
            charge.receipt.operation_id
            for charge in attempt.source_charges
            if charge.receipt is not None
        }:
            raise ValueError(
                "Event funding requires the whole registered source inventory."
            )
        return replace(self, funded_journal_hashes=_journal_hashes(pending))

    def require_source_custody(self, now: datetime) -> None:
        """Validate saved material only; this does not permit model work."""
        utc(now)
        if (
            now < self.prepared_at
            or self.scope.context
            != ProductExecutionContext(
                self.journal.owner_user_id,
                self.journal.attempt_id,
                self.journal.request_sha256,
            )
            or any(row.binding.context != self.scope.context for row in self.web)
            or self.scope.news_binding_sha256 != self.journal.binding_sha256
            or self.scope.news_collection_sha256
            != fingerprint(self.journal.model_dump(mode="json"))
            or self.scope.web_collection_sha256
            != tuple(sorted(_content_seal(row) for row in self.web))
            or _records(self.journal, self.projections, self.web, now) != self.records
            or any(
                row.state not in {"finished", "released"}
                or row.updated_at > now
                or row.failure in {"web_permission", "web_request_rejected"}
                for row in self.web
            )
        ):
            raise ValueError("Event input is absent, changed or requires fee recovery.")

    def _current(self, now: datetime, *, require_records: bool = True) -> None:
        self.require_source_custody(now)
        pending = tuple(row for row in self.web if _awaiting_money(row))
        if (require_records and not self.records) or (
            _journal_hashes(pending) != self.funded_journal_hashes
        ):
            raise ValueError("Event input is absent, changed or requires fee recovery.")

    def require_model_wait(self, now: datetime) -> None:
        self._current(now)
        self.scope.require_model_wait(now)

    def model_binding(self, operation_id: UUID, *, now: datetime) -> NewsModelBinding:
        self._current(now)
        return bind_event_models(
            self.scope,
            self.records,
            operation_id=operation_id,
            authorization_reference=self.authorization_reference,
            cost=self.cost,
            now=now,
            subjects=self.subjects,
        )


def prepare_event_model_input(
    captured: AutomaticNewsInput,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    worker: ProductJobExecution,
    journal: NewsCollectionRun,
    projections: tuple[RetainedNewsProjection, ...],
    search: OfficialWebCollectionRecord | None,
    extraction: OfficialWebCollectionRecord | None,
    *,
    now: datetime,
) -> PreparedEventInput:
    """Validate the original worker's uninterrupted collected source input."""
    phase = checkpoint.current
    if phase is None or not phase.started_at <= now < phase.deadline_at:
        raise ValueError("Mixed event preparation requires the original active phase.")
    discovered = prepare_official_web_search(
        captured,
        context,
        current_policy,
        quote,
        checkpoint,
        worker,
        now=phase.started_at,
    )
    return rebuild_event_model_input(
        captured,
        context,
        current_policy,
        quote,
        checkpoint,
        discovered,
        journal,
        projections,
        search,
        extraction,
        now=now,
    )


def rebuild_event_model_input(
    captured: AutomaticNewsInput,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    discovered: PreparedOfficialWebSearch,
    journal: NewsCollectionRun,
    projections: tuple[RetainedNewsProjection, ...],
    search: OfficialWebCollectionRecord | None,
    extraction: OfficialWebCollectionRecord | None,
    *,
    now: datetime,
) -> PreparedEventInput:
    """Shared source comparison, never worker or model admission.

    The entry owner must independently re-derive discovery against either the
    current original worker or a sealed recovery origin. SQL repeats that proof.
    """
    utc(now)
    phase = checkpoint.current
    if phase is None or not phase.started_at <= now < phase.deadline_at:
        raise ValueError("Mixed event preparation requires the original active phase.")
    expected = prepare_news_phase(
        captured, context, current_policy, quote, checkpoint, now=phase.started_at
    )
    journal = NewsCollectionRun.model_validate_json(journal.model_dump_json())
    if (
        journal.binding != expected
        or journal.execution_sha256 != captured.execution.sha256
        or (journal.owner_user_id, journal.attempt_id, journal.request_sha256)
        != (context.owner_user_id, context.attempt_id, context.request_sha256)
    ):
        raise ValueError("Mixed input differs from its owned Steam collection.")
    projections = tuple(
        RetainedNewsProjection.model_validate_json(row.model_dump_json())
        for row in projections
    )
    search = (
        # Normalize source records after the entry owner checks their origin.
        OfficialWebCollectionRecord.model_validate_json(search.model_dump_json())
        if search is not None
        else None
    )
    extraction = (
        OfficialWebCollectionRecord.model_validate_json(extraction.model_dump_json())
        if extraction is not None
        else None
    )
    web = tuple(row for row in (search, extraction) if row is not None)
    if any(
        row.state not in {"finished", "released"} or row.updated_at > now for row in web
    ):
        raise ValueError("Mixed input contains unfinished or future web work.")
    if (search.binding if search else None) != discovered.binding:
        raise ValueError("Mixed input lacks the exact original web search.")
    snapshot = search.snapshot if search else None
    policy = captured.execution.policy.official_web
    assert policy is not None
    expected_extract = None
    if (
        isinstance(snapshot, WebSearchSnapshot)
        and snapshot.candidates
        and policy.page_permission is not None
    ):
        assert search is not None
        request = snapshot.extraction(
            tuple(row.ordinal for row in snapshot.candidates[:3])
        )
        deadline = phase.started_at + timedelta(seconds=2 * WEB_SEARCH_WINDOW_SECONDS)
        permission = policy.page_permission.for_execution(deadline)
        expected_extract = OfficialWebCollectionBinding.model_validate(
            {
                **search.binding.model_dump(),
                "operation_id": uuid5(
                    context.attempt_id,
                    "official-web:extract:" + captured.execution.sha256,
                ),
                "request": request,
                "supplier_quote": policy.extract_quote,
                "provider_permission": policy.provider_permission.for_execution(
                    deadline
                ),
                "page_permissions": tuple(
                    WebPagePermission(url=row.url, permission=permission)
                    for row in request.pages
                ),
                "deadline_at": deadline,
            }
        )
    if (extraction.binding if extraction else None) != expected_extract:
        raise ValueError("Mixed input lacks its exact selected extraction.")
    scope = EventModelScope(
        owner_user_id=context.owner_user_id,
        attempt_id=context.attempt_id,
        request_sha256=context.request_sha256,
        parent_execution_sha256=captured.execution.sha256,
        checkpoint_sha256=fingerprint(checkpoint.model_dump(mode="json")),
        news_binding_sha256=journal.binding_sha256,
        news_collection_sha256=fingerprint(journal.model_dump(mode="json")),
        web_collection_sha256=tuple(sorted(_content_seal(row) for row in web)),
        phase_started_at=phase.started_at,
        phase_deadline_at=phase.deadline_at,
    )
    news_policy = captured.execution.policy.news
    assert news_policy is not None
    return PreparedEventInput(
        journal,
        projections,
        web,
        _records(journal, projections, web, now),
        scope,
        news_policy.cost,
        current_policy.authorization_reference,
        now,
    )
