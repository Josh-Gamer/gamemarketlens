"""Budget admission for the current finite product plan, not a lease extension.

The legacy root uses270 seconds; the explicit root-role-wait-v1 plan uses1110.
Both include bounded source acquisition. Strategy uses its versioned120/270/960
seconds; news and translation retain their270-second operation cap.
Every remaining operation reserves 30 seconds for transaction/publication/close work.
Only later operations need another queue wait; the current one is rechecked at
binding, every queue claim and immediately before its fee reservation.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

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
from game_market_intel.research_reports.root_wait_budget import (
    ROOT_AFTER_SYNTHESIS_SECONDS,
    ROOT_SYNTHESIS_SECONDS,
    RootExecutionWindow,
)

if TYPE_CHECKING:
    from game_market_intel.product_job_checkpoint import ProductJobCheckpoint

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
        operation_seconds["research"] = attempt.execution_budget.root_operation_seconds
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
    *,
    checkpoint: ProductJobCheckpoint | None = None,
    synthesis_window: RootExecutionWindow | None = None,
) -> None:
    """Check timing after current SQL authority, never authorize from a receipt.

    C requires the validated persisted checkpoint from the same transaction.
    Legacy attempts retain whole-remaining-plan coverage, without a checkpoint.
    """
    seconds = remaining_execution_seconds(attempt, kind)
    required_until = now + timedelta(seconds=seconds)
    budget = attempt.execution_budget
    if isinstance(budget, AutomaticProductBudget) and budget.version in {
        "automatic-product-v4",
        "automatic-product-v5",
        "automatic-product-v6",
    }:
        required_until = _phase_coverage_until(
            attempt, budget, kind, now, checkpoint, synthesis_window
        )
    elif checkpoint is not None or synthesis_window is not None:
        raise ModelQueueUnavailable("queue_expired")
    if (
        attempt.closed_at is not None
        or now < attempt.created_at
        or attempt.expires_at < required_until
    ):
        raise ModelQueueUnavailable("queue_expired")
    if (
        authorization is None
        or authorization.owner != attempt.owner_user_id
        or authorization.admission_deadline < required_until
    ):
        raise SessionAuthorizationRequired()


def _phase_coverage_until(
    attempt: ProductAttempt,
    budget: AutomaticProductBudget,
    kind: ExecutionKind,
    now: datetime,
    checkpoint: ProductJobCheckpoint | None,
    synthesis_window: RootExecutionWindow | None,
) -> datetime:
    """Cross-check the SQL-validated receipt; no clock, fee or history mutation."""
    if checkpoint is None or checkpoint.current is None:
        raise ModelQueueUnavailable("queue_expired")
    current = checkpoint.current
    commercial = budget.version in {"automatic-product-v5", "automatic-product-v6"}
    versions = {
        "automatic-product-v4": (
            "product-job-checkpoint-v1",
            "product-phase-inventory-v1",
        ),
        "automatic-product-v5": (
            "product-job-checkpoint-v2",
            "product-phase-inventory-v2",
        ),
        "automatic-product-v6": (
            "product-job-checkpoint-v3",
            "product-phase-inventory-v3",
        ),
    }
    expected = []
    if commercial:
        expected.append(("commercial_target", budget.gamalytic_target_seconds))
    expected.append(
        (
            "research",
            QUEUE_WAIT_SECONDS + budget.root_operation_seconds + COMPLETION_SECONDS,
        )
    )
    if budget.collection_seconds:
        expected.append(("competition_collection", budget.collection_seconds))
    if commercial and budget.gamalytic_comparison_seconds:
        expected.append(("commercial_comparisons", budget.gamalytic_comparison_seconds))
    expected.extend(
        (
            (
                "news",
                budget.news_seconds
                + budget.official_web_seconds
                + budget.official_web_accounting_seconds,
            ),
            (
                "strategy",
                QUEUE_WAIT_SECONDS + budget.strategy_model_seconds + COMPLETION_SECONDS,
            ),
        )
    )
    if any(stage.stage == "language" for stage in attempt.stages):
        expected.append(("translation", 630))
    future_seconds = (
        sum(
            row.seconds
            for row in checkpoint.inventory.phases[len(checkpoint.completed) + 1 :]
        )
        + checkpoint.inventory.protected_headroom_seconds
    )
    operation_seconds = (
        budget.strategy_model_seconds
        if kind == "strategy"
        else budget.root_operation_seconds
        if kind == "research"
        else OPERATION_SECONDS[kind]
    )
    operation_end = now + timedelta(seconds=operation_seconds)
    if synthesis_window is not None:
        # The committed extraction and the original SQL reservation must belong
        # to this operation. Only the unstarted synthesis may consume its tail.
        if kind != "research" or len(attempt.stages) < 2:
            raise ModelQueueUnavailable("queue_expired")
        extraction, synthesis = attempt.stages[:2]
        if (
            budget.root_wait != synthesis_window.profile
            or synthesis_window.plan_sha256 != budget.plan_sha256
            or synthesis_window.owner_user_id != attempt.owner_user_id
            or synthesis_window.request_id != attempt.attempt_id
            or synthesis_window.request_sha256 != attempt.request_sha256
            or extraction.stage != "extraction"
            or extraction.state != "settled"
            or extraction.execution is None
            or extraction.execution.kind != "research"
            or extraction.execution.request.operation_id
            != synthesis_window.operation_id
            or extraction.settled_at is None
            or not current.started_at
            <= synthesis_window.started_at
            <= extraction.settled_at
            <= now
            or synthesis.stage != "synthesis"
            or synthesis.state != "planned"
            or now
            + timedelta(seconds=ROOT_SYNTHESIS_SECONDS + ROOT_AFTER_SYNTHESIS_SECONDS)
            > synthesis_window.deadline_at
        ):
            raise ModelQueueUnavailable("queue_expired")
        operation_end = synthesis_window.deadline_at
    if (
        checkpoint.owner_user_id != attempt.owner_user_id
        or checkpoint.request_id != attempt.attempt_id
        or checkpoint.request_sha256 != attempt.request_sha256
        or checkpoint.plan_sha256 != budget.plan_sha256
        or (checkpoint.version, checkpoint.inventory.version)
        != versions.get(budget.version)
        or checkpoint.execution_started_at != attempt.created_at
        or checkpoint.execution_deadline != attempt.expires_at
        or checkpoint.inventory.execution_seconds != budget.lease_seconds("report")
        or [(row.phase, row.seconds) for row in checkpoint.inventory.phases] != expected
        or current.phase != kind
        or now < current.started_at
        or operation_end + timedelta(seconds=COMPLETION_SECONDS) > current.deadline_at
        or current.deadline_at + timedelta(seconds=future_seconds) > attempt.expires_at
    ):
        raise ModelQueueUnavailable("queue_expired")
    # Cover the fixed whole phase, including source work and both model roles.
    # Returning later or reauthenticating cannot restart its first-entry clock.
    return current.deadline_at
