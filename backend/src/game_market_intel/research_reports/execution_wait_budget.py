"""Budget admission for the current finite product plan, not a lease extension.

The root's 270 seconds include its bounded source acquisition. Strategy uses its
versioned120/270-second plan; news and translation use a270-second operation cap.
Every remaining operation reserves 30 seconds for transaction/publication/close work.
Only later operations need another queue wait; the current one is rechecked at
binding, every queue claim and immediately before its fee reservation.
"""

from datetime import datetime, timedelta

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.model_execution import ExecutionKind
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable

QUEUE_WAIT_SECONDS = 330
QUEUE_POLL_SECONDS = 2
OPERATION_SECONDS: dict[ExecutionKind, int] = {
    "research": 270,
    "strategy": 120,
    "news": 270,
    "translation": 270,
}
COMPLETION_SECONDS = 30


def remaining_execution_seconds(attempt: ProductAttempt, kind: ExecutionKind) -> int:
    names = {stage.stage for stage in attempt.stages}
    operations: list[ExecutionKind] = []
    if "extraction" in names:
        operations.append("research")
    if any(
        stage.stage == "news_research" and stage.state != "no_evidence"
        for stage in attempt.stages
    ):
        operations.append("news")
    if "strategic_synthesis" in names:
        operations.append("strategy")
    if "language" in names:
        operations.append("translation")
    if kind not in operations:
        raise ModelQueueUnavailable("queue_expired")
    remaining = operations[operations.index(kind) :]
    operation_seconds = dict(OPERATION_SECONDS)
    if isinstance(attempt.execution_budget, AutomaticProductBudget):
        operation_seconds["strategy"] = attempt.execution_budget.strategy_model_seconds
    return (
        sum(operation_seconds[item] + COMPLETION_SECONDS for item in remaining)
        + (len(remaining) - 1) * QUEUE_WAIT_SECONDS
    )


def require_product_execution_budget(
    attempt: ProductAttempt,
    kind: ExecutionKind,
    now: datetime,
    authorization: BusinessSessionAuthorization | None,
) -> None:
    seconds = remaining_execution_seconds(attempt, kind)
    if (
        attempt.closed_at is not None
        or now < attempt.created_at
        or attempt.expires_at - now < timedelta(seconds=seconds)
    ):
        raise ModelQueueUnavailable("queue_expired")
    if (
        authorization is None
        or authorization.owner != attempt.owner_user_id
        or authorization.admission_deadline - now < timedelta(seconds=seconds)
    ):
        raise SessionAuthorizationRequired()
