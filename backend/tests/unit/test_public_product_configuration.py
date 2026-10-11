"""Synthetic clocks exercise approved personal policy without provider traffic."""

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import (
    DailyUsage,
    DailyWindow,
    ProductAttempt,
    ProductExecutionBinding,
    ProductStage,
    StageCharge,
)
from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.public_product_configuration import (
    APPROVED_STAGE_POLICIES,
    FULL_PRODUCT_RESERVE,
    PUBLIC_COOLDOWN,
    PUBLIC_DAILY_LIMITS,
    PUBLIC_POLICY_VERSION,
    require_approved_public_plan,
)
from game_market_intel.public_product_cooldown import product_cooldown
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.cost_policy import CostStage
from game_market_intel.research_reports.model_execution import ModelRequestBinding

if TYPE_CHECKING:
    from test_daily_product_usage import attempt, successful
else:
    from tests.unit.test_daily_product_usage import attempt, successful

NOW = datetime(2026, 10, 10, 23, 59, 50, tzinfo=UTC)
OWNER = UUID(int=71)
ACCOUNT = AccountProductPolicy(OWNER, False)


def failed(seed: int, seconds: int = 0) -> ProductAttempt:
    stamp = NOW + timedelta(seconds=seconds)
    return (
        attempt(seed, now=stamp - timedelta(seconds=1))
        .dispatch("extraction", stamp - timedelta(seconds=1))
        .fail_after_fencing(stamp)
    )


def test_complete_bound_and_every_approved_stage_uses_frozen_cost_policy() -> None:
    # Approval remains literal; a changed runtime factory must fail this binding.
    assert APPROVED_STAGE_POLICIES["extraction"] == calibrated_cost_policy()
    costs: dict[ProductStage, CostStage] = {
        "extraction": "extraction",
        "synthesis": "synthesis",
        "strategic_synthesis": "extraction",
        "strategic_review": "synthesis",
        "language": "translation",
    }
    stages = tuple(
        StageCharge(
            stage=name,
            state="planned",
            cost_policy=policy,
            reserved_units=policy.reserve(costs[name]),
        )
        for name, policy in APPROVED_STAGE_POLICIES.items()
    )
    require_approved_public_plan(PUBLIC_POLICY_VERSION, stages)
    total = sum(s.reserved_units for s in stages)
    assert total == FULL_PRODUCT_RESERVE == 1_203_188_000
    assert FULL_PRODUCT_RESERVE * PUBLIC_DAILY_LIMITS.paid_attempts == 9_625_504_000
    assert FULL_PRODUCT_RESERVE * 8 <= PUBLIC_DAILY_LIMITS.risk_units == 10_000_000_000
    assert PUBLIC_DAILY_LIMITS.successful_reports == 5
    assert PUBLIC_DAILY_LIMITS.timezone == "UTC"
    require_approved_public_plan(PUBLIC_POLICY_VERSION, stages[-1:])
    require_approved_public_plan(PUBLIC_POLICY_VERSION, stages[2:4])


def test_new_public_plan_rejects_unbound_changed_and_extra_stages() -> None:
    values = attempt(now=NOW).stages
    with pytest.raises(ValueError, match="cost policy"):
        require_approved_public_plan(PUBLIC_POLICY_VERSION, values)
    with pytest.raises(ValueError, match="renewed policy"):
        require_approved_public_plan(PUBLIC_POLICY_VERSION, ())
    with pytest.raises(ValueError, match="renewed policy"):
        require_approved_public_plan(PUBLIC_POLICY_VERSION, values * 2)
    root = APPROVED_STAGE_POLICIES["extraction"]
    changed = type(root).model_validate({**root.model_dump(), "request_bytes": 524288})
    charge = StageCharge(
        stage="extraction",
        state="planned",
        cost_policy=changed,
        reserved_units=changed.reserve("extraction"),
    )
    with pytest.raises(ValueError, match="cost policy"):
        require_approved_public_plan(PUBLIC_POLICY_VERSION, (charge,))
    # Historical operations and explicitly synthetic policy versions remain valid.
    require_approved_public_plan("synthetic-daily-v1", values)


def test_eight_attempts_and_five_successes_are_separate_limits() -> None:
    proposals = [
        ProductAttempt.model_validate(
            {
                **attempt(n, now=NOW).model_dump(),
                "policy_version": PUBLIC_POLICY_VERSION,
            }
        )
        for n in range(1, 10)
    ]
    successes = tuple(successful(value) for value in proposals[:5])
    day = DailyWindow.containing(NOW)
    success_usage = DailyUsage.from_attempts(OWNER, day, successes)
    denied_report = success_usage.refusal(ACCOUNT, PUBLIC_DAILY_LIMITS, proposals[5])
    assert denied_report == "daily_reports"
    unknowns = tuple(failed(n) for n in range(1, 9))
    attempted = DailyUsage.from_attempts(OWNER, day, unknowns)
    assert attempted.paid_attempts == 8
    assert attempted.successful_reports == 0
    denied_attempt = attempted.refusal(ACCOUNT, PUBLIC_DAILY_LIMITS, proposals[8])
    assert denied_attempt == "daily_attempts"
    exempt = AccountProductPolicy(OWNER, True)
    assert attempted.refusal(exempt, PUBLIC_DAILY_LIMITS, proposals[8]) is None


def test_three_distinct_requests_not_repeated_reads_or_internal_stages() -> None:
    one, two, three = failed(1, -2), failed(2, -1), failed(3)
    assert product_cooldown(ACCOUNT, (one,) * 100, PUBLIC_COOLDOWN, now=NOW) is None
    assert product_cooldown(ACCOUNT, (one, two), PUBLIC_COOLDOWN, now=NOW) is None
    result = product_cooldown(ACCOUNT, (three, one, two, one), PUBLIC_COOLDOWN, now=NOW)
    assert result is not None
    assert result.contributing_product_ids == (
        one.attempt_id,
        two.attempt_id,
        three.attempt_id,
    )
    assert result.triggered_at == NOW
    assert result.recovers_at == NOW + timedelta(hours=3)


def test_midnight_expiry_and_reobservation_do_not_clear_money_or_extend_pause() -> None:
    items = (failed(1, -2), failed(2, -1), failed(3))
    before = tuple(item.model_dump_json() for item in items)
    pause = product_cooldown(ACCOUNT, items, PUBLIC_COOLDOWN, now=NOW)
    assert pause is not None
    for seconds in (20, 3600, 10799):
        observed = product_cooldown(
            ACCOUNT, items, PUBLIC_COOLDOWN, now=NOW + timedelta(seconds=seconds)
        )
        assert observed == pause
    expired = product_cooldown(ACCOUNT, items, PUBLIC_COOLDOWN, now=pause.recovers_at)
    assert expired is None
    assert tuple(item.model_dump_json() for item in items) == before
    assert sum(item.held_units for item in items) == 30
    tomorrow = DailyUsage.from_attempts(
        OWNER, DailyWindow.containing(NOW + timedelta(minutes=1)), items
    )
    assert tomorrow.paid_attempts == tomorrow.held_units == 0
    assert sum(item.held_units for item in items) == 30


def test_verified_fee_recovers_early_without_reopening_or_mutating_other_risk() -> None:
    one, two, three = failed(1, -2), failed(2, -1), failed(3)
    verified = three.reconcile("extraction", 2, NOW)
    recovered = product_cooldown(
        ACCOUNT, (one, two, verified), PUBLIC_COOLDOWN, now=NOW
    )
    assert recovered is None
    assert verified.closed_at == three.closed_at
    assert verified.result is None
    assert (verified.spent_units, verified.held_units) == (2, 0)
    assert one.held_units == two.held_units == 10
    with pytest.raises(ValueError, match="conflicting revisions"):
        product_cooldown(ACCOUNT, (three, verified), PUBLIC_COOLDOWN, now=NOW)


def test_rolling_window_excludes_exact_one_hour_and_new_product_can_trigger() -> None:
    items = (failed(1, -3600), failed(2, -1), failed(3))
    assert product_cooldown(ACCOUNT, items, PUBLIC_COOLDOWN, now=NOW) is None
    four = failed(4, 1)
    pause = product_cooldown(
        ACCOUNT, (*items, four), PUBLIC_COOLDOWN, now=NOW + timedelta(seconds=1)
    )
    assert pause is not None
    assert pause.trigger_product_id == four.attempt_id
    assert items[0].attempt_id not in pause.contributing_product_ids


def test_simultaneous_closure_has_input_order_independent_deduplication() -> None:
    items = tuple(failed(n) for n in range(1, 4))
    pause = product_cooldown(ACCOUNT, items, PUBLIC_COOLDOWN, now=NOW)
    assert pause is not None
    assert product_cooldown(ACCOUNT, reversed(items), PUBLIC_COOLDOWN, now=NOW) == pause


def test_unstarted_and_unconfirmed_dispatch_do_not_assert_paid_failure() -> None:
    unstarted = attempt(now=NOW).fail_after_fencing(NOW)
    binding = ProductExecutionBinding(
        kind="research",
        request=ModelRequestBinding(
            operation_id=UUID(int=12),
            stage="extraction",
            model="synthetic-model",
            request_sha256="b" * 64,
        ),
    )
    unconfirmed = attempt(2, now=NOW).claim_bound(binding, NOW).fail_after_fencing(NOW)
    assert unconfirmed.held_units == 10
    assert not unconfirmed.dispatched
    pause = product_cooldown(
        ACCOUNT, (unstarted, unconfirmed, failed(3)), PUBLIC_COOLDOWN, now=NOW
    )
    assert pause is None


def test_dense_window_returns_bounded_evidence_and_complete_count() -> None:
    items = tuple(failed(n) for n in range(1, 101))
    pause = product_cooldown(ACCOUNT, items, PUBLIC_COOLDOWN, now=NOW)
    assert pause is not None
    assert pause.qualifying_products == 100
    assert pause.contributing_product_ids == tuple(
        item.attempt_id for item in items[-3:]
    )
    assert pause.trigger_product_id == items[-1].attempt_id


def test_late_invocation_uses_original_closure_without_restarting_cooldown() -> None:
    binding = ProductExecutionBinding(
        kind="research",
        request=ModelRequestBinding(
            operation_id=UUID(int=12),
            stage="extraction",
            model="synthetic-model",
            request_sha256="b" * 64,
        ),
    )
    pending = attempt(3, now=NOW).claim_bound(binding, NOW).fail_after_fencing(NOW)
    observed_at = NOW + timedelta(hours=2)
    confirmed = pending.confirm_invocation(binding, observed_at)
    items = (failed(1, -2), failed(2, -1), confirmed)
    result = product_cooldown(ACCOUNT, items, PUBLIC_COOLDOWN, now=observed_at)
    assert result is not None
    assert result.triggered_at == NOW
    assert result.recovers_at == NOW + timedelta(hours=3)
    assert (
        product_cooldown(ACCOUNT, items, PUBLIC_COOLDOWN, now=result.recovers_at)
        is None
    )
    assert confirmed.held_units == pending.held_units == 10


def test_owner_isolation_future_evidence_and_long_term_exemption() -> None:
    items = tuple(failed(n) for n in range(1, 4))
    exempt = AccountProductPolicy(OWNER, True)
    assert product_cooldown(exempt, items, PUBLIC_COOLDOWN, now=NOW) is None
    with pytest.raises(ValueError, match="another owner"):
        product_cooldown(
            AccountProductPolicy(UUID(int=72), False), items, PUBLIC_COOLDOWN, now=NOW
        )
    with pytest.raises(ValueError, match="future"):
        product_cooldown(ACCOUNT, (failed(4, 1),), PUBLIC_COOLDOWN, now=NOW)
    future_settlement = items[0].reconcile("extraction", 1, NOW + timedelta(seconds=1))
    with pytest.raises(ValueError, match="future"):
        product_cooldown(ACCOUNT, (future_settlement,), PUBLIC_COOLDOWN, now=NOW)
