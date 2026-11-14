"""Pure planning for the normal selected-game flow; no I/O or dispatch permits."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import field_validator, model_validator

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_source import ProductSourceCharge
from game_market_intel.daily_product_usage import ProductStage, StageCharge
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.cost_policy import (
    MAX_MONEY,
    CostStage,
    ResearchCostPolicy,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.models import ResearchObject
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
    UniformResearchPolicy,
)
from game_market_intel.sources.itad_projection import Closed


class AutomaticResearchPlan(Closed):
    """Immutable policy, request, subject and cost snapshot for one execution.

    A/B do not bypass existing account admission. The authenticated transaction
    must select the policy, reserve daily risk/slots and persist this plan before
    dispatch. Parsing this value alone neither admits nor resumes an execution.
    """

    version: Literal[
        "automatic-research-plan-v1",
        "automatic-research-plan-v2",
        "automatic-research-plan-v3",
        "automatic-research-plan-v4",
        "automatic-research-plan-v5",
        "automatic-research-plan-v6",
        "automatic-research-plan-v7",
    ] = "automatic-research-plan-v1"
    policy: UniformResearchPolicy
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    selected_object_sha256: Hash
    created_at: datetime
    model_plan: StrategyPlan
    root_cost: ResearchCostPolicy
    translation_cost: ResearchCostPolicy | None = None
    _utc = field_validator("created_at")(utc)

    @model_validator(mode="after")
    def exact_execution(self) -> Self:
        ProductExecutionContext(
            self.owner_user_id, self.attempt_id, self.request_sha256
        )
        expected_version = (
            "automatic-research-plan-v7"
            if self.policy.version == "uniform-research-policy-v9"
            else "automatic-research-plan-v6"
            if self.policy.version == "uniform-research-policy-v8"
            else "automatic-research-plan-v5"
            if self.policy.version == "uniform-research-policy-v7"
            else "automatic-research-plan-v4"
            if self.policy.version == "uniform-research-policy-v6"
            else "automatic-research-plan-v3"
            if self.policy.version == "uniform-research-policy-v5"
            else "automatic-research-plan-v2"
            if self.policy.news
            else "automatic-research-plan-v1"
        )
        if (
            self.version != expected_version
            or self.model_plan
            != self.policy.model_plan(self.owner_user_id, self.created_at)
        ):
            raise ValueError(
                "Automatic model inventory differs from the selected policy."
            )
        costs: tuple[ResearchCostPolicy, ...] = (self.root_cost, self.model_plan.cost)
        if self.translation_cost is not None:
            costs += (self.translation_cost,)
            if self.translation_cost.translation_output is None:
                raise ValueError("Language stage needs an explicit translation bound.")
        if self.root_cost.translation_output is not None or any(
            c.synthetic != self.model_plan.cost.synthetic for c in costs
        ):
            raise ValueError("Automatic execution has inconsistent stage costs.")
        for cost in costs:
            cost.check_execution()
        if self.policy.continuing:
            if any(
                expiry < self.deadline_at
                for expiry in (
                    self.model_plan.expires_at,
                    *(grant.expires_at for grant in self.model_plan.source_grants),
                )
            ):
                raise ValueError("External authority cannot cover the execution.")
        else:
            self.model_plan.require_current(self.owner_user_id, self.deadline_at)
        for permission in (
            self.policy.profile_permission,
            self.policy.history_permission,
            self.policy.news.permission if self.policy.news else None,
            self.policy.gamalytic.permission if self.policy.gamalytic else None,
            self.policy.official_web.provider_permission
            if self.policy.official_web
            else None,
            self.policy.official_web.page_permission
            if self.policy.official_web
            else None,
        ):
            if permission is None:
                continue
            if self.policy.continuing:
                bound = permission.for_execution(self.deadline_at)
                if bound.expires_at != self.deadline_at:
                    raise ValueError("External source expires before completion.")
            elif (
                permission.expires_at is None
                or permission.expires_at <= self.deadline_at
            ):
                raise ValueError("Source permission cannot cover the execution budget.")
        if self.reserved_usd_nano > MAX_MONEY:
            raise ValueError("Automatic risk exceeds the accounting bound.")
        return self

    @property
    def budget(self) -> AutomaticProductBudget:
        return AutomaticProductBudget(
            version=self.policy.budget_version,
            policy_revision=self.policy.revision,
            plan_sha256=self.sha256,
            profiles=self.policy.maximum_profiles,
            histories=self.policy.maximum_histories,
            news_subjects=self.policy.news.maximum_subjects
            if self.policy.news
            else None,
            gamalytic_details=self.policy.gamalytic.maximum_details
            if self.policy.gamalytic
            else None,
            source_reservations=self.policy.official_web.reservations
            if self.policy.official_web
            else (),
            official_web_accounting_wait=self.policy.official_web.accounting_wait
            if self.policy.official_web
            else None,
            strategic_wait=self.policy.strategic_wait,
            root_wait=self.policy.root_wait,
        )

    @property
    def deadline_seconds(self) -> int:
        return self.budget.lease_seconds("report")

    @property
    def deadline_at(self) -> datetime:
        return self.created_at + timedelta(seconds=self.deadline_seconds)

    def collection_permission(
        self, kind: Literal["profile", "history", "gamalytic", "official_web_provider"]
    ) -> CollectionPermission | None:
        """Materialize one finite source lease; web page rights stay independent."""
        if kind == "official_web_provider":
            permission = (
                self.policy.official_web.provider_permission
                if self.policy.official_web
                else None
            )
        elif kind == "gamalytic":
            permission = (
                self.policy.gamalytic.permission if self.policy.gamalytic else None
            )
        elif kind == "profile":
            permission = self.policy.profile_permission
        elif kind == "history":
            permission = self.policy.history_permission
        else:
            raise ValueError("Unknown automatic source permission.")
        if permission is not None and self.policy.continuing:
            return permission.for_execution(self.deadline_at)
        return permission

    @property
    def stages(self) -> tuple[StageCharge, ...]:
        """The exact fee inventory persisted with this request, before dispatch."""
        inventory: list[tuple[ProductStage, ResearchCostPolicy, CostStage]] = [
            ("extraction", self.root_cost, "extraction"),
            ("synthesis", self.root_cost, "synthesis"),
        ]
        if self.policy.news is not None:
            inventory.extend(
                (
                    ("news_research", self.policy.news.cost, "extraction"),
                    ("news_review", self.policy.news.cost, "synthesis"),
                )
            )
        inventory.extend(
            (
                ("strategic_synthesis", self.model_plan.cost, "extraction"),
                ("strategic_review", self.model_plan.cost, "synthesis"),
            )
        )
        stages = [
            StageCharge(
                stage=name,
                state="planned",
                reserved_units=cost.reserve(kind),
                cost_policy=cost,
            )
            for name, cost, kind in inventory
        ]
        if self.translation_cost is not None:
            stages.append(
                StageCharge(
                    stage="language",
                    state="planned",
                    reserved_units=self.translation_cost.reserve("translation"),
                    cost_policy=self.translation_cost,
                )
            )
        return tuple(stages)

    @property
    def model_calls(self) -> int:
        return len(self.stages)

    @property
    def source_charges(self) -> tuple[ProductSourceCharge, ...]:
        """Unused source holds for the same admitted product attempt."""
        return tuple(
            ProductSourceCharge(reservation=reservation)
            for reservation in self.budget.source_reservations
        )

    @property
    def reserved_usd_nano(self) -> int:
        return sum(stage.reserved_units for stage in self.stages) + sum(
            charge.held_units for charge in self.source_charges
        )

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))

    def require_bound(
        self,
        context: ProductExecutionContext,
        policy: UniformResearchPolicy,
        now: datetime,
    ) -> None:
        utc(now)
        if (
            context.owner_user_id != self.owner_user_id
            or context.attempt_id != self.attempt_id
            or context.request_sha256 != self.request_sha256
            or policy != self.policy
            or not self.created_at <= now < self.deadline_at
        ):
            raise ValueError("Automatic execution binding is no longer current.")
        self.policy.model_plan(self.owner_user_id, now)


def compile_research_plan(
    policy: UniformResearchPolicy,
    context: ProductExecutionContext,
    selected: ResearchObject,
    root_cost: ResearchCostPolicy,
    *,
    translation_cost: ResearchCostPolicy | None,
    authorization: BusinessSessionAuthorization | None,
    now: datetime,
) -> AutomaticResearchPlan:
    """Used after normal admission, before durable reservation or provider work.

    The existing authenticated owner/admission repository remains authoritative
    for enabled membership, exemptions and source access. No browser payload
    can supply this policy. No session/credential material enters the plan.
    """
    if authorization is None or authorization.owner != context.owner_user_id:
        raise SessionAuthorizationRequired()
    plan = AutomaticResearchPlan(
        version="automatic-research-plan-v7"
        if policy.version == "uniform-research-policy-v9"
        else "automatic-research-plan-v6"
        if policy.version == "uniform-research-policy-v8"
        else "automatic-research-plan-v5"
        if policy.version == "uniform-research-policy-v7"
        else "automatic-research-plan-v4"
        if policy.version == "uniform-research-policy-v6"
        else "automatic-research-plan-v3"
        if policy.version == "uniform-research-policy-v5"
        else "automatic-research-plan-v2"
        if policy.news
        else "automatic-research-plan-v1",
        policy=policy,
        owner_user_id=context.owner_user_id,
        attempt_id=context.attempt_id,
        request_sha256=context.request_sha256,
        selected_object_sha256=fingerprint(selected.model_dump(mode="json")),
        created_at=now,
        model_plan=policy.model_plan(context.owner_user_id, now),
        root_cost=root_cost,
        translation_cost=translation_cost,
    )
    required_until = plan.deadline_at
    if plan.version in {
        "automatic-research-plan-v5",
        "automatic-research-plan-v6",
        "automatic-research-plan-v7",
    }:
        # Only explicit successors use phase coverage. SQL independently
        # checks the accepted inventory; this plan alone grants no dispatch.
        from game_market_intel.product_job_phase import ProductJobPhaseInventory

        first = ProductJobPhaseInventory.automatic(plan).phases[0]
        required_until = now + timedelta(seconds=first.seconds)
    if authorization.admission_deadline < required_until:
        raise SessionAuthorizationRequired()
    return plan
