"""Offline review of adding C to a frozen A/B request; never admission.

A review cannot extend that request, authorize news, select production output
caps or change daily limits. The eventual unified plan must persist its complete
stage/source inventory before dispatch. Existing A/B and historical bytes stay
unchanged. Source totals below deliberately exclude the root's own collection.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Self

from pydantic import Field, model_validator

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.daily_product_usage import DailyProductLimits
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import (
    MAX_MONEY,
    ResearchCostPolicy,
)
from game_market_intel.research_reports.cost_provider import MODEL_OPERATION_SECONDS
from game_market_intel.research_reports.execution_wait_budget import (
    COMPLETION_SECONDS,
    QUEUE_WAIT_SECONDS,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_capacity import news_input_limits
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import NEWS_ITEMS
from game_market_intel.sources.steam_news_source import NEWS_SECONDS


@dataclass(frozen=True, slots=True)
class NewsDailyRiskReview:
    """Empty-day worst-case arithmetic, not expected spend or account admission.

    Every attempt can consume its complete bound, even when it fails. Existing
    spent/held/unknown amounts and independent translations reduce this capacity.
    Account-specific exemptions remain the existing admission owner's concern.
    """

    full_request_usd_nano: int
    success_cap_usd_nano: int
    attempt_cap_usd_nano: int
    attempt_cap_shortfall_usd_nano: int
    maximum_full_reservations: int
    failed_requests_after_success_cap: int


class NewsProductBudgetReview(Closed):
    """Compare a proposed news inventory with one immutable normal-flow plan.

    Costs are explicitly supplied, never inferred from the five-stage approval.
    News subjects share two model calls and twenty total excerpts; they are not
    separate paid product attempts. No report, source or model call is made here.
    """

    base: AutomaticResearchPlan
    news_cost: ResearchCostPolicy
    maximum_news_subjects: int = Field(ge=1, le=6)
    maximum_news_items: int = Field(ge=1, le=NEWS_ITEMS)

    @model_validator(mode="after")
    def supported_inventory(self) -> Self:
        self.news_cost.check_execution()
        if (
            self.base.policy.news is not None
            or self.news_cost.translation_output is not None
            or self.news_cost.synthetic != self.base.root_cost.synthetic
            or self.maximum_news_items < self.maximum_news_subjects
            or self.news_cost.request_bytes <= news_input_limits(self.news_cost)[1]
            or self.reservation_usd_nano > MAX_MONEY
        ):
            raise ValueError("News product review has inconsistent bounds.")
        # This necessary byte check does not prove whole JSON/schema headroom.
        # The actual metered request constructor must still enforce its byte cap.
        return self

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))

    @property
    def model_calls(self) -> int:
        return self.base.model_calls + 2

    @property
    def extra_source_calls(self) -> int:
        """B profile/history calls plus C news; root acquisition is separate."""
        return self.base.policy.maximum_source_calls + self.maximum_news_subjects

    @property
    def news_reservation_usd_nano(self) -> int:
        return self.news_cost.reserve("extraction") + self.news_cost.reserve(
            "synthesis"
        )

    @property
    def reservation_usd_nano(self) -> int:
        return self.base.reserved_usd_nano + self.news_reservation_usd_nano

    @property
    def independent_translation_usd_nano(self) -> int | None:
        cost = self.base.translation_cost
        return cost.reserve("translation") if cost is not None else None

    @property
    def added_seconds(self) -> int:
        # Serial queues are conservative protection, not measured response time.
        return math.ceil(
            self.maximum_news_subjects * (SOURCE_WAIT_SECONDS + NEWS_SECONDS)
            + QUEUE_WAIT_SECONDS
            + MODEL_OPERATION_SECONDS
            + COMPLETION_SECONDS
        )

    @property
    def required_product_seconds(self) -> int:
        # Retain the existing A/B completion/headroom; do not borrow it for C.
        return self.base.deadline_seconds + self.added_seconds

    @property
    def required_deadline_at(self) -> datetime:
        return self.base.created_at + timedelta(seconds=self.required_product_seconds)

    def session_covers(
        self, authorization: BusinessSessionAuthorization | None, *, now: datetime
    ) -> bool:
        """Compare the original request's horizon, never restart it at now."""
        utc(now)
        return (
            authorization is not None
            and authorization.owner == self.base.owner_user_id
            and self.base.created_at <= now < self.required_deadline_at
            and authorization.admission_deadline >= self.required_deadline_at
        )

    def daily_risk(self, limits: DailyProductLimits) -> NewsDailyRiskReview:
        reserve = self.reservation_usd_nano
        capacity = min(limits.paid_attempts, limits.risk_units // reserve)
        success_bound = limits.successful_reports * reserve
        attempts_bound = limits.paid_attempts * reserve
        return NewsDailyRiskReview(
            full_request_usd_nano=reserve,
            success_cap_usd_nano=success_bound,
            attempt_cap_usd_nano=attempts_bound,
            attempt_cap_shortfall_usd_nano=max(0, attempts_bound - limits.risk_units),
            maximum_full_reservations=capacity,
            failed_requests_after_success_cap=max(
                0, capacity - limits.successful_reports
            ),
        )
