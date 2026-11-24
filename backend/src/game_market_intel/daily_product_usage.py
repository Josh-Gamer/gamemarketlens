"""Daily product accounting; shared provider and monetary guards remain separate.

Repository adapters must apply these transitions under the owner's database
lock. They do not authenticate, dispatch, publish, alter a cost receipt or
activate a quota. Limits have no defaults: an adopted policy supplies values.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.daily_product_source import (
    ProductSourceCharge,
)
from game_market_intel.product_evidence_refusal import (
    ProductEvidenceRefusal,
)
from game_market_intel.product_policy import (
    GENERATION_COUNT,
    PRODUCT_USAGE,
    AccountProductPolicy,
)
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.competition_product_budget import (
    CompetitionProductBudget,
)
from game_market_intel.research_reports.cost_policy import (
    MAX_MONEY,
    CostStage,
    ResearchCostPolicy,
)
from game_market_intel.research_reports.event_model_scope import EventModelScope
from game_market_intel.research_reports.model_abandonment import (
    ModelRequestAbandonment,
)
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelRequestBinding,
)
from game_market_intel.research_reports.report_language import ReportLanguage

type ProductKind = Literal["report", "translation", "strategy"]
type ProductLedgerKind = ProductKind | Literal["event_review"]
type ProductStage = Literal[
    "extraction",
    "synthesis",
    "news_research",
    "news_review",
    "strategic_synthesis",
    "strategic_review",
    "language",
]
type ProductRefusal = Literal["daily_reports", "daily_attempts", "daily_risk"]

# Whole-product lease, separate from personal cooldown and each shorter fee slot.
# Covers five bounded model stages plus three queue waits and saved validation.
# Frozen by SC21; SQL maintenance uses this same thirty-minute duration.
PRODUCT_LEASE = timedelta(minutes=30)


def require_utc(value: datetime) -> None:
    if type(value) is not datetime or value.utcoffset() != timedelta(0):
        raise ValueError("A UTC database timestamp is required.")


class StrictRecord(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")


class DailyWindow(StrictRecord):
    day: date
    starts_at: datetime
    resets_at: datetime

    @model_validator(mode="after")
    def check_window(self) -> Self:
        require_utc(self.starts_at)
        require_utc(self.resets_at)
        if self.starts_at != datetime.combine(
            self.day, time(), tzinfo=UTC
        ) or self.resets_at != self.starts_at + timedelta(days=1):
            raise ValueError("Daily window is invalid.")
        return self

    @classmethod
    def containing(cls, now: datetime) -> Self:
        require_utc(now)
        start = datetime.combine(now.date(), time(), tzinfo=UTC)
        return cls(day=now.date(), starts_at=start, resets_at=start + timedelta(days=1))


class DailyProductLimits(StrictRecord):
    version: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]{0,63}$")
    timezone: Literal["UTC"]
    successful_reports: int = Field(ge=0, le=1_000_000)
    paid_attempts: int = Field(ge=0, le=1_000_000)
    risk_units: int = Field(ge=0, le=MAX_MONEY)


def product_stage(kind: ExecutionKind, stage: CostStage) -> ProductStage:
    if kind == "research" and stage in ("extraction", "synthesis"):
        return stage
    if kind == "translation" and stage == "translation":
        return "language"
    if kind == "strategy" and stage in ("extraction", "synthesis"):
        return "strategic_synthesis" if stage == "extraction" else "strategic_review"
    if kind == "news" and stage in ("extraction", "synthesis"):
        return "news_research" if stage == "extraction" else "news_review"
    raise ValueError("Execution kind and cost stage do not match.")


class ProductExecutionBinding(StrictRecord):
    """Exact model request identity, never evidence of remote completion."""

    kind: ExecutionKind
    request: ModelRequestBinding

    @model_validator(mode="after")
    def check_binding(self) -> Self:
        product_stage(self.kind, self.request.stage)
        if not self.request.operation_id.int:
            raise ValueError("Execution operation is invalid.")
        return self

    @property
    def stage(self) -> ProductStage:
        return product_stage(self.kind, self.request.stage)


class SavedProductOriginal(StrictRecord):
    """Internal binding written atomically with the saved original."""

    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bound_at: datetime

    @model_validator(mode="after")
    def check_binding(self) -> Self:
        require_utc(self.bound_at)
        return self


class VerifiedOriginalLanguage(StrictRecord):
    """Evidence from validating the saved original; no model invocation."""

    original: SavedProductOriginal
    language: ReportLanguage
    verified_at: datetime

    @model_validator(mode="after")
    def check_time(self) -> Self:
        require_utc(self.verified_at)
        if self.verified_at < self.original.bound_at:
            raise ValueError("Language validation predates the saved original.")
        return self


class VerifiedNewsAbsence(StrictRecord):
    """Internal receipt from the complete, known C collection inventory.

    Not browser input or evidence that a model call costs zero. The durable
    owner must compare its source journal and freeze both unused stages atomically.
    """

    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    execution_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    news_plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    collection_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    original: SavedProductOriginal
    reason: Literal["no_usable_news_evidence", "no_verified_news_identity"] = (
        "no_usable_news_evidence"
    )
    verified_at: datetime

    @model_validator(mode="after")
    def bound_completion(self) -> Self:
        require_utc(self.verified_at)
        if (
            not self.owner_user_id.int
            or not self.attempt_id.int
            or self.verified_at < self.original.bound_at
        ):
            raise ValueError("News absence lacks an owned completed source inventory.")
        return self


class VerifiedEventAbsence(VerifiedNewsAbsence):
    """Mixed-source absence; current SQL custody must independently agree."""

    version: Literal["verified-event-absence-v1"] = "verified-event-absence-v1"
    scope: EventModelScope
    reason: Literal["no_usable_news_evidence"] = "no_usable_news_evidence"

    @model_validator(mode="after")
    def complete_mixed_scope(self) -> Self:
        scope = self.scope
        if (
            (self.owner_user_id, self.attempt_id, self.request_sha256)
            != (scope.owner_user_id, scope.attempt_id, scope.request_sha256)
            or self.execution_sha256 != scope.parent_execution_sha256
            or self.news_plan_sha256 != scope.news_binding_sha256
            or self.collection_sha256 != scope.news_collection_sha256
            or not self.original.bound_at
            <= scope.phase_started_at
            <= self.verified_at
            < scope.phase_deadline_at
        ):
            raise ValueError("Event absence differs from its full source scope.")
        return self


class ModelBudgetAssessment(StrictRecord):
    """Original assessment receipt retained when later usage replaces its charge."""

    case_id: UUID
    request_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    assessed_at: datetime
    units: int = Field(gt=0, le=MAX_MONEY)

    @model_validator(mode="after")
    def checked(self) -> Self:
        require_utc(self.assessed_at)
        if not self.case_id.int:
            raise ValueError("Model budget assessment requires an audited case.")
        return self


class StageCharge(StrictRecord):
    """A bound stage, including any separately assessed budget."""

    native_language: VerifiedOriginalLanguage | None = None
    cost_policy: ResearchCostPolicy | None = None
    execution: ProductExecutionBinding | None = None
    stage: ProductStage
    reserved_units: int = Field(gt=0, le=MAX_MONEY)
    state: Literal[
        "planned",
        "claimed",
        "dispatched",
        "settled",
        "uncertain",
        "unconfirmed",
        "cancelled",
        "native_language",
        "no_evidence",
    ]
    claimed_at: datetime | None = None
    dispatched_at: datetime | None = None
    settled_at: datetime | None = None
    actual_units: int | None = Field(default=None, ge=0, le=MAX_MONEY)
    reconciled_at: datetime | None = None
    late_invocation_observed_at: datetime | None = None
    abandonment: ModelRequestAbandonment | None = None
    budget_assessment: ModelBudgetAssessment | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def check_charge(self) -> Self:
        assessment = self.budget_assessment
        if assessment is not None and (
            self.execution is None
            or self.cost_policy is None
            or self.state not in {"uncertain", "settled"}
            or self.execution.request.request_sha256 != assessment.request_sha256
            or self.reserved_units != assessment.units
            or self.claimed_at is None
            or (self.dispatched_at or self.late_invocation_observed_at) is None
            or assessment.assessed_at
            < max(
                t
                for t in (
                    self.claimed_at,
                    self.dispatched_at,
                    self.late_invocation_observed_at,
                )
                if t is not None
            )
            or (
                self.settled_at is not None and self.settled_at < assessment.assessed_at
            )
        ):
            raise ValueError("Model budget assessment differs from its bound stage.")
        if self.state == "no_evidence" and (
            self.stage not in {"news_research", "news_review"}
            or self.execution is not None
            or self.claimed_at is not None
            or self.dispatched_at is not None
            or self.settled_at is not None
            or self.actual_units is not None
            or self.abandonment is not None
        ):
            raise ValueError("Missing evidence cannot erase an attempted model call.")
        if (self.state == "native_language") != (self.native_language is not None):
            raise ValueError("Native language evidence is incomplete.")
        if self.native_language is not None and (
            self.stage != "language"
            or self.execution is not None
            or self.claimed_at is not None
            or self.dispatched_at is not None
            or self.settled_at is not None
            or self.actual_units is not None
            or self.abandonment is not None
        ):
            raise ValueError("Native language cannot assert a model charge.")
        if self.abandonment is not None:
            if (
                self.state != "cancelled"
                or self.execution is None
                or self.abandonment.kind != self.execution.kind
                or self.abandonment.binding != self.execution.request
                or self.claimed_at is None
                or self.abandonment.registered_at > self.claimed_at
                or self.abandonment.abandoned_at < self.claimed_at
                or self.abandonment.released_units < self.reserved_units
            ):
                raise ValueError("No-invocation evidence differs from the claim.")
        elif self.state == "cancelled" and self.execution is not None:
            raise ValueError("A registered request needs no-invocation evidence.")
        if self.cost_policy is not None:
            cost_stage: CostStage = (
                "translation"
                if self.stage == "language"
                else "extraction"
                if self.stage in {"extraction", "strategic_synthesis", "news_research"}
                else "synthesis"
            )
            if self.reserved_units != self.cost_policy.reserve(cost_stage):
                raise ValueError("Stage reservation differs from its frozen policy.")
        invoked = self.state in {"dispatched", "settled", "uncertain"}
        if invoked != (
            self.dispatched_at is not None
            or self.late_invocation_observed_at is not None
        ):
            raise ValueError("Invocation evidence and charge state differ.")
        if self.late_invocation_observed_at is not None:
            require_utc(self.late_invocation_observed_at)
            if (
                self.execution is None
                or self.dispatched_at is not None
                or self.state not in {"uncertain", "settled"}
            ):
                raise ValueError("Late evidence cannot invent a dispatch timestamp.")
        if (self.execution is not None) != (self.claimed_at is not None):
            raise ValueError("Execution claim evidence is incomplete.")
        if self.execution is not None and (
            self.state == "planned" or self.execution.stage != self.stage
        ):
            raise ValueError("Execution binding and product stage differ.")
        if self.state in {"claimed", "unconfirmed"} and self.execution is None:
            raise ValueError("An unconfirmed request requires a durable claim.")
        if self.claimed_at is not None:
            require_utc(self.claimed_at)
        if self.dispatched_at is not None:
            require_utc(self.dispatched_at)
            if self.claimed_at is not None and self.dispatched_at < self.claimed_at:
                raise ValueError("Invocation predates its claim.")
        settled = self.state == "settled"
        if settled != (self.actual_units is not None) or settled != (
            self.settled_at is not None
        ):
            raise ValueError("Settlement evidence is incomplete.")
        if self.settled_at is not None:
            require_utc(self.settled_at)
            observed = self.dispatched_at or self.late_invocation_observed_at
            if observed is None or self.settled_at < observed:
                raise ValueError("Settlement predates invocation evidence.")
        if self.actual_units is not None and self.actual_units > self.reserved_units:
            raise ValueError("Charge exceeds its proven reservation.")
        if self.reconciled_at is not None:
            require_utc(self.reconciled_at)
            if not settled or self.reconciled_at != self.settled_at:
                raise ValueError("Late reconciliation receipt is inconsistent.")
        return self

    @property
    def held_units(self) -> int:
        return (
            self.reserved_units
            if self.budget_assessment is None
            and self.state
            in {"planned", "claimed", "dispatched", "uncertain", "unconfirmed"}
            else 0
        )

    @property
    def spent_units(self) -> int:
        return self.actual_units if self.actual_units is not None else 0

    def changed(self, **values: object) -> Self:
        return self.model_validate({**self.model_dump(), **values})


class VerifiedProductResult(StrictRecord):
    """Internal receipt after saved-content validation and owned re-read.

    Never deserialize this type from a browser request. The publication adapter
    must bind it to the saved original and every stage required by the attempt.
    """

    owner_user_id: UUID
    attempt_id: UUID
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    verified_at: datetime

    @model_validator(mode="after")
    def check_result(self) -> Self:
        require_utc(self.verified_at)
        if not self.owner_user_id.int or not self.attempt_id.int:
            raise ValueError("Saved result binding is invalid.")
        return self


class ProductAttempt(StrictRecord):
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_version: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]{0,63}$")
    kind: ProductLedgerKind
    window: DailyWindow
    created_at: datetime
    stages: tuple[StageCharge, ...] = Field(min_length=1, max_length=7)
    execution_budget: CompetitionProductBudget | AutomaticProductBudget | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    source_charges: tuple[ProductSourceCharge, ...] = Field(
        default=(), max_length=2, exclude_if=lambda value: not value
    )
    closed_at: datetime | None = None
    news_absence: VerifiedEventAbsence | VerifiedNewsAbsence | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    original: SavedProductOriginal | None = None
    evidence_refusal: ProductEvidenceRefusal | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    review_output_limit_sha256: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$", exclude_if=lambda v: v is None
    )
    result: VerifiedProductResult | None = None

    def _check_interrupted_review(self) -> None:
        if self.review_output_limit_sha256 is None:
            return
        if (
            self.kind != "report"
            or not isinstance(self.execution_budget, AutomaticProductBudget)
            or self.execution_budget.version != "automatic-product-v6"
            or self.original is None
            or self.result is not None
            or self.news_absence is not None
            or self.stages[-1].stage != "language"
            or not all(source.resolved for source in self.source_charges)
            or any(
                stage.state != "settled" or stage.execution is None
                for stage in self.stages[:4]
            )
            or any(
                stage.state != ("planned" if self.closed_at is None else "cancelled")
                or stage.execution is not None
                or stage.actual_units is not None
                for stage in self.stages[4:6]
            )
        ):
            raise ValueError("Interrupted review differs from the bound report stages.")

    @model_validator(mode="after")
    def check_attempt(self) -> Self:
        require_utc(self.created_at)
        if (
            not self.owner_user_id.int
            or not self.attempt_id.int
            or not self.window.starts_at <= self.created_at < self.window.resets_at
        ):
            raise ValueError("Attempt binding is invalid.")
        names = tuple(item.stage for item in self.stages)
        allowed: tuple[tuple[ProductStage, ...], ...]
        if self.kind == "report":
            allowed = (
                ("extraction", "synthesis"),
                ("extraction", "synthesis", "language"),
                ("extraction", "synthesis", "strategic_synthesis", "strategic_review"),
                (
                    "extraction",
                    "synthesis",
                    "strategic_synthesis",
                    "strategic_review",
                    "language",
                ),
            )
        elif self.kind == "event_review":
            allowed = (("news_review",),)
            if self.original is not None or self.result is not None:
                raise ValueError("A supplemental review cannot generate a report.")
        elif self.kind == "strategy":
            allowed = (("strategic_synthesis", "strategic_review"),)
        else:
            allowed = (("language",),)
        has_news_budget = isinstance(
            self.execution_budget, AutomaticProductBudget
        ) and self.execution_budget.version in {
            "automatic-product-v2",
            "automatic-product-v4",
            "automatic-product-v5",
            "automatic-product-v6",
        }
        if has_news_budget:
            if self.kind != "report":
                raise ValueError("News belongs to the existing report request.")
            news_names: tuple[ProductStage, ...] = (
                "extraction",
                "synthesis",
                "news_research",
                "news_review",
                "strategic_synthesis",
                "strategic_review",
            )
            allowed = (news_names, (*news_names, "language"))
        if (
            names not in allowed
            or (
                sum(s.reserved_units for s in self.stages)
                + sum(s.reservation.reserved_units for s in self.source_charges)
            )
            > MAX_MONEY
        ):
            raise ValueError("Attempt stage inventory is invalid.")
        expected_sources = (
            self.execution_budget.source_reservations
            if isinstance(self.execution_budget, AutomaticProductBudget)
            else ()
        )
        if tuple(s.reservation for s in self.source_charges) != expected_sources:
            raise ValueError("Source charges differ from the frozen product budget.")
        operations_seen: set[UUID] = set()
        for source in self.source_charges:
            receipt = source.receipt
            if source.cancelled_at is not None and (
                self.closed_at is None
                or not self.created_at <= source.cancelled_at <= self.closed_at
            ):
                raise ValueError("Unused source cancellation needs fenced closure.")
            if self.closed_at is not None and receipt is None:
                if source.cancelled_at is None:
                    raise ValueError("Closed product retains unregistered source work.")
            if receipt is not None:
                if (
                    receipt.operation_id in operations_seen
                    or not self.created_at <= receipt.created_at < self.expires_at
                    or (
                        receipt.dispatched_at is not None
                        and receipt.dispatched_at >= self.expires_at
                    )
                    or (
                        self.closed_at is not None
                        and (
                            receipt.created_at > self.closed_at
                            or (
                                receipt.dispatched_at is not None
                                and receipt.dispatched_at > self.closed_at
                            )
                        )
                    )
                ):
                    raise ValueError("Source receipt differs from the product window.")
                operations_seen.add(receipt.operation_id)
        if self.execution_budget is not None and (
            self.kind not in {"report", "strategy"}
            or "strategic_synthesis" not in names
            or "strategic_review" not in names
            or (
                isinstance(self.execution_budget, AutomaticProductBudget)
                and self.kind != "report"
            )
        ):
            raise ValueError(
                "Execution budget requires its original strategic product stages."
            )
        if self.closed_at is not None:
            require_utc(self.closed_at)
            if self.closed_at < self.created_at:
                raise ValueError("Attempt closure predates creation.")
        if self.original is not None and (
            self.original.bound_at < self.created_at
            or self.original.bound_at >= self.expires_at
            or (self.closed_at is not None and self.original.bound_at > self.closed_at)
            or (
                self.kind == "report"
                and any(
                    s.state != "settled"
                    or s.settled_at is None
                    or s.settled_at > self.original.bound_at
                    for s in self.stages[:2]
                )
            )
        ):
            raise ValueError("Saved original binding lacks completed root stages.")
        skipped = tuple(s.stage for s in self.stages if s.state == "no_evidence")
        absence = self.news_absence
        if bool(skipped) != (absence is not None):
            raise ValueError(
                "Unused news stages require their verified source receipt."
            )
        if absence is not None and (
            skipped != ("news_research", "news_review")
            or not has_news_budget
            or not isinstance(self.execution_budget, AutomaticProductBudget)
            or absence.execution_sha256 != self.execution_budget.plan_sha256
            or (self.execution_budget.version == "automatic-product-v6")
            != isinstance(absence, VerifiedEventAbsence)
            or absence.owner_user_id != self.owner_user_id
            or absence.attempt_id != self.attempt_id
            or absence.request_sha256 != self.request_sha256
            or absence.original != self.original
            or not self.created_at <= absence.verified_at < self.expires_at
            or (self.closed_at is not None and absence.verified_at > self.closed_at)
        ):
            raise ValueError("News absence does not match this complete product plan.")
        self._check_interrupted_review()
        latest = self.created_at
        predecessor_settled = True
        operations: dict[ExecutionKind, UUID] = {}
        for item in self.stages:
            if item.execution is not None:
                kind = item.execution.kind
                operation = item.execution.request.operation_id
                if operations.setdefault(kind, operation) != operation:
                    raise ValueError("One product cannot substitute a stage operation.")
            began = item.claimed_at or item.dispatched_at
            if began is not None:
                if not predecessor_settled or began < latest:
                    raise ValueError("Stages were not dispatched in their bound order.")
                latest = item.settled_at or item.dispatched_at or began
                if self.closed_at is not None and began > self.closed_at:
                    raise ValueError("Stage claim occurred after closure.")
            if item.native_language is not None:
                native = item.native_language
                if (
                    not predecessor_settled
                    or self.original != native.original
                    or native.verified_at < latest
                    or (
                        self.closed_at is not None
                        and native.verified_at > self.closed_at
                    )
                ):
                    raise ValueError("Language evidence differs from this product.")
                latest = native.verified_at
            if item.state == "no_evidence":
                if (
                    absence is None
                    or not predecessor_settled
                    or absence.verified_at < latest
                ):
                    raise ValueError(
                        "News omission predates its completed predecessors."
                    )
                latest = absence.verified_at
            omitted_strategy = self.review_output_limit_sha256 is not None and (
                item.stage in {"strategic_synthesis", "strategic_review"}
            )
            predecessor_settled = predecessor_settled and (
                item.state in {"settled", "native_language", "no_evidence"}
                or omitted_strategy
            )
            if self.closed_at is not None and item.state in {
                "planned",
                "claimed",
                "dispatched",
            }:
                raise ValueError("Closed attempt retains executable work.")
            if self.closed_at is None and item.state in {
                "uncertain",
                "unconfirmed",
                "cancelled",
            }:
                raise ValueError("Failed work requires a fenced closed attempt.")
            if item.abandonment is not None and (
                self.closed_at is None or item.abandonment.abandoned_at > self.closed_at
            ):
                raise ValueError("Abandonment requires a closed attempt.")
            if item.budget_assessment is not None and (
                self.closed_at is None
                or item.budget_assessment.assessed_at < self.closed_at
            ):
                raise ValueError("A budget assessment requires a closed product.")
            if item.late_invocation_observed_at is not None and (
                self.closed_at is None
                or item.late_invocation_observed_at < self.closed_at
                or self.result is not None
            ):
                raise ValueError("Late invocation cannot reopen publication.")
            if item.reconciled_at is not None:
                if (
                    self.closed_at is None
                    or item.reconciled_at < self.closed_at
                    or self.result is not None
                ):
                    raise ValueError("Reconciliation cannot reopen publication.")
            elif (
                self.closed_at is not None
                and item.settled_at is not None
                and item.settled_at > self.closed_at
            ):
                raise ValueError("Ordinary settlement occurred after closure.")
            if (
                item.dispatched_at is not None
                and self.closed_at is not None
                and item.dispatched_at > self.closed_at
            ):
                raise ValueError("Dispatch occurred after closure.")
        if self.result is not None:
            if (
                self.result.owner_user_id != self.owner_user_id
                or self.result.attempt_id != self.attempt_id
                or self.closed_at is None
                or self.result.verified_at > self.closed_at
                or self.result.verified_at < latest
                or self.original is None
                or self.result.report_id != self.original.report_id
                or self.result.content_sha256 != self.original.content_sha256
                or self.result.verified_at < self.original.bound_at
                or not all(source.resolved for source in self.source_charges)
                or any(
                    source.receipt is not None
                    and source.receipt.completed_at is not None
                    and source.receipt.completed_at > self.result.verified_at
                    for source in self.source_charges
                )
                or any(
                    source.receipt is not None
                    and source.receipt.money is not None
                    and source.receipt.budget_assessment is None
                    and source.receipt.money.verified_at > self.result.verified_at
                    for source in self.source_charges
                )
                or any(
                    source.receipt is not None
                    and source.receipt.budget_assessment is not None
                    and source.receipt.budget_assessment.assessed_at
                    > self.result.verified_at
                    for source in self.source_charges
                )
                or not all(
                    s.state in {"settled", "native_language", "no_evidence"}
                    for s in self.stages
                )
            ):
                raise ValueError("Successful result lacks complete bound stages.")
        refusal = self.evidence_refusal
        if refusal is not None and (
            self.kind != "report"
            or self.original is not None
            or self.result is not None
            or refusal.observed_at < self.created_at
            or (self.closed_at is not None and refusal.observed_at > self.closed_at)
        ):
            raise ValueError("Evidence refusal differs from this unsaved product.")
        return self

    def record_evidence_refusal(
        self, refusal: ProductEvidenceRefusal, now: datetime
    ) -> Self:
        self.require_live(now)
        if self.evidence_refusal == refusal:
            return self
        if (
            self.evidence_refusal is not None
            or self.closed_at is not None
            or refusal.observed_at > now
            or any(
                stage.state not in {"planned", "claimed"}
                or stage.dispatched_at is not None
                or stage.late_invocation_observed_at is not None
                for stage in self.stages
            )
        ):
            raise ValueError("Evidence refusal requires untouched model work.")
        return self._changed(evidence_refusal=refusal)

    @property
    def expires_at(self) -> datetime:
        lease = (
            PRODUCT_LEASE
            if self.execution_budget is None or self.kind == "event_review"
            else timedelta(seconds=self.execution_budget.lease_seconds(self.kind))
        )
        return self.created_at + lease

    def require_live(self, now: datetime) -> None:
        require_utc(now)
        if now < self.created_at or now >= self.expires_at:
            raise ValueError("Product execution lease has ended.")

    @property
    def dispatched(self) -> bool:
        return any(
            item.dispatched_at is not None
            or item.late_invocation_observed_at is not None
            for item in self.stages
        ) or any(source.dispatched for source in self.source_charges)

    @property
    def successful_report(self) -> bool:
        return self.kind == "report" and self.result is not None

    @property
    def reserved_report(self) -> bool:
        return self.kind == "report" and self.closed_at is None

    @property
    def reserved_attempt(self) -> bool:
        return not self.dispatched and self.closed_at is None

    @property
    def held_units(self) -> int:
        return sum(item.held_units for item in self.stages) + sum(
            source.held_units for source in self.source_charges
        )

    @property
    def spent_units(self) -> int:
        return sum(item.spent_units for item in self.stages) + sum(
            source.spent_units for source in self.source_charges
        )

    @property
    def assessed_units(self) -> int:
        return sum(
            stage.budget_assessment.units
            for stage in self.stages
            if stage.budget_assessment is not None and stage.actual_units is None
        ) + sum(source.assessed_units for source in self.source_charges)

    def _index(self, stage: ProductStage) -> int:
        for index, item in enumerate(self.stages):
            if item.stage == stage:
                return index
        raise ValueError("Stage is not part of this attempt.")

    def _changed(self, **values: object) -> Self:
        return self.model_validate({**self.model_dump(), **values})

    def _stage_changed(self, index: int, item: StageCharge) -> Self:
        stages = tuple(item if i == index else s for i, s in enumerate(self.stages))
        return self._changed(stages=stages)

    def bind_original(self, report_id: str, content_sha256: str, now: datetime) -> Self:
        if self.original is not None:
            if (
                self.original.report_id != report_id
                or self.original.content_sha256 != content_sha256
            ):
                raise ValueError("Saved original cannot be replaced.")
            return self
        self.require_live(now)
        if self.closed_at is not None:
            raise ValueError("Closed product cannot bind a saved original.")
        return self._changed(
            original=SavedProductOriginal(
                report_id=report_id, content_sha256=content_sha256, bound_at=now
            )
        )

    def accept_original_language(self, evidence: VerifiedOriginalLanguage) -> Self:
        self.require_live(evidence.verified_at)
        index = self._index("language")
        item = self.stages[index]
        if self.closed_at is not None:
            raise ValueError("Closed product cannot accept new language evidence.")
        if item.native_language == evidence:
            return self
        if item.state != "planned":
            raise ValueError("Language already has execution or other evidence.")
        return self._stage_changed(
            index, item.changed(state="native_language", native_language=evidence)
        )

    def accept_news_absence(self, evidence: VerifiedNewsAbsence) -> Self:
        """Release only both untouched news reservations after journal verification."""
        self.require_live(evidence.verified_at)
        if self.news_absence == evidence:
            return self
        news_stages: tuple[ProductStage, ProductStage] = (
            "news_research",
            "news_review",
        )
        if self.closed_at is not None or any(
            self.stages[self._index(name)].state != "planned" for name in news_stages
        ):
            raise ValueError("Attempted or closed news stages cannot be omitted.")
        return self._changed(
            news_absence=evidence,
            stages=tuple(
                stage.changed(state="no_evidence")
                if stage.stage in {"news_research", "news_review"}
                else stage
                for stage in self.stages
            ),
        )

    def dispatch(self, stage: ProductStage, now: datetime) -> Self:
        self.require_live(now)
        if self.evidence_refusal is not None:
            raise ValueError("Evidence refusal cannot authorize model dispatch.")
        index = self._index(stage)
        item = self.stages[index]
        if item.state == "dispatched" and self.closed_at is None:
            return self
        if self.closed_at is not None or item.state != "planned":
            raise ValueError("This stage cannot be dispatched.")
        return self._stage_changed(
            index, item.changed(state="dispatched", dispatched_at=now)
        )

    def claim_bound(self, execution: ProductExecutionBinding, now: datetime) -> Self:
        """One-time registration before transport; not a paid attempt receipt."""
        self.require_live(now)
        if self.evidence_refusal is not None:
            raise ValueError("Evidence refusal cannot authorize a model claim.")
        index = self._index(execution.stage)
        item = self.stages[index]
        if self.closed_at is not None or item.state != "planned":
            raise ValueError("A fresh model request claim is required.")
        return self._stage_changed(
            index,
            item.changed(state="claimed", claimed_at=now, execution=execution),
        )

    def confirm_invocation(
        self, execution: ProductExecutionBinding, now: datetime
    ) -> Self:
        """Record observed transport invocation, never grant a new POST.

        The transport calls this only after create returned or raised. A bound
        provider observation or verified settlement can independently establish
        the same fact if that receipt failed. A lost worker's claim alone cannot.
        """
        require_utc(now)
        index = self._index(execution.stage)
        item = self.stages[index]
        if item.execution != execution:
            raise ValueError("Invocation does not match its model claim.")
        if self.closed_at is not None:
            if now < self.closed_at:
                raise ValueError("Late evidence predates closure.")
            if item.state in {"uncertain", "settled"}:
                return self
            if item.state != "unconfirmed":
                raise ValueError("Closed stage cannot accept invocation evidence.")
            return self._stage_changed(
                index,
                item.changed(state="uncertain", late_invocation_observed_at=now),
            )
        if item.state in {"dispatched", "settled"}:
            return self
        if item.state != "claimed":
            raise ValueError("Invocation requires a registered request.")
        return self._stage_changed(
            index, item.changed(state="dispatched", dispatched_at=now)
        )

    def abandon_before_invocation(
        self, receipt: ModelRequestAbandonment, now: datetime
    ) -> Self:
        """Close only a proven uncalled claim; no settlement or remote assertion.

        The repository must atomically release/fence the bound fee operation
        with this transition. A missing observation or worker is insufficient.
        """
        require_utc(now)
        execution = ProductExecutionBinding(kind=receipt.kind, request=receipt.binding)
        index = self._index(execution.stage)
        selected = self.stages[index]
        if self.closed_at is not None:
            if selected.abandonment != receipt:
                raise ValueError("Abandonment conflicts with the closed attempt.")
            return self
        if selected.state != "claimed" or selected.execution != execution:
            raise ValueError("Abandonment requires the exact uncalled claim.")
        stages = tuple(
            item.changed(state="cancelled", abandonment=receipt)
            if i == index
            else item.changed(state="cancelled")
            if item.state == "planned"
            else item
            for i, item in enumerate(self.stages)
        )
        return self._changed(
            stages=stages,
            closed_at=now,
            source_charges=tuple(s.cancel_unused(now) for s in self.source_charges),
        )

    def settle_bound(
        self,
        kind: ExecutionKind,
        operation_id: UUID,
        stage: CostStage,
        units: int,
        now: datetime,
    ) -> Self:
        selected = product_stage(kind, stage)
        item = self.stages[self._index(selected)]
        if (
            item.execution is None
            or item.execution.kind != kind
            or item.execution.request.operation_id != operation_id
            or item.execution.request.stage != stage
        ):
            raise ValueError("Settlement does not match the registered model request.")
        confirmed = self.confirm_invocation(item.execution, now)
        return confirmed.settle(selected, units, now)

    def settle(self, stage: ProductStage, units: int, now: datetime) -> Self:
        """Consume verified usage while preserving the registered request."""
        require_utc(now)
        index = self._index(stage)
        item = self.stages[index]
        if type(units) is not int:
            raise ValueError("Settlement must use integer monetary units.")
        if item.state == "settled":
            if item.actual_units != units:
                raise ValueError("An immutable settlement cannot be replaced.")
            return self
        if self.closed_at is not None or item.state != "dispatched":
            raise ValueError("Stage is not eligible for ordinary settlement.")
        return self._stage_changed(
            index, item.changed(state="settled", actual_units=units, settled_at=now)
        )

    def reconcile(self, stage: ProductStage, units: int, now: datetime) -> Self:
        """An independently verified late charge never reopens failed execution."""
        require_utc(now)
        index = self._index(stage)
        item = self.stages[index]
        if type(units) is not int:
            raise ValueError("Settlement must use integer monetary units.")
        if item.state == "settled":
            if item.actual_units != units:
                raise ValueError("An immutable settlement cannot be replaced.")
            return self
        if self.closed_at is None or item.state != "uncertain" or now < self.closed_at:
            raise ValueError("Attempt is not eligible for late reconciliation.")
        return self._stage_changed(
            index,
            item.changed(
                state="settled",
                actual_units=units,
                settled_at=now,
                reconciled_at=now,
            ),
        )

    def fail_after_fencing(self, now: datetime) -> Self:
        """Repository must fence all old workers before releasing product slots."""
        require_utc(now)
        if self.closed_at is not None:
            if self.result is not None:
                raise ValueError("Successful publication cannot become a failure.")
            return self
        stages = tuple(
            item.changed(state="cancelled")
            if item.state == "planned"
            else item.changed(state="unconfirmed")
            if item.state == "claimed"
            else item.changed(state="uncertain")
            if item.state == "dispatched"
            else item
            for item in self.stages
        )
        return self._changed(
            stages=stages,
            closed_at=now,
            source_charges=tuple(s.cancel_unused(now) for s in self.source_charges),
        )

    def expire_after_fencing(self, now: datetime) -> Self:
        """A maintenance transaction must first prove all bound workers fenced."""
        require_utc(now)
        if now < self.expires_at:
            raise ValueError("Product execution lease has not ended.")
        return self.fail_after_fencing(now)

    def complete(self, result: VerifiedProductResult, now: datetime) -> Self:
        require_utc(now)
        if self.closed_at is not None:
            if self.result != result:
                raise ValueError("Attempt completion conflicts with its receipt.")
            return self
        self.require_live(now)
        # Verified saved content can finish without an eligible optional source.
        # Only never-registered work is released; SQL rechecks journal custody
        # under the existing completion locks before committing this transition.
        return self._changed(
            result=result,
            closed_at=now,
            source_charges=tuple(s.cancel_unused(now) for s in self.source_charges),
        )


class DailyUsage(StrictRecord):
    owner_user_id: UUID
    window: DailyWindow
    successful_reports: int = Field(ge=0)
    reserved_reports: int = Field(ge=0)
    paid_attempts: int = Field(ge=0)
    reserved_attempts: int = Field(ge=0)
    spent_units: int = Field(ge=0)
    held_units: int = Field(ge=0)
    assessed_units: int = Field(default=0, ge=0, exclude_if=lambda value: value == 0)

    @classmethod
    def from_attempts(
        cls, owner: UUID, window: DailyWindow, attempts: Iterable[ProductAttempt]
    ) -> Self:
        if type(owner) is not UUID or not owner.int:
            raise ValueError("Daily usage owner is invalid.")
        selected: list[ProductAttempt] = []
        seen: set[UUID] = set()
        for attempt in attempts:
            if attempt.owner_user_id != owner or attempt.attempt_id in seen:
                raise ValueError("Daily usage contains foreign or duplicate attempts.")
            seen.add(attempt.attempt_id)
            if attempt.window == window:
                selected.append(attempt)
        return cls(
            owner_user_id=owner,
            window=window,
            successful_reports=sum(a.successful_report for a in selected),
            reserved_reports=sum(a.reserved_report for a in selected),
            paid_attempts=sum(a.dispatched for a in selected),
            reserved_attempts=sum(a.reserved_attempt for a in selected),
            spent_units=sum(a.spent_units for a in selected),
            held_units=sum(a.held_units for a in selected),
            assessed_units=sum(a.assessed_units for a in selected),
        )

    def refusal(
        self,
        account: AccountProductPolicy,
        limits: DailyProductLimits,
        attempt: ProductAttempt,
    ) -> ProductRefusal | None:
        """Personal product decision only; caller still requires global permits."""
        if (
            account.owner_user_id != self.owner_user_id
            or attempt.owner_user_id != self.owner_user_id
            or attempt.window != self.window
            or attempt.policy_version != limits.version
            or attempt.closed_at is not None
            or any(item.state != "planned" for item in attempt.stages)
            or any(
                source.receipt is not None or source.cancelled_at is not None
                for source in attempt.source_charges
            )
        ):
            raise ValueError("Admission does not match its locked daily snapshot.")
        reports = self.successful_reports + self.reserved_reports
        attempts = self.paid_attempts + self.reserved_attempts
        risk = (
            self.spent_units
            + self.assessed_units
            + self.held_units
            + attempt.held_units
        )
        if attempt.kind == "report" and not account.allows(
            GENERATION_COUNT, reports < limits.successful_reports
        ):
            return "daily_reports"
        if not account.allows(PRODUCT_USAGE, attempts < limits.paid_attempts):
            return "daily_attempts"
        if not account.allows(PRODUCT_USAGE, risk <= limits.risk_units):
            return "daily_risk"
        return None
