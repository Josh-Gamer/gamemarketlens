"""Known mixed-source absence, preserving the original report and real fees.

This private contract neither admits models nor publishes a database result.
The durable owner must recapture the source inventory and commit the seal and
both untouched stage dispositions atomically under current execution authority.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import Field, TypeAdapter, model_validator

from game_market_intel.daily_product_usage import ProductAttempt, VerifiedEventAbsence
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.recovered_event_input import (
    prepare_retained_event_input,
)
from game_market_intel.research_reports.saved_events import (
    MAX_SAVED_EVENTS_BYTES,
    SavedEventOutcome,
    SavedEventWeb,
    require_saved_web_receipts,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_web_request import (
    OfficialWebExtract,
    OfficialWebSearch,
)


@dataclass(frozen=True, slots=True, repr=False)
class EventAbsenceEvidence:
    before: AutomaticNewsInput
    policy: UniformResearchPolicy
    quote: ProductJobQuote
    checkpoint: ProductJobCheckpoint
    worker: ProductJobExecution
    journal: NewsCollectionRun
    projections: tuple[RetainedNewsProjection, ...]
    web: tuple[OfficialWebCollectionRecord, ...]
    attempt: ProductAttempt
    accounting_wait: OfficialWebAccountingWait | None = None


def verify_event_absence(
    evidence: EventAbsenceEvidence, *, now: datetime
) -> VerifiedEventAbsence:
    """Refuse any usable independent source, unresolved call or unposted money."""
    utc(now)
    before = evidence.before
    attempt = ProductAttempt.model_validate_json(evidence.attempt.model_dump_json())
    if (
        attempt.model_dump(exclude={"source_charges"})
        != before.attempt.model_dump(exclude={"source_charges"})
        or attempt.original is None
        or len(evidence.web) > 2
        or tuple(type(row.binding.request) for row in evidence.web)
        not in {(), (OfficialWebSearch,), (OfficialWebSearch, OfficialWebExtract)}
    ):
        raise ValueError("Event absence changed its parent or source inventory.")
    search = next(
        (r for r in evidence.web if isinstance(r.binding.request, OfficialWebSearch)),
        None,
    )
    extract = next(
        (r for r in evidence.web if isinstance(r.binding.request, OfficialWebExtract)),
        None,
    )
    prepared = prepare_retained_event_input(
        before,
        evidence.worker.product,
        evidence.policy,
        evidence.quote,
        evidence.checkpoint,
        evidence.worker,
        evidence.journal,
        evidence.projections,
        search,
        extract,
        now=now,
        accounting_wait=evidence.accounting_wait,
    )
    prepared._current(now, require_records=False)
    if prepared.records:
        raise ValueError("Usable independent event evidence cannot be omitted.")
    for journal in evidence.web:
        if (
            apply_official_web_journal(
                attempt, journal, policy_sha256=evidence.policy.sha256, now=now
            )
            != attempt
        ):
            raise ValueError("Event absence requires already posted source receipts.")
    present = {
        "official_web_search"
        if isinstance(r.binding.request, OfficialWebSearch)
        else "official_web_extract"
        for r in evidence.web
    }
    if any(
        old.reservation != current.reservation
        or (old.reservation.source not in present and old != current)
        for old, current in zip(
            before.attempt.source_charges, attempt.source_charges, strict=True
        )
    ):
        raise ValueError("Event absence changed unrelated source reservations.")
    scope = prepared.scope
    proof = VerifiedEventAbsence(
        owner_user_id=scope.owner_user_id,
        attempt_id=scope.attempt_id,
        request_sha256=scope.request_sha256,
        execution_sha256=scope.parent_execution_sha256,
        news_plan_sha256=scope.news_binding_sha256,
        collection_sha256=scope.news_collection_sha256,
        original=attempt.original,
        scope=scope,
        verified_at=now,
    )
    attempt.accept_news_absence(proof)
    return proof


class EventAbsenceSeal(Closed):
    version: Literal["event-absence-seal-v1"] = "event-absence-seal-v1"
    outcome_sha256: Hash
    proof: VerifiedEventAbsence


class SavedEventAbsence(Closed):
    """Reading metadata only; no invented model artifact or successful report."""

    schema_version: Literal["saved-news-outcome-v2"] = "saved-news-outcome-v2"
    kind: Literal["no_evidence"] = "no_evidence"
    proof: VerifiedEventAbsence
    collection: NewsCollectionRun
    web: tuple[SavedEventWeb, ...] = Field(max_length=2)

    @property
    def context(self) -> ProductExecutionContext:
        return self.proof.scope.context

    @property
    def completed_at(self) -> datetime:
        return self.proof.verified_at

    @model_validator(mode="after")
    def exact_inventory(self) -> Self:
        journal, scope = self.collection, self.proof.scope
        if (
            journal.state != "known"
            or journal.closed_at is None
            or journal.updated_at > self.completed_at
            or (journal.owner_user_id, journal.attempt_id, journal.request_sha256)
            != (scope.owner_user_id, scope.attempt_id, scope.request_sha256)
            or journal.execution_sha256 != scope.parent_execution_sha256
            or journal.binding_sha256 != scope.news_binding_sha256
            or fingerprint(journal.model_dump(mode="json"))
            != scope.news_collection_sha256
            or journal.binding.original != self.proof.original
            or tuple(sorted(row.content_sha256 for row in self.web))
            != scope.web_collection_sha256
            or len({r.operation_id for r in self.web}) != len(self.web)
            or tuple(row.kind for row in self.web)
            not in {(), ("search",), ("search", "extract")}
            or any(
                row.state == "finished"
                and (
                    (row.money is None and row.budget_assessment is None)
                    or (
                        row.budget_assessment is not None
                        and row.budget_assessment.assessed_at > self.completed_at
                    )
                    or row.failure in {"web_permission", "web_request_rejected"}
                )
                for row in self.web
            )
        ):
            raise ValueError("Saved event absence differs from its sealed inventory.")
        return self

    def to_bytes(self) -> bytes:
        value = self.model_dump_json().encode("utf-8")
        if len(value) > MAX_SAVED_EVENTS_BYTES:
            raise ValueError("Saved event absence exceeds its bounded envelope.")
        return value

    @property
    def sha256(self) -> Hash:
        return hashlib.sha256(self.to_bytes()).hexdigest()

    def _seal(self) -> EventAbsenceSeal:
        return EventAbsenceSeal(outcome_sha256=self.sha256, proof=self.proof)

    @classmethod
    def capture(cls, evidence: EventAbsenceEvidence, *, now: datetime) -> Self:
        proof = verify_event_absence(evidence, now=now)
        return cls(
            proof=proof,
            collection=evidence.journal,
            web=tuple(SavedEventWeb.capture(r) for r in evidence.web),
        )

    def validate_creation(self, evidence: EventAbsenceEvidence) -> EventAbsenceSeal:
        saved = self.model_validate_json(self.to_bytes())
        if self.capture(evidence, now=saved.completed_at) != saved:
            raise ValueError("Saved absence differs from independent source capture.")
        return saved._seal()

    def validate_read(
        self,
        canonical: bytes,
        *,
        context: ProductExecutionContext,
        seal: EventAbsenceSeal,
        attempt: ProductAttempt,
        now: datetime,
    ) -> Self:
        utc(now)
        saved = self.model_validate_json(self.to_bytes())
        attempt = ProductAttempt.model_validate_json(attempt.model_dump_json())
        original = JointReportExport.model_validate_json(canonical)
        if (
            context != saved.context
            or seal != saved._seal()
            or attempt.news_absence != saved.proof
            or attempt.original != saved.proof.original
            or (attempt.owner_user_id, attempt.attempt_id, attempt.request_sha256)
            != (context.owner_user_id, context.attempt_id, context.request_sha256)
            or original.report.report_id != saved.proof.original.report_id
            or hashlib.sha256(canonical).hexdigest()
            != saved.proof.original.content_sha256
            or now < saved.completed_at
        ):
            raise ValueError("Saved event absence lacks its owned original and ledger.")
        require_saved_web_receipts(saved.web, attempt)
        return saved


# One discriminator for the new saved format; the legacy v1 decoder stays strict.
SAVED_EVENT_RESULT: TypeAdapter[SavedEventOutcome | SavedEventAbsence] = TypeAdapter(
    Annotated[SavedEventOutcome | SavedEventAbsence, Field(discriminator="kind")]
)
