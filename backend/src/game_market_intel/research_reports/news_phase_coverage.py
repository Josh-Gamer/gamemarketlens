"""Offline phase/session timing for C integration; never dispatch authority.

Completed phases below are explicit review assumptions, not authenticated durable
checkpoints. A runtime integration still needs versioned persisted plans, exact
source/fee/session/fence checks and atomic pause/resume ownership. This module
cannot admit, resume, renew or close a product, and has no runtime callers.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.execution_wait_budget import (
    COMPLETION_SECONDS,
    OPERATION_SECONDS,
    QUEUE_WAIT_SECONDS,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_product_review import (
    NewsProductBudgetReview,
)
from game_market_intel.research_reports.strategy_contract import Hash

NewsReviewPhase = Literal[
    "research", "competition_collection", "news", "strategy", "translation"
]


@dataclass(frozen=True, slots=True)
class NewsPhaseTimeCoverage:
    """Separate timing facts, not a combined authorization/ready verdict."""

    review_sha256: Hash
    phase: NewsReviewPhase
    assumed_completed_prefix: tuple[NewsReviewPhase, ...]
    phase_started_at: datetime
    phase_deadline_at: datetime
    remaining_work_deadline_at: datetime
    product_deadline_at: datetime
    protected_headroom_seconds: int
    phase_current: bool
    product_covers_remaining: bool
    session_covers_phase: bool


def _phases(
    review: NewsProductBudgetReview,
) -> tuple[tuple[NewsReviewPhase, int], ...]:
    budget = review.base.budget
    model_overhead = QUEUE_WAIT_SECONDS + COMPLETION_SECONDS
    phases: tuple[tuple[NewsReviewPhase, int], ...] = (
        ("research", model_overhead + OPERATION_SECONDS["research"]),
    )
    if budget.collection_seconds:
        phases += (("competition_collection", budget.collection_seconds),)
    # C source collection and both model roles remain one whole phase. Its
    # existing shared operation/completion envelope is never divided here.
    phases += (
        ("news", review.added_seconds),
        ("strategy", model_overhead + budget.strategy_model_seconds),
    )
    if review.base.translation_cost is not None:
        phases += (("translation", model_overhead + OPERATION_SECONDS["translation"]),)
    return phases


def review_news_phase_coverage(
    review: NewsProductBudgetReview,
    *,
    assumed_completed_prefix: tuple[NewsReviewPhase, ...],
    phase_started_at: datetime,
    authorization: BusinessSessionAuthorization | None,
    now: datetime,
) -> NewsPhaseTimeCoverage:
    """Compare a fixed phase start with the original product horizon.

    The caller supplies only an exact prefix of the derived inventory, never
    arbitrary remaining seconds or a new deadline. Rechecking the same prefix
    and start cannot renew either clock. The prefix does not prove that work was
    completed, settled, saved or safely checkpointed; those remain runtime gates.
    """
    utc(now)
    utc(phase_started_at)
    phases = _phases(review)
    names = tuple(name for name, _ in phases)
    index = len(assumed_completed_prefix)
    if (
        index >= len(phases)
        or assumed_completed_prefix != names[:index]
        or not review.base.created_at <= phase_started_at <= now
    ):
        raise ValueError("Phase timing requires an exact prefix and fixed start.")
    # Retain the original sixty seconds and minute rounding, as well as any
    # unused translation allowance. None is borrowed to make C fit a session.
    headroom = review.required_product_seconds - sum(seconds for _, seconds in phases)
    if headroom < 60:
        raise ValueError("Phase inventory would consume protected product headroom.")
    phase, seconds = phases[index]
    phase_deadline = phase_started_at + timedelta(seconds=seconds)
    remaining_deadline = phase_started_at + timedelta(
        seconds=sum(seconds for _, seconds in phases[index:]) + headroom
    )
    current = now < phase_deadline
    session_covers = False
    if (
        current
        and authorization is not None
        and authorization.owner == review.base.owner_user_id
    ):
        try:
            session_covers = authorization.admission_deadline >= phase_deadline
        except SessionAuthorizationRequired:
            # Missing research-session idle proof is not timing coverage.
            pass
    return NewsPhaseTimeCoverage(
        review_sha256=review.sha256,
        phase=phase,
        assumed_completed_prefix=assumed_completed_prefix,
        phase_started_at=phase_started_at,
        phase_deadline_at=phase_deadline,
        remaining_work_deadline_at=remaining_deadline,
        product_deadline_at=review.required_deadline_at,
        protected_headroom_seconds=headroom,
        phase_current=current,
        product_covers_remaining=(
            current
            and now < review.required_deadline_at
            and remaining_deadline <= review.required_deadline_at
        ),
        session_covers_phase=session_covers,
    )
