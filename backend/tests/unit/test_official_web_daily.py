"""Same-request source/model accounting with synthetic immutable journals."""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.daily_product_source import (
    ProductSource,
    ProductSourceCharge,
    ProductSourceReceipt,
    ProductSourceReservation,
)
from game_market_intel.daily_product_usage import (
    DailyProductLimits,
    DailyUsage,
    DailyWindow,
    ProductAttempt,
    ProductStage,
    StageCharge,
    VerifiedProductResult,
)
from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebCreditEvidence,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.strategy_contract import fingerprint

if TYPE_CHECKING:
    from test_daily_product_usage import attempt as legacy_attempt
    from test_official_web_accounting import reserved
    from test_official_web_binding import binding
    from test_official_web_projection import NOW, discovery
else:
    from tests.unit.test_daily_product_usage import attempt as legacy_attempt
    from tests.unit.test_official_web_accounting import reserved
    from tests.unit.test_official_web_binding import binding
    from tests.unit.test_official_web_projection import NOW, discovery

NAMES: tuple[ProductStage, ...] = (
    "extraction",
    "synthesis",
    "news_research",
    "news_review",
    "strategic_synthesis",
    "strategic_review",
)


def product(*, zero: bool = False) -> ProductAttempt:
    quote = binding().supplier_quote
    if zero:
        quote = quote.model_validate(
            {
                **quote.model_dump(),
                "reserve_usd_nano": 0,
                "charge_basis": "verified-included-charge",
            }
        )
    sources: tuple[ProductSource, ...] = (
        "official_web_search",
        "official_web_extract",
    )
    reservations = tuple(
        ProductSourceReservation(
            source=name,
            quote_sha256=fingerprint(quote.model_dump(mode="json")),
            reserved_units=quote.reserve_usd_nano,
        )
        for name in sources
    )
    return ProductAttempt(
        owner_user_id=UUID(int=1),
        attempt_id=UUID(int=2),
        request_sha256="1" * 64,
        policy_version="synthetic-web-v1",
        kind="report",
        window=DailyWindow.containing(NOW),
        created_at=NOW,
        stages=tuple(
            StageCharge(stage=name, state="planned", reserved_units=10)
            for name in NAMES
        ),
        execution_budget=AutomaticProductBudget(
            version="automatic-product-v6",
            policy_revision=1,
            plan_sha256="2" * 64,
            profiles=1,
            histories=0,
            news_subjects=1,
            gamalytic_details=1,
            source_reservations=reservations,
        ),
        source_charges=tuple(ProductSourceCharge(reservation=r) for r in reservations),
    )


def extract() -> OfficialWebCollectionRecord:
    value = reserved(discovery().extraction((0,)))
    return value.model_validate(
        {
            **value.model_dump(),
            "binding": {**value.binding.model_dump(), "operation_id": UUID(int=8)},
        }
    )


def apply(
    value: ProductAttempt,
    journal: OfficialWebCollectionRecord,
    now: datetime | None = None,
) -> ProductAttempt:
    return apply_official_web_journal(
        value,
        journal,
        policy_sha256="3" * 64,
        now=now or journal.updated_at,
    )


def usage(value: ProductAttempt, now: datetime = NOW) -> DailyUsage:
    return DailyUsage.from_attempts(
        value.owner_user_id,
        DailyWindow.containing(now),
        (value,),
    )


def settled_sources(value: ProductAttempt) -> ProductAttempt:
    for journal in (reserved(), extract()):
        value = apply(value, journal)
        journal = journal.dispatch(NOW)
        value = apply(value, journal)
        journal = journal.fail("web_timeout", NOW)
        value = apply(value, journal)
        evidence = WebMoneyEvidence(
            binding_sha256=journal.binding.sha256,
            evidence_sha256="a" * 64,
            actual_usd_nano=40,
            verified_at=NOW,
        )
        value = apply(value, journal.verify_money(evidence, NOW))
    return value


def completed_models(value: ProductAttempt) -> ProductAttempt:
    for index, name in enumerate(NAMES):
        stamp = NOW + timedelta(seconds=2 * index + 1)
        value = value.dispatch(name, stamp).settle(name, 1, stamp)
    return value.bind_original(
        "report-000000000001", "a" * 64, NOW + timedelta(seconds=15)
    )


def result(value: ProductAttempt) -> VerifiedProductResult:
    return VerifiedProductResult(
        owner_user_id=value.owner_user_id,
        attempt_id=value.attempt_id,
        report_id="report-000000000001",
        content_sha256="a" * 64,
        verified_at=NOW + timedelta(seconds=20),
    )


def test_reservation_includes_sources_without_model_slots_or_extra_attempts() -> None:
    value = product()
    counted = usage(value)
    assert len(value.stages) == 6
    assert (counted.held_units, counted.paid_attempts, counted.reserved_attempts) == (
        260,
        0,
        1,
    )
    assert "source_charges" in value.model_dump()
    assert "source_charges" not in legacy_attempt().model_dump()
    assert value.model_validate_json(value.model_dump_json()) == value


def test_old_budget_bytes_and_deadline_unchanged() -> None:
    old = AutomaticProductBudget(
        version="automatic-product-v5",
        policy_revision=1,
        plan_sha256="2" * 64,
        profiles=1,
        histories=0,
        news_subjects=1,
        gamalytic_details=1,
    )
    assert "source_reservations" not in old.model_dump()
    current = product().execution_budget
    assert current is not None
    assert current.lease_seconds("report") == old.lease_seconds("report") + 270


@pytest.mark.parametrize("change", ("missing", "reordered", "extra", "wrong_cost"))
def test_frozen_inventory_cannot_omit_or_replace_source_risk(change: str) -> None:
    value = product()
    charges = value.source_charges
    if change == "missing":
        charges = charges[:1]
    elif change == "reordered":
        charges = tuple(reversed(charges))
    elif change == "extra":
        charges = (*charges, charges[0])
    else:
        altered = charges[0].reservation.model_validate(
            {
                **charges[0].reservation.model_dump(),
                "reserved_units": 99,
            }
        )
        charges = (ProductSourceCharge(reservation=altered), charges[1])
    with pytest.raises(ValueError):
        value.model_validate({**value.model_dump(), "source_charges": charges})


@pytest.mark.parametrize("risk, expected", ((259, "daily_risk"), (260, None)))
def test_personal_risk_accounts_for_web_before_admission(
    risk: int,
    expected: str | None,
) -> None:
    value = product()
    empty = DailyUsage.from_attempts(value.owner_user_id, value.window, ())
    limits = DailyProductLimits(
        version=value.policy_version,
        timezone="UTC",
        successful_reports=5,
        paid_attempts=8,
        risk_units=risk,
    )
    ordinary = AccountProductPolicy(value.owner_user_id, False)
    assert empty.refusal(ordinary, limits, value) == expected
    designated = AccountProductPolicy(value.owner_user_id, True)
    assert empty.refusal(designated, limits, value) is None


def test_two_sources_then_six_models_count_one_attempt_one_complete_report() -> None:
    value = settled_sources(product())
    assert (usage(value).paid_attempts, usage(value).spent_units) == (1, 80)
    value = completed_models(value)
    value = value.complete(result(value), result(value).verified_at)
    counted = usage(value)
    assert (
        counted.paid_attempts,
        counted.successful_reports,
        counted.spent_units,
        counted.held_units,
    ) == (1, 1, 86, 0)
    assert value.model_validate_json(value.model_dump_json()) == value


def test_valid_partial_result_never_becomes_full_success() -> None:
    value = settled_sources(product())
    value = value.dispatch("extraction", NOW).settle("extraction", 1, NOW)
    value = value.dispatch("synthesis", NOW).settle("synthesis", 1, NOW)
    value = value.bind_original("report-000000000001", "a" * 64, NOW)
    value = value.fail_after_fencing(NOW)
    assert value.original is not None
    assert (
        usage(value).paid_attempts,
        usage(value).successful_reports,
        usage(value).spent_units,
    ) == (1, 0, 82)
    with pytest.raises(ValueError):
        value.complete(result(value), result(value).verified_at)


def test_unknown_source_fee_and_late_receipt_keep_original_day() -> None:
    journal = reserved()
    value = apply(product(), journal)
    journal = journal.dispatch(NOW)
    value = apply(value, journal).fail_after_fencing(NOW)
    assert usage(value).paid_attempts == 1
    assert value.held_units == 100 and value.spent_units == 0
    later = NOW + timedelta(days=2)
    assert usage(value, later).held_units == 0
    evidence = WebMoneyEvidence(
        binding_sha256=journal.binding.sha256,
        evidence_sha256="a" * 64,
        actual_usd_nano=150,
        verified_at=later,
    )
    journal = journal.verify_money(evidence, later)
    after = apply(value, journal)
    assert (after.held_units, after.spent_units) == (0, 150)
    assert after.closed_at == NOW and after.result is None
    assert usage(after).paid_attempts == 1
    assert apply(after, journal) == after


def test_no_dispatch_failure_and_registered_unknown_are_distinct() -> None:
    unused = product().fail_after_fencing(NOW)
    assert (unused.held_units, usage(unused).paid_attempts) == (0, 0)
    journal = reserved()
    pending = apply(product(), journal).fail_after_fencing(NOW)
    assert pending.held_units == 100
    assert usage(pending).paid_attempts == 0
    released = journal.release("cancelled_before_dispatch", NOW)
    released_product = apply(pending, released)
    assert released_product.held_units == 0
    assert usage(released_product).paid_attempts == 0


def test_zero_quote_and_zero_credit_do_not_create_a_zero_money_settlement() -> None:
    value = product(zero=True)
    journal = reserved()
    quote = journal.binding.supplier_quote.model_validate(
        {
            **journal.binding.supplier_quote.model_dump(),
            "reserve_usd_nano": 0,
            "charge_basis": "verified-included-charge",
        }
    )
    journal = journal.model_validate(
        {
            **journal.model_dump(),
            "binding": {**journal.binding.model_dump(), "supplier_quote": quote},
        }
    )
    value = apply(value, journal)
    journal = journal.dispatch(NOW)
    value = apply(value, journal)
    credit = WebCreditEvidence(
        binding_sha256=journal.binding.sha256,
        evidence_sha256="b" * 64,
        charged_credits=Decimal(0),
        verified_at=NOW,
    )
    value = apply(value, journal.verify_credits(credit, NOW))
    receipt = value.source_charges[0].receipt
    assert receipt is not None and receipt.money is None
    assert value.source_charges[0].resolved is False
    assert usage(value).paid_attempts == 1


@pytest.mark.parametrize(
    "field",
    (
        "owner_user_id",
        "attempt_id",
        "request_sha256",
        "parent_execution_sha256",
        "policy_sha256",
    ),
)
def test_foreign_journal_is_not_projected(field: str) -> None:
    journal = reserved()
    changed = UUID(int=9) if field.endswith("_id") else "9" * 64
    journal = journal.model_validate(
        {
            **journal.model_dump(),
            "binding": {**journal.binding.model_dump(), field: changed},
        }
    )
    with pytest.raises(ValueError, match="frozen product"):
        apply(product(), journal)


def test_quote_replacement_and_unbound_source_are_refused() -> None:
    journal = reserved()
    quote = journal.binding.supplier_quote.model_validate(
        {
            **journal.binding.supplier_quote.model_dump(),
            "pricing_evidence_sha256": "9" * 64,
        }
    )
    changed = journal.model_validate(
        {
            **journal.model_dump(),
            "binding": {**journal.binding.model_dump(), "supplier_quote": quote},
        }
    )
    with pytest.raises(ValueError, match="admitted source quote"):
        apply(product(), changed)
    with pytest.raises(ValueError, match="frozen product"):
        apply(legacy_attempt(), journal)


def test_replay_and_restart_do_not_double_count_or_skip_journal_events() -> None:
    journal = reserved()
    value = apply(product(), journal)
    assert apply(value, journal) == value
    sent = journal.dispatch(NOW)
    with pytest.raises(ValueError, match="registration"):
        apply(product(), sent)
    with pytest.raises(ValueError, match="retained journal"):
        apply(value, sent.fail("web_timeout", NOW))
    restarted = value.model_validate_json(value.model_dump_json())
    restarted = apply(restarted, sent)
    assert usage(restarted).paid_attempts == 1
    assert apply(restarted, sent) == restarted
    with pytest.raises(ValueError, match="retained journal"):
        apply(restarted, journal)


def test_closed_or_expired_product_cannot_start_a_new_source() -> None:
    with pytest.raises(ValueError, match="Closed product"):
        apply(product().fail_after_fencing(NOW), reserved())
    with pytest.raises(ValueError, match="lease"):
        apply(product(), reserved(), product().expires_at)


def test_receipt_cannot_regress_from_response_to_dispatch() -> None:
    journal = reserved()
    value = apply(product(), journal)
    value = apply(value, journal.dispatch(NOW))
    charge = value.source_charges[0]
    receipt = charge.receipt
    assert receipt is not None
    returned = receipt.model_validate(
        {
            **receipt.model_dump(),
            "state": "returned",
            "revision": 3,
            "journal_sha256": "8" * 64,
        }
    )
    charge = charge.observe(returned)
    regressed = returned.model_validate(
        {
            **returned.model_dump(),
            "state": "dispatched",
            "revision": 4,
            "journal_sha256": "9" * 64,
        }
    )
    with pytest.raises(ValueError, match="retained journal"):
        charge.observe(regressed)


def test_late_fee_verification_cannot_backdate_complete_success() -> None:
    value = product()
    later = NOW + timedelta(seconds=21)
    for journal in (reserved(), extract()):
        value = apply(value, journal)
        journal = journal.dispatch(NOW)
        value = apply(value, journal)
        journal = journal.fail("web_timeout", NOW)
        value = apply(value, journal)
        evidence = WebMoneyEvidence(
            binding_sha256=journal.binding.sha256,
            evidence_sha256="a" * 64,
            actual_usd_nano=40,
            verified_at=later,
        )
        value = apply(value, journal.verify_money(evidence, later))
    value = completed_models(value)
    assert usage(value).successful_reports == 0
    with pytest.raises(ValueError, match="complete bound stages"):
        value.complete(result(value), later)
    verified = result(value).model_validate(
        {**result(value).model_dump(), "verified_at": later}
    )
    complete = value.complete(verified, later)
    assert usage(complete).successful_reports == 1


def test_closed_product_accepts_only_preclosure_dispatch_receipt() -> None:
    journal = reserved()
    value = apply(product(), journal).fail_after_fencing(NOW)
    late = NOW + timedelta(seconds=1)
    with pytest.raises(ValueError, match="product window"):
        apply(value, journal.dispatch(late))
    recovered = apply(value, journal.dispatch(NOW), late)
    assert recovered.closed_at == NOW and recovered.result is None
    assert usage(recovered).paid_attempts == 1
    assert recovered.held_units == 100


@pytest.mark.parametrize(
    "field", ("money", "dispatched_at", "completed_at", "revision")
)
def test_missing_persisted_fields_are_not_default_zero(field: str) -> None:
    value = apply(product(), reserved())
    receipt = value.source_charges[0].receipt
    assert receipt is not None
    raw = receipt.model_dump()
    del raw[field]
    with pytest.raises(ValueError):
        ProductSourceReceipt.model_validate(raw)


@pytest.mark.parametrize("zero", [False, True])
def test_verified_success_releases_only_never_registered_sources(zero: bool) -> None:
    value = completed_models(product(zero=zero))
    before = usage(value)
    verified = result(value)
    complete = value.complete(verified, verified.verified_at)
    assert complete.original == value.original and complete.stages == value.stages
    assert complete.result == verified
    assert complete.complete(verified, verified.verified_at) == complete
    assert all(
        charge.receipt is None and charge.cancelled_at == complete.closed_at
        for charge in complete.source_charges
    )
    after = usage(complete)
    assert (after.paid_attempts, after.successful_reports) == (1, 1)
    assert after.spent_units == before.spent_units == 6
    assert after.assessed_units == before.assessed_units == 0
    assert after.held_units == 0
    assert complete.model_validate_json(complete.model_dump_json()) == complete
    if not zero:
        with pytest.raises(ValueError, match="Closed product cannot register"):
            apply(complete, reserved())


def test_unused_sources_cannot_make_unfinished_models_successful() -> None:
    value = product().dispatch("extraction", NOW).settle("extraction", 1, NOW)
    with pytest.raises(ValueError):
        value.complete(result(value), result(value).verified_at)
    assert value.result is None and usage(value).successful_reports == 0
    assert all(charge.cancelled_at is None for charge in value.source_charges)


@pytest.mark.parametrize("state", ["reserved", "dispatched", "unknown"])
def test_registered_source_or_unknown_money_cannot_be_a_complete_success(
    state: str,
) -> None:
    value = completed_models(product())
    journal = reserved()
    value = apply(value, journal)
    if state != "reserved":
        journal = journal.dispatch(NOW)
        value = apply(value, journal)
    if state == "unknown":
        journal = journal.fail("web_timeout", NOW)
        value = apply(value, journal)
    before = usage(value)
    with pytest.raises(ValueError):
        value.complete(result(value), result(value).verified_at)
    assert usage(value) == before and value.result is None
    assert value.source_charges[0].receipt is not None
    assert value.source_charges[0].cancelled_at is None
