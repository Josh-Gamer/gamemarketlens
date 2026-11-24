"""Private C checkpoint receipts; structure is not saved-proof or dispatch authority.

Restricted SQL must independently verify source/output custody, fee fencing and
current ownership before advancing or pausing. A caller-built completed prefix,
valid hash or journal settlement cannot replace that proof. This module has no
clock, session admission, transition factory or runtime integration.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.daily_product_usage import ProductAttempt, require_utc
from game_market_intel.product_job_phase import (
    ProductExecutionPhase,
    ProductJobPhaseInventory,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.product_jobs import JobRecord
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash


class ProductPhaseReference(JobRecord):
    """Bounded lookup metadata; SQL must still read the exact owned saved bytes."""

    kind: Literal[
        "original",
        "collection",
        "commercial_comparisons",
        "news",
        "news_absence",
        "news_output_limit",
        "strategy",
        "strategy_omitted",
        "translation",
    ]
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    content_sha256: Hash = Field(repr=False)
    operation_id: UUID | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def nonzero_operation(self) -> Self:
        if (self.operation_id is not None and not self.operation_id.int) or (
            self.kind
            in {"commercial_comparisons", "news_output_limit", "strategy_omitted"}
            and self.operation_id is None
        ):
            raise ValueError("Checkpoint reference operation is invalid.")
        return self


class CommercialTargetPhaseReference(JobRecord):
    """Pre-report manifest lookup; SQL must read its owned outcome or omission."""

    kind: Literal["commercial_target"]
    content_sha256: Hash = Field(repr=False)
    operation_id: UUID = Field(repr=False)

    @model_validator(mode="after")
    def nonzero_operation(self) -> Self:
        if not self.operation_id.int:
            raise ValueError("Checkpoint reference operation is invalid.")
        return self


class ProductPhaseClock(JobRecord):
    """A first-entry clock, never recalculated on reauthentication or reread."""

    phase: ProductExecutionPhase
    started_at: datetime
    deadline_at: datetime

    @model_validator(mode="after")
    def finite_interval(self) -> Self:
        require_utc(self.started_at)
        require_utc(self.deadline_at)
        if self.deadline_at <= self.started_at:
            raise ValueError("Checkpoint phase interval is invalid.")
        return self


class CompletedProductPhase(ProductPhaseClock):
    completed_at: datetime
    reference: ProductPhaseReference | CommercialTargetPhaseReference = Field(
        discriminator="kind"
    )

    @model_validator(mode="after")
    def saved_reference(self) -> Self:
        require_utc(self.completed_at)
        kinds = {
            "commercial_target": {"commercial_target"},
            "research": {"original"},
            "competition_collection": {"collection"},
            "commercial_comparisons": {"commercial_comparisons"},
            "news": {"news", "news_absence", "news_output_limit"},
            "strategy": {"strategy", "strategy_omitted"},
            "translation": {"translation"},
        }
        if (
            self.completed_at < self.started_at
            or (
                self.completed_at >= self.deadline_at
                and self.phase not in {"commercial_target", "commercial_comparisons"}
            )
            or self.reference.kind not in kinds[self.phase]
        ):
            raise ValueError("Checkpoint completion or reference kind differs.")
        return self


class ProductJobCheckpoint(JobRecord):
    """Versioned saved boundary, including entered versus not-yet-entered phase.

    No ``now`` is accepted: expired historical receipts remain inspectable. The
    execution owner must separately obtain current SQL authority before dispatch.
    """

    version: Literal[
        "product-job-checkpoint-v1",
        "product-job-checkpoint-v2",
        "product-job-checkpoint-v3",
    ] = "product-job-checkpoint-v1"
    owner_user_id: UUID = Field(repr=False)
    request_id: UUID
    request_sha256: Hash = Field(repr=False)
    quote_sha256: Hash = Field(repr=False)
    plan_sha256: Hash = Field(repr=False)
    execution_started_at: datetime
    execution_deadline: datetime
    inventory: ProductJobPhaseInventory
    completed: tuple[CompletedProductPhase, ...] = Field(max_length=7)
    current: ProductPhaseClock | None

    @model_validator(mode="after")
    def bounded_prefix(self) -> Self:
        ProductExecutionContext(
            self.owner_user_id, self.request_id, self.request_sha256
        )
        require_utc(self.execution_started_at)
        require_utc(self.execution_deadline)
        expected_inventory = {
            "product-job-checkpoint-v1": "product-phase-inventory-v1",
            "product-job-checkpoint-v2": "product-phase-inventory-v2",
            "product-job-checkpoint-v3": "product-phase-inventory-v3",
        }[self.version]
        if self.inventory.version != expected_inventory:
            raise ValueError("Checkpoint and inventory versions differ.")
        if self.execution_deadline != self.execution_started_at + timedelta(
            seconds=self.inventory.execution_seconds
        ):
            raise ValueError("Checkpoint total clock differs from its inventory.")
        interrupted = next(
            (r for r in self.completed if r.reference.kind == "news_output_limit"), None
        )
        strategy = next((r for r in self.completed if r.phase == "strategy"), None)
        if interrupted and (
            self.version != "product-job-checkpoint-v3"
            or self.inventory.phases[-1].phase != "translation"
        ):
            raise ValueError("Interrupted review lacks its selected language phase.")
        if strategy and (
            (strategy.reference.kind == "strategy_omitted") != bool(interrupted)
            or (
                interrupted
                and (
                    strategy.reference.operation_id
                    != interrupted.reference.operation_id
                    or strategy.reference.content_sha256
                    != interrupted.reference.content_sha256
                )
            )
        ):
            raise ValueError("Omitted strategy differs from the interrupted review.")
        rows = self.inventory.phases

        clocks: tuple[ProductPhaseClock, ...] = self.completed
        if self.current is not None:
            clocks += (self.current,)
        if len(clocks) > len(rows):
            raise ValueError("Checkpoint extends beyond the frozen phase inventory.")
        preceding = self.execution_started_at
        for index, clock in enumerate(clocks):
            timing = rows[index]
            remaining = sum(row.seconds for row in rows[index:])
            if (
                clock.phase != timing.phase
                or clock.started_at < preceding
                or (index == 0 and clock.started_at != self.execution_started_at)
                or clock.deadline_at
                != clock.started_at + timedelta(seconds=timing.seconds)
                or clock.started_at
                + timedelta(
                    seconds=remaining + self.inventory.protected_headroom_seconds
                )
                > self.execution_deadline
            ):
                raise ValueError("Checkpoint phase order, clock or headroom differs.")
            if index < len(self.completed):
                completion = self.completed[index]
                if completion.completed_at >= self.execution_deadline or (
                    completion.completed_at >= completion.deadline_at
                    and self.version
                    not in {"product-job-checkpoint-v2", "product-job-checkpoint-v3"}
                ):
                    raise ValueError("Checkpoint completion exceeds its product clock.")
                # Late source closure is structural metadata only; restricted
                # SQL must verify a v3 expiry seal before accepting this prefix.
                preceding = completion.completed_at
        return self

    @property
    def next_phase(self) -> ProductExecutionPhase | None:
        """Next incomplete phase; current=None means its clock has not begun."""
        if len(self.completed) == len(self.inventory.phases):
            return None
        return self.inventory.phases[len(self.completed)].phase

    def require_bound(
        self,
        context: ProductExecutionContext,
        quote: ProductJobQuote,
        plan: AutomaticResearchPlan,
        attempt: ProductAttempt,
    ) -> None:
        """Cross-check frozen records, not SQL custody or current execution rights."""
        quote.require_same_plan(ProductJobQuote.automatic(plan))
        expected = ProductJobPhaseInventory.automatic(plan)
        if (
            self.owner_user_id != context.owner_user_id
            or self.request_id != context.attempt_id
            or self.request_sha256 != context.request_sha256
            or (plan.owner_user_id, plan.attempt_id, plan.request_sha256)
            != (context.owner_user_id, context.attempt_id, context.request_sha256)
            or (attempt.owner_user_id, attempt.attempt_id, attempt.request_sha256)
            != (context.owner_user_id, context.attempt_id, context.request_sha256)
            or (self.version, quote.version)
            != {
                "automatic-research-plan-v7": (
                    "product-job-checkpoint-v3",
                    "product-job-quote-v4",
                ),
                "automatic-research-plan-v6": (
                    "product-job-checkpoint-v2",
                    "product-job-quote-v3",
                ),
            }.get(plan.version, ("product-job-checkpoint-v1", "product-job-quote-v2"))
            or self.quote_sha256 != quote.sha256
            or self.plan_sha256 != plan.sha256
            or self.inventory != expected
            or quote.phase_inventory != expected
            or self.execution_started_at != plan.created_at
            or self.execution_started_at != attempt.created_at
            or self.execution_deadline != plan.deadline_at
            or self.execution_deadline != attempt.expires_at
            or attempt.kind != "report"
            or attempt.execution_budget != plan.budget
            or tuple((s.stage, s.reserved_units, s.cost_policy) for s in attempt.stages)
            != tuple((s.stage, s.reserved_units, s.cost_policy) for s in plan.stages)
        ):
            raise ValueError("Checkpoint differs from its frozen product binding.")
        root = next((row for row in self.completed if row.phase == "research"), None)
        if root is not None:
            original = attempt.original
            if (
                original is None
                or not isinstance(root.reference, ProductPhaseReference)
                or root.reference.report_id != original.report_id
                or root.reference.content_sha256 != original.content_sha256
                or original.bound_at > root.completed_at
                or any(
                    row.reference.report_id != original.report_id
                    for row in self.completed
                    if isinstance(row.reference, ProductPhaseReference)
                )
            ):
                raise ValueError("Checkpoint saved original binding differs.")
        # These checks reject contradictory journals, but do not prove readable
        # output, known source completion or fee release. SQL must prove those.
        states: dict[str, str] = {stage.stage: stage.state for stage in attempt.stages}
        for row in self.completed:
            wanted = {
                "commercial_target": (),
                "research": ("extraction", "synthesis"),
                "competition_collection": (),
                "commercial_comparisons": (),
                "news": ("news_research", "news_review"),
                "strategy": ("strategic_synthesis", "strategic_review"),
                "translation": ("language",),
            }[row.phase]
            allowed = (
                {"no_evidence"}
                if row.reference.kind == "news_absence"
                else {"planned"}
                if row.reference.kind == "strategy_omitted"
                else {"settled", "native_language"}
                if row.phase == "translation"
                else {"settled"}
            )
            if any(states.get(stage) not in allowed for stage in wanted):
                raise ValueError("Checkpoint completion contradicts its journal.")

    def require_continuation(self, previous: ProductJobCheckpoint) -> None:
        """Reject rewritten history/first-entry clocks; never create a transition."""
        if (
            self.model_dump(exclude={"completed", "current"})
            != previous.model_dump(exclude={"completed", "current"})
            or len(self.completed) < len(previous.completed)
            or self.completed[: len(previous.completed)] != previous.completed
        ):
            raise ValueError("Checkpoint continuation rewrites frozen history.")
        if previous.current is not None:
            index = len(previous.completed)
            retained = (
                self.completed[index] if len(self.completed) > index else self.current
            )
            if retained is None or (
                retained.phase,
                retained.started_at,
                retained.deadline_at,
            ) != (
                previous.current.phase,
                previous.current.started_at,
                previous.current.deadline_at,
            ):
                raise ValueError("Checkpoint continuation resets an entered phase.")
