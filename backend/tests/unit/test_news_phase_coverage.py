"""Phase timing is an offline review, not a session or durable-checkpoint grant."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.research_session_policy import (
    V3,
    issuance_deadlines,
)
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.news_phase_coverage import (
    NewsReviewPhase,
    review_news_phase_coverage,
)
from game_market_intel.research_reports.news_product_review import (
    NewsProductBudgetReview,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, policy
    from test_news_product_review import review
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_research_planning import compile, policy
    from tests.unit.test_news_product_review import review
    from tests.unit.test_strategy_core import NOW


PREFIX: tuple[NewsReviewPhase, ...] = ("research", "competition_collection")


def current_review(*, translate: bool = True) -> NewsProductBudgetReview:
    return review(
        base=compile(policy(version="uniform-research-policy-v6"), translate=translate)
    )


def fresh_session(
    value: NewsProductBudgetReview,
    *,
    issued_at: datetime = NOW,
    absolute_remaining: int = 14400,
) -> BusinessSessionAuthorization:
    authenticated_at = issued_at - timedelta(seconds=14400 - absolute_remaining)
    idle, absolute = issuance_deadlines(
        V3, issued_at, int(authenticated_at.timestamp())
    )
    return BusinessSessionAuthorization(
        value.base.owner_user_id, UUID(int=901), b"s" * 32, absolute, V3, idle
    )


@pytest.mark.parametrize(
    "version,base_seconds,total_seconds,covers,headroom",
    [
        ("uniform-research-policy-v1", 2400, 3422, True, 72),
        ("uniform-research-policy-v6", 2580, 3602, False, 102),
    ],
)
def test_current_timing_does_not_reuse_predecessor_session_result(
    version: str, base_seconds: int, total_seconds: int, covers: bool, headroom: int
) -> None:
    value = review(base=compile(policy(version=version), translate=True))
    proof = fresh_session(value)
    before = value.model_dump_json()
    result = review_news_phase_coverage(
        value,
        assumed_completed_prefix=(),
        phase_started_at=NOW,
        authorization=proof,
        now=NOW,
    )
    assert value.base.deadline_seconds == base_seconds
    assert value.added_seconds == 1022
    assert value.required_product_seconds == total_seconds
    assert (proof.admission_deadline - NOW).total_seconds() == 3600
    assert value.session_covers(proof, now=NOW) is covers
    assert result.product_deadline_at == NOW + timedelta(seconds=total_seconds)
    assert result.remaining_work_deadline_at == result.product_deadline_at
    assert result.protected_headroom_seconds == headroom
    assert result.phase_deadline_at == NOW + timedelta(seconds=630)
    assert result.phase_current and result.product_covers_remaining
    assert result.session_covers_phase
    assert result.review_sha256 == value.sha256
    assert value.model_dump_json() == before
    if version == "uniform-research-policy-v6":
        assert value.base.version == "automatic-research-plan-v4"
        assert value.base.budget.version == "automatic-product-v3"
        assert value.base.model_plan.version == "strategic-plan-v3"
        assert value.base.model_plan.deadline_seconds == 270


def test_news_keeps_sources_both_roles_and_completion_inside_one_phase() -> None:
    value = current_review()
    start = NOW + timedelta(seconds=1218)  # Root 630 and B collection 588.
    result = review_news_phase_coverage(
        value,
        assumed_completed_prefix=PREFIX,
        phase_started_at=start,
        authorization=fresh_session(value),
        now=start,
    )
    assert result.phase == "news"
    assert (result.phase_deadline_at - start).total_seconds() == 4 * 98 + 330 + 270 + 30
    assert result.remaining_work_deadline_at == result.product_deadline_at
    assert result.session_covers_phase and result.product_covers_remaining
    assert not value.session_covers(fresh_session(value), now=start)
    assert value.base.deadline_at == NOW + timedelta(seconds=2580)
    assert value.base.model_calls == 5 and value.model_calls == 7


@pytest.mark.parametrize("difference,covered", [(-1, False), (0, True), (1, True)])
def test_full_phase_session_coverage_has_an_exact_boundary(
    difference: int, covered: bool
) -> None:
    value = current_review()
    start = NOW + timedelta(seconds=1218)
    proof = replace(
        fresh_session(value), idle_deadline=start + timedelta(seconds=1022 + difference)
    )
    result = review_news_phase_coverage(
        value,
        assumed_completed_prefix=PREFIX,
        phase_started_at=start,
        authorization=proof,
        now=start,
    )
    assert result.product_covers_remaining
    assert result.session_covers_phase is covered


@pytest.mark.parametrize("delay,covered", [(0, True), (1, False)])
def test_new_authentication_cannot_extend_the_original_product(
    delay: int, covered: bool
) -> None:
    value = current_review()
    start = NOW + timedelta(seconds=1218 + delay)
    result = review_news_phase_coverage(
        value,
        assumed_completed_prefix=PREFIX,
        phase_started_at=start,
        authorization=fresh_session(value, issued_at=start),
        now=start,
    )
    assert result.session_covers_phase
    assert result.product_covers_remaining is covered
    assert result.product_deadline_at == NOW + timedelta(seconds=3602)
    assert result.remaining_work_deadline_at == result.product_deadline_at + timedelta(
        seconds=delay
    )


def test_rechecking_a_started_phase_does_not_reset_its_clock() -> None:
    value = current_review()
    start = NOW + timedelta(seconds=1000)
    proof = fresh_session(value)
    first = review_news_phase_coverage(
        value,
        assumed_completed_prefix=PREFIX,
        phase_started_at=start,
        authorization=proof,
        now=start,
    )
    last = review_news_phase_coverage(
        value,
        assumed_completed_prefix=PREFIX,
        phase_started_at=start,
        authorization=proof,
        now=first.phase_deadline_at - timedelta(microseconds=1),
    )
    assert last == first
    expired = review_news_phase_coverage(
        value,
        assumed_completed_prefix=PREFIX,
        phase_started_at=start,
        authorization=fresh_session(value, issued_at=first.phase_deadline_at),
        now=first.phase_deadline_at,
    )
    assert expired.phase_deadline_at == first.phase_deadline_at
    assert expired.product_deadline_at == first.product_deadline_at
    assert not expired.phase_current
    assert not expired.product_covers_remaining
    assert not expired.session_covers_phase


@pytest.mark.parametrize("kind", ["missing", "other_owner", "expired", "no_idle"])
def test_incomplete_or_unrelated_session_proof_never_covers_a_phase(kind: str) -> None:
    value = current_review()
    valid = fresh_session(value)
    proof: BusinessSessionAuthorization | None
    if kind == "missing":
        proof = None
    elif kind == "other_owner":
        proof = replace(valid, owner=UUID(int=2))
    elif kind == "expired":
        proof = replace(valid, idle_deadline=NOW)
    else:
        proof = replace(valid, idle_deadline=None)
    result = review_news_phase_coverage(
        value,
        assumed_completed_prefix=(),
        phase_started_at=NOW,
        authorization=proof,
        now=NOW,
    )
    assert result.product_covers_remaining
    assert not result.session_covers_phase


def test_absolute_deadline_still_limits_a_newly_issued_idle_session() -> None:
    value = current_review()
    proof = fresh_session(value, absolute_remaining=629)
    assert proof.idle_deadline == proof.deadline == NOW + timedelta(seconds=629)
    result = review_news_phase_coverage(
        value,
        assumed_completed_prefix=(),
        phase_started_at=NOW,
        authorization=proof,
        now=NOW,
    )
    assert result.product_covers_remaining and not result.session_covers_phase


@pytest.mark.parametrize(
    "prefix",
    [
        ("competition_collection",),
        ("research", "news"),
        ("research", "research"),
        (*PREFIX, "news", "strategy", "translation"),
    ],
)
def test_omitted_reordered_duplicate_or_complete_inventory_is_not_a_checkpoint(
    prefix: tuple[NewsReviewPhase, ...],
) -> None:
    value = current_review()
    with pytest.raises(ValueError, match="exact prefix"):
        review_news_phase_coverage(
            value,
            assumed_completed_prefix=prefix,
            phase_started_at=NOW,
            authorization=fresh_session(value),
            now=NOW,
        )


@pytest.mark.parametrize(
    "start", [NOW - timedelta(microseconds=1), NOW + timedelta(seconds=1)]
)
def test_start_must_belong_to_the_original_request_and_not_the_future(
    start: datetime,
) -> None:
    value = current_review()
    with pytest.raises(ValueError, match="fixed start"):
        review_news_phase_coverage(
            value,
            assumed_completed_prefix=(),
            phase_started_at=start,
            authorization=fresh_session(value),
            now=NOW,
        )


def test_absent_translation_is_not_reallocated_to_c_or_added_as_a_phase() -> None:
    value = current_review(translate=False)
    result = review_news_phase_coverage(
        value,
        assumed_completed_prefix=(*PREFIX, "news"),
        phase_started_at=NOW,
        authorization=fresh_session(value),
        now=NOW,
    )
    assert result.phase == "strategy"
    assert result.protected_headroom_seconds == 102 + 630
    assert value.required_product_seconds == 3602
    with pytest.raises(ValueError, match="exact prefix"):
        review_news_phase_coverage(
            value,
            assumed_completed_prefix=(*PREFIX, "news", "strategy"),
            phase_started_at=NOW,
            authorization=fresh_session(value),
            now=NOW,
        )


def test_phase_review_does_not_weaken_current_whole_plan_admission() -> None:
    value = current_review()
    proof = fresh_session(value, absolute_remaining=value.base.deadline_seconds - 1)
    result = review_news_phase_coverage(
        value,
        assumed_completed_prefix=(),
        phase_started_at=NOW,
        authorization=proof,
        now=NOW,
    )
    assert result.session_covers_phase
    base = value.base
    with pytest.raises(SessionAuthorizationRequired):
        compile_research_plan(
            base.policy,
            ProductExecutionContext(
                base.owner_user_id, base.attempt_id, base.request_sha256
            ),
            JointReportExport.model_validate_json(
                originals(NOW)[0]
            ).descriptor.scope.research_object,
            base.root_cost,
            translation_cost=base.translation_cost,
            authorization=proof,
            now=NOW,
        )
