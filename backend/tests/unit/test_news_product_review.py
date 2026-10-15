"""C pre-adoption arithmetic with frozen inputs; no live calls or activation."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.daily_product_usage import DailyProductLimits
from game_market_intel.public_product_configuration import (
    APPROVED_STAGE_POLICIES,
    FULL_PRODUCT_RESERVE,
    PUBLIC_DAILY_LIMITS,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
    compile_research_plan,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.news_product_review import (
    NewsProductBudgetReview,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, policy
    from test_strategy_core import NOW
    from test_strategy_provider import plan as strategic
else:
    from tests.unit.test_automatic_research_planning import compile, policy
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_provider import plan as strategic


def review(
    *, owner: int = 1, translate: bool = True, **changes: Any
) -> NewsProductBudgetReview:
    return NewsProductBudgetReview.model_validate(
        {
            "base": compile(policy(), owner=owner, translate=translate),
            "news_cost": strategic().cost,
            "maximum_news_subjects": 4,
            "maximum_news_items": 20,
            **changes,
        }
    )


def authorization(
    value: NewsProductBudgetReview, seconds: int
) -> BusinessSessionAuthorization:
    return BusinessSessionAuthorization(
        value.base.owner_user_id,
        UUID(int=901),
        b"s" * 32,
        value.base.created_at + timedelta(seconds=seconds),
    )


def frozen_live_arithmetic() -> NewsProductBudgetReview:
    """The old costs are inputs to a what-if, not new C price/quality approval."""
    synthetic = policy().model_dump()
    synthetic["strategy_cost"] = APPROVED_STAGE_POLICIES["strategic_synthesis"]
    synthetic["source_grants"] = tuple(
        {**item, "synthetic": False} for item in synthetic["source_grants"]
    )
    for name in ("profile_permission", "history_permission"):
        synthetic[name] = {**synthetic[name], "synthetic": False}
    current = UniformResearchPolicy.model_validate(synthetic)
    subject = JointReportExport.model_validate_json(originals(NOW)[0])
    context = ProductExecutionContext(UUID(int=1), UUID(int=100), "a" * 64)
    base = compile_research_plan(
        current,
        context,
        subject.descriptor.scope.research_object,
        APPROVED_STAGE_POLICIES["extraction"],
        translation_cost=APPROVED_STAGE_POLICIES["language"],
        authorization=BusinessSessionAuthorization(
            context.owner_user_id, UUID(int=901), b"s" * 32, NOW + timedelta(hours=2)
        ),
        now=NOW,
    )
    return review(base=base, news_cost=APPROVED_STAGE_POLICIES["strategic_synthesis"])


@pytest.mark.parametrize("owner", [1, 2, 100000])
@pytest.mark.parametrize("translate,calls", [(False, 6), (True, 7)])
def test_same_account_rule_keeps_one_product_and_explicit_stage_costs(
    owner: int, translate: bool, calls: int
) -> None:
    value = review(owner=owner, translate=translate)
    before = value.base.model_dump_json()
    assert value.model_calls == calls
    assert value.base.owner_user_id == UUID(int=owner)
    assert value.base.attempt_id == UUID(int=100)
    assert value.reservation_usd_nano == value.base.reserved_usd_nano + 34816
    assert value.extra_source_calls == 21  # B17 plus C4; not total root requests.
    assert value.independent_translation_usd_nano == (
        value.base.translation_cost.reserve("translation")
        if value.base.translation_cost is not None
        else None
    )
    assert value.base.model_dump_json() == before
    restored = NewsProductBudgetReview.model_validate_json(value.model_dump_json())
    assert restored == value and restored.sha256 == value.sha256


@pytest.mark.parametrize(
    "subjects,items,seconds", [(1, 1, 728), (4, 20, 1022), (6, 20, 1218)]
)
def test_serial_source_and_model_queues_do_not_borrow_existing_completion_time(
    subjects: int, items: int, seconds: int
) -> None:
    value = review(maximum_news_subjects=subjects, maximum_news_items=items)
    assert value.added_seconds == seconds
    assert value.required_product_seconds == value.base.deadline_seconds + seconds
    assert value.required_deadline_at == value.base.deadline_at + timedelta(
        seconds=seconds
    )
    assert not value.session_covers(
        authorization(value, value.base.deadline_seconds), now=NOW
    )
    assert value.session_covers(
        authorization(value, value.required_product_seconds), now=NOW
    )


def test_budget_review_cannot_extend_or_replay_existing_ab_plan() -> None:
    value = review()
    before = value.base.model_dump_json()
    context = ProductExecutionContext(
        value.base.owner_user_id, value.base.attempt_id, value.base.request_sha256
    )
    value.base.require_bound(context, value.base.policy, NOW)
    with pytest.raises(ValueError):
        value.base.require_bound(context, value.base.policy, value.base.deadline_at)
    with pytest.raises(ValidationError):
        AutomaticResearchPlan.model_validate_json(value.model_dump_json())
    assert value.base.model_dump_json() == before
    assert value.base.model_calls == 5
    assert value.base.deadline_seconds == 2400
    assert value.required_product_seconds == 3422


def test_session_review_is_owner_bound_and_never_restarts_the_deadline() -> None:
    value = review()
    proof = authorization(value, value.required_product_seconds)
    assert value.session_covers(proof, now=NOW + timedelta(seconds=100))
    assert not value.session_covers(None, now=NOW)
    assert not value.session_covers(proof, now=NOW - timedelta(microseconds=1))
    assert not value.session_covers(proof, now=value.required_deadline_at)
    other = BusinessSessionAuthorization(
        UUID(int=2), proof.session, b"s" * 32, proof.admission_deadline
    )
    assert not value.session_covers(other, now=NOW)
    assert not value.session_covers(
        authorization(value, value.required_product_seconds - 1), now=NOW
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"maximum_news_subjects": 0},
        {"maximum_news_subjects": 7},
        {"maximum_news_subjects": True},
        {"maximum_news_items": 0},
        {"maximum_news_items": 21},
        {"maximum_news_items": 3},
    ],
)
def test_inventory_is_bounded_without_silent_clamping(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        review(**changes)


@pytest.mark.parametrize("size", [262144, 524288])
def test_review_body_limit_cannot_stand_for_complete_json_capacity(size: int) -> None:
    with pytest.raises(ValidationError):
        review(news_cost={**strategic().cost.model_dump(), "request_bytes": size})


def test_news_roles_cannot_hide_translation_or_mix_fixture_and_live_costs() -> None:
    with pytest.raises(ValidationError):
        review(news_cost={**strategic().cost.model_dump(), "translation_output": 128})
    with pytest.raises(ValidationError):
        review(news_cost=APPROVED_STAGE_POLICIES["strategic_synthesis"])


def test_frozen_price_what_if_exposes_failure_headroom_without_raising_limits() -> None:
    before = PUBLIC_DAILY_LIMITS.model_dump_json()
    value = frozen_live_arithmetic()
    result = value.daily_risk(PUBLIC_DAILY_LIMITS)
    assert value.base.reserved_usd_nano == FULL_PRODUCT_RESERVE == 1203188000
    assert value.news_reservation_usd_nano == 479432000
    assert result.full_request_usd_nano == 1682620000
    assert result.success_cap_usd_nano == 8413100000
    assert result.attempt_cap_usd_nano == 13460960000
    assert result.attempt_cap_shortfall_usd_nano == 3460960000
    assert result.maximum_full_reservations == 5
    assert result.failed_requests_after_success_cap == 0
    assert value.independent_translation_usd_nano == 255076000
    assert PUBLIC_DAILY_LIMITS.model_dump_json() == before


@pytest.mark.parametrize(
    "attempts,risk,capacity,failures",
    [
        (8, 0, 0, 0),
        (8, 10000000000, 5, 0),
        (8, 13460960000, 8, 3),
        (3, 100000000000, 3, 0),
    ],
)
def test_empty_day_review_respects_both_attempt_and_money_bounds(
    attempts: int, risk: int, capacity: int, failures: int
) -> None:
    limits = DailyProductLimits.model_validate(
        {
            **PUBLIC_DAILY_LIMITS.model_dump(),
            "paid_attempts": attempts,
            "risk_units": risk,
        }
    )
    result = frozen_live_arithmetic().daily_risk(limits)
    assert result.maximum_full_reservations == capacity
    assert result.failed_requests_after_success_cap == failures
