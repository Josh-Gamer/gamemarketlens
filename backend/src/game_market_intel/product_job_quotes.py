"""Admission quotes and pending personal holds, never dispatch authority.

The queue repository must count holds atomically with admission, and exchange
a hold for a daily attempt in the same transaction before external execution.
Global model risk, report-storage occupancy and live permissions remain separate.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.daily_product_source import ProductSourceReservation
from game_market_intel.daily_product_usage import (
    PRODUCT_LEASE,
    DailyUsage,
    DailyWindow,
    ProductAttempt,
    ProductKind,
    StageCharge,
    require_utc,
)
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_jobs import (
    JobRecord,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.competition_product_budget import (
    CompetitionProductBudget,
)
from game_market_intel.research_reports.cost_policy import (
    MAX_MONEY,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint


class ProductJobQuote(JobRecord):
    # Historical quotes keep their exact JSON. V2 adds C, V3 commercial phases,
    # and V4 explicit web holds. None reinterprets an old quote or deadline.
    version: (
        Literal["product-job-quote-v2", "product-job-quote-v3", "product-job-quote-v4"]
        | None
    ) = Field(default=None, exclude_if=lambda value: value is None)
    phase_inventory: ProductJobPhaseInventory | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    source_reservations: tuple[ProductSourceReservation, ...] = Field(
        default=(), max_length=2, exclude_if=lambda value: not value
    )
    owner_user_id: UUID = Field(repr=False)
    request_id: UUID
    request_sha256: Hash = Field(repr=False)
    quoted_at: datetime
    kind: ProductKind
    stages: tuple[StageCharge, ...] = Field(min_length=1, max_length=7, repr=False)
    execution_seconds: int = Field(ge=1, le=14_400)
    policy_revision: int | None = Field(default=None, ge=1, le=2_147_483_647)
    policy_sha256: Hash | None = Field(default=None, repr=False)
    selected_object_sha256: Hash | None = Field(default=None, repr=False)
    collection_budget: CompetitionProductBudget | None = None

    @model_validator(mode="after")
    def frozen_plan(self) -> Self:
        ProductExecutionContext(
            self.owner_user_id, self.request_id, self.request_sha256
        )
        require_utc(self.quoted_at)
        names = tuple(stage.stage for stage in self.stages)
        sources = tuple(row.source for row in self.source_reservations)
        if (self.version == "product-job-quote-v4") != bool(sources) or (
            sources and sources != ("official_web_search", "official_web_extract")
        ):
            raise ValueError("Web quote requires both exact source reservations.")
        if (self.version is None) != (self.phase_inventory is None):
            raise ValueError("C quote requires its explicit phase inventory version.")
        if self.phase_inventory is not None:
            expected_inventory = (
                "product-phase-inventory-v3"
                if self.version == "product-job-quote-v4"
                else "product-phase-inventory-v2"
                if self.version == "product-job-quote-v3"
                else "product-phase-inventory-v1"
            )
            phase_names = tuple(row.phase for row in self.phase_inventory.phases)
            if (
                self.phase_inventory.version != expected_inventory
                or self.kind != "report"
                or "news_research" not in names
                or ("language" in names) != ("translation" in phase_names)
                or self.execution_seconds != self.phase_inventory.execution_seconds
            ):
                raise ValueError("C quote phases differ from the priced product.")
        if self.risk_units > MAX_MONEY:
            raise ValueError("Queue quote risk exceeds the accounting bound.")
        if any(
            stage.state != "planned" or stage.cost_policy is None
            for stage in self.stages
        ):
            raise ValueError("Queue quotes require unused, priced stages.")
        if self.kind == "report":
            expected = (
                "extraction",
                "synthesis",
                "strategic_synthesis",
                "strategic_review",
            )
            with_news = (
                "extraction",
                "synthesis",
                "news_research",
                "news_review",
                "strategic_synthesis",
                "strategic_review",
            )
            if (
                names
                not in (
                    expected,
                    (*expected, "language"),
                    with_news,
                    (*with_news, "language"),
                )
                or self.policy_revision is None
                or self.policy_sha256 is None
                or self.selected_object_sha256 is None
            ):
                raise ValueError("Research quote lacks its uniform policy binding.")
        elif (
            names
            != (
                ("language",)
                if self.kind == "translation"
                else ("strategic_synthesis", "strategic_review")
            )
            or self.policy_revision is not None
            or self.policy_sha256 is not None
            or self.selected_object_sha256 is not None
        ):
            raise ValueError("Saved-report quote stage binding differs.")
        if self.collection_budget is not None:
            if self.kind != "strategy" or self.execution_seconds != (
                self.collection_budget.lease_seconds("strategy")
            ):
                raise ValueError("Queue collection budget differs from its execution.")
        elif self.kind != "report" and self.execution_seconds != int(
            PRODUCT_LEASE.total_seconds()
        ):
            raise ValueError("Queue extension has an unbound execution deadline.")
        return self

    @classmethod
    def automatic(cls, candidate: AutomaticResearchPlan) -> Self:
        """Candidate time is for quoting only; do not persist it as an issued plan."""
        phases = (
            ProductJobPhaseInventory.automatic(candidate)
            if candidate.version
            in {
                "automatic-research-plan-v5",
                "automatic-research-plan-v6",
                "automatic-research-plan-v7",
            }
            else None
        )
        return cls(
            version=(
                "product-job-quote-v4"
                if candidate.version == "automatic-research-plan-v7"
                else "product-job-quote-v3"
                if candidate.version == "automatic-research-plan-v6"
                else "product-job-quote-v2"
                if phases is not None
                else None
            ),
            phase_inventory=phases,
            source_reservations=candidate.budget.source_reservations,
            owner_user_id=candidate.owner_user_id,
            request_id=candidate.attempt_id,
            request_sha256=candidate.request_sha256,
            quoted_at=candidate.created_at,
            kind="report",
            stages=candidate.stages,
            execution_seconds=candidate.budget.lease_seconds("report"),
            policy_revision=candidate.policy.revision,
            policy_sha256=fingerprint(candidate.policy.model_dump(mode="json")),
            selected_object_sha256=candidate.selected_object_sha256,
        )

    @classmethod
    def extension(cls, candidate: ProductAttempt) -> Self:
        """Use an unpersisted candidate prepared by existing extension validation."""
        if (
            candidate.kind == "report"
            or candidate.kind == "event_review"
            or candidate.closed_at is not None
        ):
            raise ValueError("Extension quote requires an unused child candidate.")
        return cls(
            owner_user_id=candidate.owner_user_id,
            request_id=candidate.attempt_id,
            request_sha256=candidate.request_sha256,
            quoted_at=candidate.created_at,
            kind=candidate.kind,
            stages=candidate.stages,
            collection_budget=(
                candidate.execution_budget
                if isinstance(candidate.execution_budget, CompetitionProductBudget)
                else None
            ),
            execution_seconds=(
                candidate.execution_budget.lease_seconds(candidate.kind)
                if candidate.execution_budget is not None
                else int(PRODUCT_LEASE.total_seconds())
            ),
        )

    def require_command(self, stored: StoredProductCommand, now: datetime) -> None:
        """Pair the validated input with its quote before durable acceptance."""
        stored.require_identity_current(now)
        command = stored.command
        if command.kind != self.kind:
            raise ValueError("Queue input and quote have different product kinds.")
        if isinstance(command, ReportJobCommand):
            if self.selected_object_sha256 != fingerprint(
                command.identity.scope.research_object.model_dump(mode="json")
            ) or (self.stages[-1].stage == "language") != (
                command.report_language is not None
            ):
                raise ValueError("Queue subject or language differs from its quote.")

    def require_same_plan(self, candidate: ProductJobQuote) -> None:
        """Permit only a fresh execution clock, without enlarging the scope."""
        if candidate.quoted_at < self.quoted_at or (
            candidate.model_dump(exclude={"quoted_at"})
            != self.model_dump(exclude={"quoted_at"})
        ):
            raise ValueError("Current product plan differs from its admission quote.")

    @property
    def risk_units(self) -> int:
        return sum(stage.reserved_units for stage in self.stages) + sum(
            source.reserved_units for source in self.source_reservations
        )

    @property
    def sha256(self) -> str:
        return fingerprint(self.model_dump(mode="json"))

    def pending_hold(self) -> PendingProductHold:
        return PendingProductHold(
            owner_user_id=self.owner_user_id,
            request_id=self.request_id,
            window=DailyWindow.containing(self.quoted_at),
            kind=self.kind,
            risk_units=self.risk_units,
        )


class PendingProductHold(JobRecord):
    """An unconverted queue reservation, with zero dispatch and spend."""

    owner_user_id: UUID = Field(repr=False)
    request_id: UUID
    window: DailyWindow
    kind: ProductKind
    risk_units: int = Field(gt=0, le=MAX_MONEY)

    @model_validator(mode="after")
    def valid_owner(self) -> Self:
        if not self.owner_user_id.int or not self.request_id.int:
            raise ValueError("Queue reservation identity is invalid.")
        return self


def usage_with_pending(
    usage: DailyUsage, holds: Iterable[PendingProductHold]
) -> DailyUsage:
    """Reuse ordinary quota/exemption decisions against a locked combined view.

    A converted, cancelled or expired hold must no longer be in this query.
    Crossing UTC midnight does not carry an unused old-day quota into the new day:
    first dispatch must recheck and reserve the actual execution day's allowance.
    No elapsed time releases unknown model fees from the existing daily ledger.
    """
    seen: set[UUID] = set()
    reports, attempts, risk = 0, 0, 0
    for hold in holds:
        if hold.owner_user_id != usage.owner_user_id or hold.request_id in seen:
            raise ValueError("Queue reservations have foreign or duplicate ownership.")
        seen.add(hold.request_id)
        if hold.window == usage.window:
            reports += int(hold.kind == "report")
            attempts += 1
            risk += hold.risk_units
    return DailyUsage.model_validate(
        {
            **usage.model_dump(),
            "reserved_reports": usage.reserved_reports + reports,
            "reserved_attempts": usage.reserved_attempts + attempts,
            "held_units": usage.held_units + risk,
        }
    )
