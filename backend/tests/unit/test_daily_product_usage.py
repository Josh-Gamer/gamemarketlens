"""Synthetic contract tests for daily accounting, independent of production policy."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.daily_product_usage import (
    DailyProductLimits,
    DailyUsage,
    DailyWindow,
    ProductAttempt,
    ProductKind,
    ProductStage,
    StageCharge,
    VerifiedProductResult,
)
from game_market_intel.product_policy import AccountProductPolicy

NOW = datetime(2026, 10, 8, 23, 59, 50, tzinfo=UTC)
OWNER = UUID(int=71)
OTHER = UUID(int=72)
LIMITS = DailyProductLimits(
    version="synthetic-daily-v1",
    timezone="UTC",
    successful_reports=5,
    paid_attempts=7,
    risk_units=900,
)


def attempt(
    seed: int = 1,
    *,
    kind: ProductKind = "report",
    now: datetime = NOW,
    owner: UUID = OWNER,
    expanded: bool = False,
) -> ProductAttempt:
    names: tuple[ProductStage, ...]
    if kind == "translation":
        names = ("language",)
    elif kind == "strategy":
        names = ("strategic_synthesis", "strategic_review")
    elif expanded:
        names = (
            "extraction",
            "synthesis",
            "strategic_synthesis",
            "strategic_review",
            "language",
        )
    else:
        names = ("extraction", "synthesis", "language")
    return ProductAttempt(
        owner_user_id=owner,
        attempt_id=UUID(int=seed),
        request_sha256="b" * 64,
        policy_version=LIMITS.version,
        kind=kind,
        window=DailyWindow.containing(now),
        created_at=now,
        stages=tuple(
            StageCharge(stage=name, reserved_units=10, state="planned")
            for name in names
        ),
    )


def run_stages(value: ProductAttempt) -> ProductAttempt:
    stamp = value.created_at
    for item in value.stages:
        value = value.dispatch(item.stage, stamp)
        value = value.settle(item.stage, 1, stamp + timedelta(seconds=1))
        stamp += timedelta(seconds=2)
    return value


def result_for(value: ProductAttempt) -> VerifiedProductResult:
    return VerifiedProductResult(
        owner_user_id=value.owner_user_id,
        attempt_id=value.attempt_id,
        report_id="report-000000000001",
        content_sha256="a" * 64,
        verified_at=value.created_at + timedelta(seconds=20),
    )


def successful(value: ProductAttempt) -> ProductAttempt:
    value = run_stages(value)
    result = result_for(value)
    value = value.bind_original(
        result.report_id, result.content_sha256, result.verified_at
    )
    return value.complete(result, result.verified_at)


def usage(*values: ProductAttempt, now: datetime = NOW) -> DailyUsage:
    return DailyUsage.from_attempts(OWNER, DailyWindow.containing(now), values)


def test_internal_stages_count_one_paid_attempt_and_one_report() -> None:
    value = attempt(expanded=True)
    reserved = usage(value)
    assert (reserved.reserved_reports, reserved.reserved_attempts) == (1, 1)
    assert (reserved.paid_attempts, reserved.held_units) == (0, 50)
    running = run_stages(value)
    assert usage(running).paid_attempts == 1
    assert usage(running).reserved_reports == 1
    assert usage(running).successful_reports == 0
    finished = successful(value)
    counted = usage(finished)
    assert (
        counted.successful_reports,
        counted.reserved_reports,
        counted.paid_attempts,
        counted.reserved_attempts,
        counted.spent_units,
        counted.held_units,
    ) == (1, 0, 1, 0, 5, 0)


@pytest.mark.parametrize("kind", ["translation", "strategy"])
def test_independent_child_counts_paid_attempt_but_not_new_report(
    kind: ProductKind,
) -> None:
    counted = usage(successful(attempt(kind=kind)))
    assert counted.paid_attempts == 1
    assert counted.successful_reports == counted.reserved_reports == 0


def test_undispatched_failure_releases_all_personal_reservations() -> None:
    value = attempt()
    closed = value.fail_after_fencing(NOW + timedelta(seconds=1))
    counted = usage(closed)
    assert (
        counted.successful_reports,
        counted.reserved_reports,
        counted.paid_attempts,
        counted.reserved_attempts,
        counted.spent_units,
        counted.held_units,
    ) == (0, 0, 0, 0, 0, 0)
    assert all(item.state == "cancelled" for item in closed.stages)


def test_dispatched_unknown_retains_one_attempt_and_full_stage_risk() -> None:
    value = attempt().dispatch("extraction", NOW)
    closed = value.fail_after_fencing(NOW + timedelta(seconds=1))
    counted = usage(closed)
    assert counted.paid_attempts == 1
    assert counted.held_units == 10
    assert counted.spent_units == counted.reserved_reports == 0
    assert tuple(item.state for item in closed.stages) == (
        "uncertain",
        "cancelled",
        "cancelled",
    )
    assert closed.fail_after_fencing(NOW + timedelta(hours=5)) == closed


def test_confirmed_failed_cost_is_preserved_without_unused_stage_holds() -> None:
    value = attempt().dispatch("extraction", NOW).settle("extraction", 3, NOW)
    closed = value.fail_after_fencing(NOW + timedelta(seconds=1))
    assert (usage(closed).spent_units, usage(closed).held_units) == (3, 0)
    assert usage(closed).paid_attempts == 1


def test_old_unknown_never_consumes_next_day_personal_budget() -> None:
    value = attempt().dispatch("extraction", NOW).fail_after_fencing(NOW)
    tomorrow = NOW + timedelta(days=1)
    today_usage = usage(value, now=tomorrow)
    assert (
        today_usage.paid_attempts,
        today_usage.held_units,
        today_usage.spent_units,
    ) == (0, 0, 0)
    assert value.held_units == 10
    assert value.stages[0].state == "uncertain"


def test_cross_midnight_success_belongs_to_original_day_only() -> None:
    value = successful(attempt())
    assert value.closed_at is not None and value.closed_at.date() != NOW.date()
    assert usage(value).successful_reports == 1
    assert usage(value, now=NOW + timedelta(minutes=1)).successful_reports == 0
    assert value.window.resets_at == datetime(2026, 10, 9, tzinfo=UTC)


def test_late_verified_cost_reconciles_original_day_without_publishing() -> None:
    closed = attempt().dispatch("extraction", NOW).fail_after_fencing(NOW)
    later = closed.reconcile("extraction", 2, NOW + timedelta(days=2))
    assert later.closed_at == closed.closed_at
    assert later.result is None
    assert later.window == closed.window
    assert (usage(later).paid_attempts, usage(later).spent_units) == (1, 2)
    assert usage(later).held_units == 0
    assert usage(later, now=NOW + timedelta(days=2)).spent_units == 0
    with pytest.raises(ValueError):
        later.dispatch("synthesis", NOW + timedelta(days=2))
    with pytest.raises(ValueError):
        later.complete(result_for(later), NOW + timedelta(days=2))


def test_duplicate_transitions_return_original_receipts() -> None:
    running = attempt().dispatch("extraction", NOW)
    assert running.dispatch("extraction", NOW + timedelta(seconds=3)) == running
    settled = running.settle("extraction", 0, NOW)
    assert settled.settle("extraction", 0, NOW + timedelta(days=1)) == settled
    completed = successful(attempt())
    assert (
        completed.complete(result_for(completed), NOW + timedelta(days=1)) == completed
    )
    with pytest.raises(ValueError):
        settled.settle("extraction", 1, NOW)


def test_unknown_cannot_be_retried_or_settled_without_reconciliation() -> None:
    value = attempt().dispatch("extraction", NOW).fail_after_fencing(NOW)
    with pytest.raises(ValueError):
        value.dispatch("extraction", NOW)
    with pytest.raises(ValueError):
        value.settle("extraction", 1, NOW)
    with pytest.raises(ValueError):
        attempt().reconcile("extraction", 0, NOW)


@pytest.mark.parametrize("units", [-1, 11, True, 1.5, "1"])
def test_invalid_or_over_bound_usage_is_rejected(units: object) -> None:
    value = attempt().dispatch("extraction", NOW)
    with pytest.raises(ValueError):
        value.settle("extraction", units, NOW)  # type: ignore[arg-type]


def test_incomplete_result_or_wrong_owner_never_counts_success() -> None:
    value = attempt()
    with pytest.raises(ValueError):
        value.complete(result_for(value), NOW + timedelta(seconds=20))
    finished = run_stages(value)
    foreign = result_for(attempt(owner=OTHER))
    with pytest.raises(ValueError):
        finished.complete(foreign, NOW + timedelta(seconds=20))
    assert usage(finished).successful_reports == 0


def test_wrong_order_and_timestamp_are_rejected() -> None:
    with pytest.raises(ValueError):
        attempt().dispatch("synthesis", NOW)
    with pytest.raises(ValueError):
        attempt().dispatch("extraction", NOW - timedelta(seconds=1))
    with pytest.raises(ValueError):
        attempt().dispatch("extraction", NOW).settle(
            "extraction", 1, NOW - timedelta(seconds=1)
        )
    with pytest.raises(ValueError):
        attempt().dispatch("language", NOW)


def test_five_reserved_reports_prevent_sixth_before_dispatch() -> None:
    values = tuple(attempt(seed) for seed in range(1, 6))
    counted = usage(*values)
    ordinary = AccountProductPolicy(OWNER, False)
    assert counted.refusal(ordinary, LIMITS, attempt(6)) == "daily_reports"
    assert usage(*values[:4]).refusal(ordinary, LIMITS, attempt(6)) is None
    values = (*values[:4], values[4].fail_after_fencing(NOW))
    assert usage(*values).refusal(ordinary, LIMITS, attempt(6)) is None


def test_five_successes_remain_counted_after_reporting_day_completion() -> None:
    values = tuple(successful(attempt(seed)) for seed in range(1, 6))
    assert (
        usage(*values).refusal(AccountProductPolicy(OWNER, False), LIMITS, attempt(6))
        == "daily_reports"
    )


def test_paid_failures_exhaust_attempts_without_fabricating_success() -> None:
    failures = tuple(
        attempt(seed).dispatch("extraction", NOW).fail_after_fencing(NOW)
        for seed in range(1, 8)
    )
    counted = usage(*failures)
    assert counted.successful_reports == 0
    assert (
        counted.refusal(AccountProductPolicy(OWNER, False), LIMITS, attempt(8))
        == "daily_attempts"
    )


def test_projection_counts_pending_attempts_against_the_limit() -> None:
    values = tuple(attempt(seed, kind="translation") for seed in range(1, 8))
    counted = usage(*values)
    assert counted.paid_attempts == 0
    assert counted.reserved_attempts == 7
    assert (
        counted.refusal(
            AccountProductPolicy(OWNER, False), LIMITS, attempt(8, kind="translation")
        )
        == "daily_attempts"
    )


def test_risk_limit_uses_actual_plus_held_plus_new_full_bound() -> None:
    value = attempt().dispatch("extraction", NOW).settle("extraction", 5, NOW)
    constrained = DailyProductLimits(
        version=LIMITS.version,
        timezone="UTC",
        successful_reports=5,
        paid_attempts=7,
        risk_units=54,
    )
    counted = usage(value)
    assert (counted.spent_units, counted.held_units) == (5, 20)
    assert (
        counted.refusal(AccountProductPolicy(OWNER, False), constrained, attempt(2))
        == "daily_risk"
    )


def test_designated_exemption_uses_trusted_policy_not_enrollment_history() -> None:
    empty_limits = DailyProductLimits(
        version=LIMITS.version,
        timezone="UTC",
        successful_reports=0,
        paid_attempts=0,
        risk_units=0,
    )
    counted = usage()
    assert (
        counted.refusal(
            AccountProductPolicy(OWNER, True, True), empty_limits, attempt()
        )
        is None
    )
    assert (
        counted.refusal(
            AccountProductPolicy(OWNER, False, True), empty_limits, attempt()
        )
        == "daily_reports"
    )


def test_no_foreign_duplicate_or_wrong_day_snapshot_admission() -> None:
    with pytest.raises(ValueError):
        usage(attempt(), attempt())
    with pytest.raises(ValueError):
        usage(attempt(owner=OTHER))
    with pytest.raises(ValueError):
        usage().refusal(AccountProductPolicy(OTHER, False), LIMITS, attempt())
    with pytest.raises(ValueError):
        usage().refusal(
            AccountProductPolicy(OWNER, False),
            LIMITS,
            attempt(now=NOW + timedelta(days=1)),
        )


def test_limits_have_no_implicit_production_configuration() -> None:
    with pytest.raises(ValidationError):
        DailyProductLimits.model_validate({})
    with pytest.raises(ValidationError):
        DailyProductLimits.model_validate({**LIMITS.model_dump(), "risk_units": True})


@pytest.mark.parametrize("offset", [-8, -4, 8])
def test_non_utc_or_naive_clock_is_not_accepted(offset: int) -> None:
    from datetime import timezone

    with pytest.raises(ValueError):
        DailyWindow.containing(NOW.astimezone(timezone(timedelta(hours=offset))))
    with pytest.raises(ValueError):
        DailyWindow.containing(NOW.replace(tzinfo=None))


@pytest.mark.parametrize("position", range(5))
def test_failure_at_each_stage_preserves_charges_and_only_one_attempt(
    position: int,
) -> None:
    value = attempt(expanded=True)
    for index in range(position):
        name = value.stages[index].stage
        value = value.dispatch(name, NOW).settle(name, 1, NOW)
    name = value.stages[position].stage
    value = value.dispatch(name, NOW).fail_after_fencing(NOW)
    counted = usage(value)
    assert counted.paid_attempts == 1
    assert counted.successful_reports == counted.reserved_reports == 0
    assert (counted.spent_units, counted.held_units) == (position, 10)


def test_failure_cannot_backdate_a_confirmed_charge() -> None:
    value = (
        attempt()
        .dispatch("extraction", NOW)
        .settle("extraction", 2, NOW + timedelta(seconds=5))
    )
    with pytest.raises(ValueError):
        value.fail_after_fencing(NOW + timedelta(seconds=1))


def test_late_reconciliation_is_idempotent_and_never_becomes_success() -> None:
    value = attempt(kind="translation").dispatch("language", NOW)
    value = value.fail_after_fencing(NOW + timedelta(seconds=1))
    reconciled = value.reconcile("language", 4, NOW + timedelta(days=1))
    assert reconciled.stages[0].reconciled_at == NOW + timedelta(days=1)
    assert reconciled.reconcile("language", 4, NOW + timedelta(days=2)) == reconciled
    with pytest.raises(ValueError):
        reconciled.reconcile("language", 3, NOW + timedelta(days=2))
    with pytest.raises(ValueError):
        reconciled.complete(result_for(reconciled), NOW + timedelta(days=2))


def test_persisted_state_requires_explicit_reconciliation_and_fencing() -> None:
    value = attempt(kind="translation").dispatch("language", NOW)
    value = value.fail_after_fencing(NOW)
    with pytest.raises(ValueError):
        ProductAttempt.model_validate({**value.model_dump(), "closed_at": None})
    reconciled = value.reconcile("language", 1, NOW + timedelta(days=1))
    raw = reconciled.model_dump()
    raw["stages"][0]["reconciled_at"] = None
    with pytest.raises(ValueError):
        ProductAttempt.model_validate(raw)
    assert (
        ProductAttempt.model_validate_json(reconciled.model_dump_json()) == reconciled
    )


def test_malformed_plan_and_stale_policy_do_not_grant_admission() -> None:
    value = attempt()
    with pytest.raises(ValueError):
        ProductAttempt.model_validate(
            {**value.model_dump(), "stages": (value.stages[0], value.stages[0])}
        )
    stale = ProductAttempt.model_validate(
        {**value.model_dump(), "policy_version": "synthetic-previous-v1"}
    )
    with pytest.raises(ValueError):
        usage().refusal(AccountProductPolicy(OWNER, False), LIMITS, stale)
