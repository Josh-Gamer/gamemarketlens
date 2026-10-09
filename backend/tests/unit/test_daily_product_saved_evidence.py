"""Product success needs an immutable saved original and honest language evidence."""

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    VerifiedOriginalLanguage,
)

if TYPE_CHECKING:
    from test_daily_product_usage import NOW, attempt, result_for, run_stages, usage
else:
    from tests.unit.test_daily_product_usage import (
        NOW,
        attempt,
        result_for,
        run_stages,
        usage,
    )


def root() -> ProductAttempt:
    value = attempt()
    for stage in ("extraction", "synthesis"):
        value = value.dispatch(stage, NOW).settle(stage, 1, NOW)
    return value.bind_original("report-000000000001", "a" * 64, NOW)


def evidence(value: ProductAttempt) -> VerifiedOriginalLanguage:
    assert value.original is not None
    return VerifiedOriginalLanguage(
        original=value.original, language="en", verified_at=NOW
    )


def test_original_saved_is_not_complete_research() -> None:
    value = root()
    assert value.original is not None and value.result is None
    assert usage(value).successful_reports == 0
    assert usage(value).reserved_reports == 1
    with pytest.raises(ValueError):
        value.complete(result_for(value), NOW + timedelta(seconds=20))


def test_all_model_stages_without_saved_binding_still_cannot_succeed() -> None:
    value = run_stages(attempt())
    with pytest.raises(ValueError):
        value.complete(result_for(value), NOW + timedelta(seconds=20))


def test_native_language_is_evidence_not_a_zero_cost_model_call() -> None:
    value = root()
    receipt = evidence(value)
    value = value.accept_original_language(receipt)
    language = value.stages[-1]
    assert language.state == "native_language"
    assert language.execution is None
    assert language.actual_units is None
    assert language.dispatched_at is None
    assert language.settled_at is None
    assert (value.held_units, value.spent_units) == (0, 2)
    assert value.accept_original_language(receipt) == value
    result = result_for(value)
    closed = value.complete(result, result.verified_at)
    assert usage(closed).successful_reports == 1
    assert usage(closed).paid_attempts == 1


def test_original_binding_cannot_change_report_or_hash() -> None:
    value = root()
    assert value.original is not None
    assert (
        value.bind_original(
            value.original.report_id, "a" * 64, NOW + timedelta(seconds=1)
        )
        == value
    )
    for report, digest in (
        ("report-000000000002", "a" * 64),
        ("report-000000000001", "b" * 64),
    ):
        with pytest.raises(ValueError):
            value.bind_original(report, digest, NOW)
    with pytest.raises(ValueError):
        attempt().bind_original("report-000000000001", "a" * 64, NOW)


def test_native_evidence_for_different_original_or_early_stage_is_refused() -> None:
    value = root()
    assert value.original is not None
    wrong = evidence(value).model_copy(
        update={
            "original": value.original.model_copy(update={"content_sha256": "b" * 64})
        }
    )
    with pytest.raises(ValueError):
        value.accept_original_language(wrong)
    expanded = attempt(expanded=True)
    for stage in ("extraction", "synthesis"):
        expanded = expanded.dispatch(stage, NOW).settle(stage, 1, NOW)
    expanded = expanded.bind_original("report-000000000001", "a" * 64, NOW)
    with pytest.raises(ValueError):
        expanded.accept_original_language(evidence(expanded))


def test_native_language_cannot_erase_dispatched_or_failed_work() -> None:
    value = root()
    for blocked in (
        value.dispatch("language", NOW),
        value.fail_after_fencing(NOW),
        value.dispatch("language", NOW).fail_after_fencing(NOW),
    ):
        with pytest.raises(ValueError):
            blocked.accept_original_language(evidence(value))


def test_completion_cannot_substitute_a_different_saved_original() -> None:
    value = root().accept_original_language(evidence(root()))
    for changes in ({"report_id": "report-000000000002"}, {"content_sha256": "b" * 64}):
        result = result_for(value).model_copy(update=changes)
        with pytest.raises(ValueError):
            value.complete(result, result.verified_at)


def test_native_receipt_survives_fenced_failure_without_new_money_or_success() -> None:
    value = root().accept_original_language(evidence(root()))
    closed = value.fail_after_fencing(NOW + timedelta(seconds=1))
    assert closed.stages[-1] == value.stages[-1]
    assert closed.original == value.original and closed.result is None
    assert (closed.held_units, closed.spent_units) == (0, 2)
    assert usage(closed).successful_reports == 0
