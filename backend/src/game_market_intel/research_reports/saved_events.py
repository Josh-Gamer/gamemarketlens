"""Versioned mixed event custody; private immutable bytes, not runtime authority.

Search metadata never becomes evidence. Creation re-derives the exact owned
source input and model binding; reading requires a separately captured seal,
original report and ledgers. SQL publication and read authorization remain duties
of the durable owner. Legacy saved-news-v1 is unchanged and still rejects web data.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.daily_product_usage import ProductAttempt, SavedProductOriginal
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.event_model_input import _content_seal
from game_market_intel.research_reports.event_subject_custody import with_event_subjects
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_completion_input import NewsCompletionInput
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.research_reports.news_provider import (
    NewsModelBinding,
    bind_event_models,
)
from game_market_intel.research_reports.news_review import NewsEventArtifact
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
    WebReleaseReason,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.official_web_budget import WebBudgetAssessment
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.recovered_event_input import (
    prepare_retained_event_input,
)
from game_market_intel.research_reports.saved_news import (
    MAX_SAVED_NEWS_BYTES,
    NewsModelCompletion,
    validate_news_model_completion,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_web_projection import (
    WebExtractSnapshot,
    WebSearchSnapshot,
)
from game_market_intel.sources.official_web_request import (
    WEB_EXTRACT_BYTES,
    WEB_EXTRACT_PAGES,
    WEB_SEARCH_RESULTS,
    OfficialWebExtract,
    OfficialWebSearch,
    WebCandidate,
)
from game_market_intel.sources.official_web_source import WebFailure

# The successor envelope has separate headroom for the bounded new web input.
# Mixed publication/storage use this limit; legacy v1 keeps MAX_SAVED_NEWS_BYTES.
# This is a custody bound, not evidence of model token or PDF capacity.
MAX_SAVED_EVENTS_BYTES = MAX_SAVED_NEWS_BYTES + WEB_EXTRACT_BYTES


class SavedEventPage(Closed):
    """Coverage only; excerpt text appears once in the reviewed artifact."""

    candidate: WebCandidate
    status: Literal[
        "extracted",
        "not_returned",
        "provider_failed",
        "invalid_content",
        "conflicting_response",
    ]
    excerpt_sha256: Hash | None
    locally_truncated: bool


class SavedEventReservation(Closed):
    """Original risk held when the review was saved, independent of later posting."""

    version: Literal["full-source-reservation-v1"] = "full-source-reservation-v1"
    quote_sha256: Hash
    journal_sha256: Hash
    reserved_usd_nano: int = Field(gt=0, le=8_000_000)
    log_lookup: Literal["unavailable"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class SavedEventWeb(Closed):
    operation_id: UUID
    kind: Literal["search", "extract"]
    binding_sha256: Hash
    content_sha256: Hash
    state: Literal["finished", "released"]
    failure: WebFailure | None
    release_reason: WebReleaseReason | None
    candidate_count: int | None = Field(ge=0, le=WEB_SEARCH_RESULTS)
    pages: tuple[SavedEventPage, ...] = Field(max_length=WEB_EXTRACT_PAGES)
    money: WebMoneyEvidence | None
    budget_assessment: WebBudgetAssessment | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    reservation_at_review: SavedEventReservation | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def assessment_binding(self) -> Self:
        if self.reservation_at_review is not None and (
            self.state != "finished"
            or self.failure not in {None, "web_response_invalid"}
            or (
                self.reservation_at_review.log_lookup
                and self.failure != "web_response_invalid"
            )
            or (
                self.failure is not None
                and (self.pages or self.candidate_count is not None)
            )
            or self.money is not None
            or self.budget_assessment is not None
        ):
            raise ValueError(
                "A held source must have a terminal response and pending accounting."
            )
        if self.budget_assessment is not None and (
            self.state != "finished"
            or self.budget_assessment.binding_sha256 != self.binding_sha256
        ):
            raise ValueError("Saved web assessment differs from its source binding.")
        return self

    @classmethod
    def capture(
        cls, value: OfficialWebCollectionRecord, *, funding: bool = False
    ) -> Self:
        journal = OfficialWebCollectionRecord.model_validate_json(
            value.model_dump_json()
        )
        state = journal.state
        if state != "finished" and state != "released":
            raise ValueError("Saved event source is not terminal.")
        snapshot = journal.snapshot
        if (
            funding
            and journal.failure is not None
            and not journal.unusable_event_response
        ):
            if (
                state == "finished"
                and journal.money is None
                and journal.budget_assessment is None
            ):
                raise ValueError(
                    "An unresolved source requires a complete bounded response."
                )
        return cls(
            operation_id=journal.binding.operation_id,
            kind="search"
            if isinstance(journal.binding.request, OfficialWebSearch)
            else "extract",
            binding_sha256=journal.binding.sha256,
            content_sha256=_content_seal(journal),
            state=state,
            failure=journal.failure,
            release_reason=journal.release_reason,
            candidate_count=len(snapshot.candidates)
            if isinstance(snapshot, WebSearchSnapshot)
            else None,
            pages=tuple(
                SavedEventPage(
                    candidate=page.candidate,
                    status=page.status,
                    excerpt_sha256=page.excerpt_sha256,
                    locally_truncated=page.locally_truncated,
                )
                for page in snapshot.pages
            )
            if isinstance(snapshot, WebExtractSnapshot)
            else (),
            money=journal.money,
            budget_assessment=journal.budget_assessment,
            reservation_at_review=SavedEventReservation(
                quote_sha256=fingerprint(
                    journal.binding.supplier_quote.model_dump(mode="json")
                ),
                journal_sha256=fingerprint(journal.model_dump(mode="json")),
                reserved_usd_nano=journal.held_usd_nano,
                log_lookup="unavailable"
                if journal.uncorrelatable_event_response
                else None,
            )
            if funding
            and state == "finished"
            and journal.money is None
            and journal.budget_assessment is None
            else None,
        )


@dataclass(frozen=True, slots=True, repr=False)
class EventSaveEvidence:
    before: AutomaticNewsInput
    policy: UniformResearchPolicy
    quote: ProductJobQuote
    checkpoint: ProductJobCheckpoint
    worker: ProductJobExecution
    journal: NewsCollectionRun
    projections: tuple[RetainedNewsProjection, ...]
    web: tuple[OfficialWebCollectionRecord, ...]
    completion: NewsCompletionInput
    accounting_wait: OfficialWebAccountingWait | None = None


class EventJournalSeal(Closed):
    version: Literal["news-journal-seal-v2"] = "news-journal-seal-v2"
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    original: SavedProductOriginal
    outcome_sha256: Hash
    scope_sha256: Hash
    model_completion_sha256: Hash
    completed_at: datetime
    _utc = field_validator("completed_at")(utc)


class SavedEventOutcome(Closed):
    """Reviewed mixed C result; no empty-source success or legacy format coercion."""

    schema_version: Literal["saved-news-outcome-v2"] = "saved-news-outcome-v2"
    kind: Literal["reviewed"] = "reviewed"
    collection: NewsCollectionRun
    web: tuple[SavedEventWeb, ...] = Field(max_length=2)
    model: NewsModelBinding
    artifact: NewsEventArtifact
    completed_at: datetime
    _utc = field_validator("completed_at")(utc)

    @property
    def context(self) -> ProductExecutionContext:
        return self.model.context

    @property
    def original(self) -> SavedProductOriginal:
        return self.collection.binding.original

    def to_bytes(self) -> bytes:
        value = self.model_dump_json().encode("utf-8")
        if len(value) > MAX_SAVED_EVENTS_BYTES:
            raise ValueError("Saved event outcome exceeds its bounded envelope.")
        return value

    @property
    def sha256(self) -> Hash:
        return hashlib.sha256(self.to_bytes()).hexdigest()

    @model_validator(mode="after")
    def exact_reviewed_input(self) -> Self:
        model, artifact, journal = self.model, self.artifact, self.collection
        scope = model.scope
        if (
            model.version not in {"news-model-binding-v2", "news-model-binding-v3"}
            or artifact.subjects != model.subjects
            or scope is None
            or journal.state != "known"
            or journal.closed_at is None
            or scope.context != self.context
            or (journal.owner_user_id, journal.attempt_id, journal.request_sha256)
            != (
                self.context.owner_user_id,
                self.context.attempt_id,
                self.context.request_sha256,
            )
            or scope.parent_execution_sha256 != journal.execution_sha256
            or scope.news_binding_sha256 != journal.binding_sha256
            or scope.news_collection_sha256
            != fingerprint(journal.model_dump(mode="json"))
            or scope.web_collection_sha256
            != tuple(sorted(row.content_sha256 for row in self.web))
            or len({row.kind for row in self.web}) != len(self.web)
            or len({row.operation_id for row in self.web}) != len(self.web)
            or tuple(row.kind for row in self.web)
            not in {(), ("search",), ("search", "extract")}
            or not journal.updated_at
            <= model.created_at
            <= artifact.generated_at
            <= self.completed_at
            < model.deadline_at
            or artifact.analysis_id != "news-" + model.operation_id.hex
            or artifact.owner_user_id != str(model.owner_user_id)
            or artifact.product_request_id != str(model.attempt_id)
            or artifact.synthetic != model.cost.synthetic
            or artifact.records
            != tuple(sorted(artifact.records, key=lambda row: row.sha256))
            or fingerprint([row.model_dump(mode="json") for row in artifact.records])
            != model.records_sha256
            or any(
                row.state == "finished"
                and (
                    (
                        row.money is None
                        and row.budget_assessment is None
                        and row.reservation_at_review is None
                    )
                    or (
                        row.budget_assessment is not None
                        and row.budget_assessment.assessed_at > self.completed_at
                    )
                    or row.failure in {"web_permission", "web_request_rejected"}
                )
                for row in self.web
            )
        ):
            raise ValueError("Saved mixed events differ from their exact owned input.")
        return self

    def _seal(self, completion: NewsModelCompletion) -> EventJournalSeal:
        assert self.model.scope is not None
        return EventJournalSeal(
            owner_user_id=self.context.owner_user_id,
            attempt_id=self.context.attempt_id,
            request_sha256=self.context.request_sha256,
            original=self.original,
            outcome_sha256=self.sha256,
            scope_sha256=self.model.scope.sha256,
            model_completion_sha256=fingerprint(completion.model_dump(mode="json")),
            completed_at=self.completed_at,
        )

    def validate_creation(self, evidence: EventSaveEvidence) -> EventJournalSeal:
        saved = self.model_validate_json(self.to_bytes())
        captured = NewsCompletionInput.model_validate_json(
            evidence.completion.model_dump_json()
        )
        before, after = evidence.before, captured.attempt
        if (
            captured.version != "news-completion-input-v2"
            or captured.binding != saved.model
            or captured.captured_at != saved.completed_at
            or evidence.journal != saved.collection
            or saved.web
            != tuple(
                SavedEventWeb.capture(
                    row,
                    funding=evidence.policy.official_web is not None
                    and evidence.policy.official_web.event_model_funding is not None,
                )
                for row in evidence.web
            )
            or len(evidence.web) > 2
            or before.attempt.original != saved.original
            or hashlib.sha256(before.original_bytes).hexdigest()
            != saved.original.content_sha256
            or after.original != saved.original
            or after.created_at != before.attempt.created_at
            or after.window != before.attempt.window
            or after.policy_version != before.attempt.policy_version
            or after.execution_budget != before.attempt.execution_budget
            or after.stages[:2] != before.attempt.stages[:2]
            or after.stages[4:] != before.attempt.stages[4:]
        ):
            raise ValueError(
                "Mixed publication differs from independent creation custody."
            )
        search = next(
            (
                row
                for row in evidence.web
                if isinstance(row.binding.request, OfficialWebSearch)
            ),
            None,
        )
        extraction = next(
            (
                row
                for row in evidence.web
                if isinstance(row.binding.request, OfficialWebExtract)
            ),
            None,
        )
        prepared = prepare_retained_event_input(
            before,
            saved.context,
            evidence.policy,
            evidence.quote,
            evidence.checkpoint,
            evidence.worker,
            evidence.journal,
            evidence.projections,
            search,
            extraction,
            now=saved.completed_at,
            accounting_wait=evidence.accounting_wait,
        )
        if saved.model.version == "news-model-binding-v3":
            prepared = with_event_subjects(prepared, before)
        if any(source.reservation_at_review is not None for source in saved.web):
            prepared = prepared.with_source_reservations(
                replace(before, attempt=after), evidence.policy, saved.completed_at
            )
        prepared._current(saved.completed_at)
        if (
            prepared.records != captured.records
            or bind_event_models(
                prepared.scope,
                prepared.records,
                operation_id=saved.model.operation_id,
                authorization_reference=prepared.authorization_reference,
                cost=prepared.cost,
                subjects=prepared.subjects,
                now=saved.model.created_at,
            )
            != saved.model
            or any(
                row.completed_at is not None
                and row.completed_at > saved.model.created_at
                for row in evidence.web
            )
        ):
            raise ValueError("Mixed publication differs from re-derived model sources.")
        # Readback must already contain every committed transition. Do not
        # reconstruct a fictitious registration-to-completion write sequence.
        for row in evidence.web:
            if (
                apply_official_web_journal(
                    after,
                    row,
                    policy_sha256=evidence.policy.sha256,
                    now=saved.completed_at,
                )
                != after
            ):
                raise ValueError(
                    "Mixed publication lacks the exact source fee receipt."
                )
        present = {"official_web_" + row.kind for row in saved.web}
        if any(
            old.reservation != current.reservation
            or (old.reservation.source not in present and old != current)
            for old, current in zip(
                before.attempt.source_charges, after.source_charges, strict=True
            )
        ):
            raise ValueError("Mixed publication changed unrelated source charges.")
        completion = captured.complete(saved.artifact)
        validate_news_model_completion(
            saved.model, saved.artifact, saved.completed_at, after, completion
        )
        return saved._seal(completion)

    def validate_read(
        self,
        canonical: bytes,
        *,
        context: ProductExecutionContext,
        seal: EventJournalSeal,
        attempt: ProductAttempt,
        model_completion: NewsModelCompletion,
        now: datetime,
    ) -> Self:
        """Use immutable owned evidence; original execution expiry is historical."""
        utc(now)
        saved = self.model_validate_json(self.to_bytes())
        original = JointReportExport.model_validate_json(canonical)
        if (
            context != saved.context
            or seal != saved._seal(model_completion)
            or original.report.report_id != saved.original.report_id
            or hashlib.sha256(canonical).hexdigest() != saved.original.content_sha256
            or (attempt.owner_user_id, attempt.attempt_id, attempt.request_sha256)
            != (context.owner_user_id, context.attempt_id, context.request_sha256)
            or attempt.original != saved.original
            or not isinstance(attempt.execution_budget, AutomaticProductBudget)
            or saved.model.scope is None
            or attempt.execution_budget.plan_sha256
            != saved.model.scope.parent_execution_sha256
            or now < saved.completed_at
        ):
            raise ValueError(
                "Mixed saved outcome differs from its independently captured seal."
            )
        validate_news_model_completion(
            saved.model, saved.artifact, saved.completed_at, attempt, model_completion
        )
        for record in saved.artifact.records:
            record.require_retained(str(context.owner_user_id), now)
        require_saved_web_receipts(saved.web, attempt)
        return saved


def require_saved_web_receipts(
    web: tuple[SavedEventWeb, ...], attempt: ProductAttempt
) -> None:
    """Shared immutable readback for reviewed and no-evidence outcomes."""
    for source in web:
        selected = next(
            (
                row
                for row in attempt.source_charges
                if row.reservation.source == "official_web_" + source.kind
            ),
            None,
        )
        receipt = selected.receipt if selected is not None else None
        money = source.money
        if (
            receipt is None
            or receipt.operation_id != source.operation_id
            or receipt.binding_sha256 != source.binding_sha256
            or receipt.state != source.state
            or (
                source.reservation_at_review is not None
                and (
                    selected is None
                    or selected.reservation.quote_sha256
                    != source.reservation_at_review.quote_sha256
                    or selected.reservation.reserved_units
                    != source.reservation_at_review.reserved_usd_nano
                    or (
                        receipt.revision == 4
                        and receipt.journal_sha256
                        != source.reservation_at_review.journal_sha256
                    )
                    or (
                        receipt.money is None
                        and receipt.budget_assessment is None
                        and selected.held_units
                        != source.reservation_at_review.reserved_usd_nano
                    )
                )
            )
            or (
                source.budget_assessment is not None
                and receipt.budget_assessment != source.budget_assessment
            )
            or (
                money is not None
                and (
                    receipt.money is None
                    or receipt.money.actual_units != money.actual_usd_nano
                    or receipt.money.evidence_sha256 != money.evidence_sha256
                    or receipt.money.verified_at != money.verified_at
                )
            )
        ):
            raise ValueError("Saved web source differs from its durable product fee.")
