"""Pre-dispatch B timing check; never extends a product or session deadline."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable


@dataclass(frozen=True, slots=True)
class CompetitionCollectionWindow:
    source_deadline_at: datetime
    collection_deadline_at: datetime
    required_product_deadline_at: datetime


def competition_collection_window(
    plan: CompetitionPlan,
    *,
    now: datetime,
    authorization: BusinessSessionAuthorization | None,
    product_deadline: datetime,
    translation_required: bool,
) -> CompetitionCollectionWindow:
    """Call before durable admission and recheck under the admission transaction.

    Source waiting and collection cannot consume the later model, translation
    or completion allowance. The caller must still validate the stored product,
    exact owner/operation, source grants and SQL catalog; these values are not
    provider permits or proof that any work was durably admitted.
    """
    require_utc(now)
    require_utc(product_deadline)
    if not plan.supports_collection_lifecycle or type(translation_required) is not bool:
        raise ResearchCostUnavailable()
    owner = plan.model_plan.owner_user_id
    budget = CompetitionBudget(
        len(plan.profiles), len(plan.histories), plan.model_plan.deadline_seconds
    )
    # Translation's own queue330, execution270 and close30 remain independent.
    required = budget.strategy_seconds + (630 if translation_required else 0)
    required_end = now + timedelta(seconds=required)
    if product_deadline < required_end:
        raise ModelQueueUnavailable("queue_expired")
    if (
        authorization is None
        or authorization.owner != owner
        or authorization.admission_deadline < required_end
    ):
        raise SessionAuthorizationRequired()
    plan.require_current(owner, now)
    # The plan rechecks source-use permissions during later model stages too.
    # Do not start collection with grants that necessarily expire mid-product.
    plan.require_current(owner, required_end)
    collection_end = now + timedelta(seconds=budget.collection_seconds)
    return CompetitionCollectionWindow(
        source_deadline_at=now + timedelta(seconds=budget.source_work_seconds),
        collection_deadline_at=collection_end,
        required_product_deadline_at=required_end,
    )
