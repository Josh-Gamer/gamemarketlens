"""Budget assessments remain charges, never fabricated actual USD or success."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.daily_product_source import ProductSourceCharge
from game_market_intel.daily_product_usage import DailyProductLimits, ProductAttempt
from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_budget_assessment import (
    prepare_web_budget_assessment,
)
from game_market_intel.research_reports.strategy_contract import fingerprint

if TYPE_CHECKING:
    from test_official_web_budget_assessment import fresh
    from test_official_web_daily import apply, completed_models, product, result, usage
    from test_official_web_projection import NOW
    from test_official_web_reconciliation import log_row, logs, verify
else:
    from tests.unit.test_official_web_budget_assessment import fresh
    from tests.unit.test_official_web_daily import (
        apply,
        completed_models,
        product,
        result,
        usage,
    )
    from tests.unit.test_official_web_projection import NOW
    from tests.unit.test_official_web_reconciliation import log_row, logs, verify


def admitted() -> ProductAttempt:
    value = product()
    assert isinstance(value.execution_budget, AutomaticProductBudget)
    quote = fresh().binding.supplier_quote
    reservations = tuple(
        item.model_validate(
            {
                **item.model_dump(),
                "quote_sha256": fingerprint(quote.model_dump(mode="json")),
            }
        )
        for item in value.execution_budget.source_reservations
    )
    budget = value.execution_budget.model_validate(
        {**value.execution_budget.model_dump(), "source_reservations": reservations}
    )
    return value.model_validate(
        {
            **value.model_dump(),
            "execution_budget": budget,
            "source_charges": tuple(
                ProductSourceCharge(reservation=item) for item in reservations
            ),
        }
    )


def source(
    value: ProductAttempt, *, extract: bool = False, assess: bool = True
) -> tuple[ProductAttempt, OfficialWebCollectionRecord]:
    saved = fresh(extract=extract)
    binding = saved.binding
    if extract:
        binding = binding.model_validate(
            {**binding.model_dump(), "operation_id": UUID(int=8)}
        )
    journal = OfficialWebCollectionRecord(
        version=saved.version,
        binding=binding,
        state="reserved",
        revision=1,
        updated_at=binding.created_at,
    )
    value = apply(value, journal)
    journal = journal.dispatch(NOW)
    value = apply(value, journal)
    assert saved.observation is not None and saved.completed_at is not None
    journal = journal.observe(saved.observation, saved.completed_at)
    value = apply(value, journal)
    assert saved.failure is not None
    journal = journal.fail(saved.failure, saved.completed_at)
    value = apply(value, journal)
    proof = verify(
        journal, logs([log_row(endpoint="extract" if extract else "search")])
    )
    journal = journal.verify_credits(proof.evidence, proof.evidence.verified_at)
    value = apply(value, journal)
    if assess:
        now = NOW + timedelta(seconds=4)
        assessment = prepare_web_budget_assessment(journal, proof, now=now)
        journal = journal.assess_budget(assessment, now)
        value = apply(value, journal)
    return value, journal


def both() -> tuple[ProductAttempt, OfficialWebCollectionRecord]:
    value, _ = source(admitted())
    return source(value, extract=True)


def test_assessment_moves_risk_without_refunding_budget_or_counting_stages() -> None:
    value = admitted()
    assert value.held_units == 260
    value, journal = source(value)
    first = usage(value)
    assert (first.held_units, first.assessed_units, first.spent_units) == (160, 100, 0)
    assert (first.paid_attempts, first.successful_reports) == (1, 0)
    assert journal.money is None
    value, _ = source(value, extract=True)
    second = usage(value)
    assert (second.held_units, second.assessed_units, second.spent_units) == (
        60,
        200,
        0,
    )
    assert (second.paid_attempts, second.successful_reports) == (1, 0)
    assert value.model_validate_json(value.model_dump_json()) == value


@pytest.mark.parametrize("risk,expected", [(519, "daily_risk"), (520, None)])
def test_risk_admission_retains_full_assessed_amount(
    risk: int, expected: str | None
) -> None:
    value, _ = both()
    next_request = admitted()
    limits = DailyProductLimits(
        version=value.policy_version,
        timezone="UTC",
        successful_reports=5,
        paid_attempts=8,
        risk_units=risk,
    )
    account = AccountProductPolicy(value.owner_user_id, False)
    assert usage(value).refusal(account, limits, next_request) == expected


@pytest.mark.parametrize("actual", [0, 40, 101])
def test_late_actual_replaces_current_assessment_without_recounting_success(
    actual: int,
) -> None:
    value, journal = both()
    value = completed_models(value)
    value = value.complete(result(value), result(value).verified_at)
    assert (
        usage(value).successful_reports,
        value.spent_units,
        value.assessed_units,
    ) == (1, 6, 200)
    original_assessment = journal.budget_assessment
    later = NOW + timedelta(days=2)
    evidence = WebMoneyEvidence(
        binding_sha256=journal.binding.sha256,
        evidence_sha256="f" * 64,
        actual_usd_nano=actual,
        verified_at=later,
    )
    updated = journal.verify_money(evidence, later)
    after = apply(value, updated)
    daily = usage(after)
    assert (daily.paid_attempts, daily.successful_reports) == (1, 1)
    assert (daily.spent_units, daily.assessed_units, daily.held_units) == (
        6 + actual,
        100,
        0,
    )
    assert after.result == value.result and after.closed_at == value.closed_at
    assert updated.budget_assessment == original_assessment
    assert updated.exceeded_quote is (actual > 100)
    assert usage(after, later).spent_units == usage(after, later).assessed_units == 0
    assert apply(after, updated) == after


def test_late_assessment_cannot_turn_partial_into_complete_success() -> None:
    value, journal = source(admitted(), assess=False)
    value = value.dispatch("extraction", NOW).settle("extraction", 1, NOW)
    value = value.dispatch("synthesis", NOW).settle("synthesis", 1, NOW)
    value = value.bind_original(
        "report-000000000001", "a" * 64, NOW + timedelta(seconds=5)
    )
    value = value.fail_after_fencing(NOW + timedelta(seconds=6))
    assert (value.held_units, value.assessed_units, value.spent_units) == (100, 0, 2)
    later = NOW + timedelta(days=2)
    proof = verify(journal, logs(), at=later)
    assessment = prepare_web_budget_assessment(journal, proof, now=later)
    updated = journal.assess_budget(assessment, later)
    after = apply(value, updated)
    assert (after.held_units, after.assessed_units, after.spent_units) == (0, 100, 2)
    assert after.original == value.original and after.result is None
    assert usage(after).successful_reports == 0 and usage(after).paid_attempts == 1
    assert after.closed_at == value.closed_at
    with pytest.raises(ValueError):
        after.complete(result(after), result(after).verified_at)


def test_known_credits_without_assessment_do_not_release_dollar_hold() -> None:
    value, journal = source(admitted(), assess=False)
    assert journal.credits is not None and journal.money is None
    charge = value.source_charges[0]
    assert charge.resolved is False
    assert (charge.held_units, charge.assessed_units, charge.spent_units) == (100, 0, 0)


def test_unused_failure_neither_assesses_nor_counts_a_paid_request() -> None:
    value = admitted().fail_after_fencing(NOW)
    daily = usage(value)
    assert (daily.spent_units, daily.assessed_units, daily.held_units) == (0, 0, 0)
    assert daily.paid_attempts == daily.successful_reports == 0


@pytest.mark.parametrize(
    "field,value", [("quote_sha256", "9" * 64), ("assessed_usd_nano", 99)]
)
def test_projected_assessment_cannot_replace_admitted_quote(
    field: str, value: object
) -> None:
    charged, _ = source(admitted())
    data = charged.model_dump()
    data["source_charges"][0]["receipt"]["budget_assessment"][field] = value
    with pytest.raises(ValueError, match="admitted quote"):
        ProductAttempt.model_validate(data)


def test_assessment_cannot_be_removed_from_a_later_source_receipt() -> None:
    value, _ = source(admitted())
    charge = value.source_charges[0]
    assert charge.receipt is not None
    data = charge.receipt.model_dump()
    data.pop("budget_assessment")
    data["revision"] += 1
    data["journal_sha256"] = "e" * 64
    with pytest.raises(ValueError, match="retained journal"):
        charge.observe(charge.receipt.model_validate(data))


def test_legacy_usage_and_receipt_bytes_do_not_gain_zero_assessment_fields() -> None:
    value = product()
    assert "assessed_units" not in usage(value).model_dump()
    assert "budget_assessment" not in value.model_dump_json()
