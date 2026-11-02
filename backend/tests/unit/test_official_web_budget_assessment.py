"""Versioned conservative assessment; no supplier call or database mutation."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.research_reports.official_web_budget_assessment import (
    prepare_web_budget_assessment,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebCreditVerification,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_official_web_projection import NOW
    from test_official_web_reconciliation import journal, log_row, logs, verify
else:
    from tests.unit.test_official_web_projection import NOW
    from tests.unit.test_official_web_reconciliation import (
        journal,
        log_row,
        logs,
        verify,
    )


def fresh(
    *, success: bool = False, extract: bool = False
) -> OfficialWebCollectionRecord:
    old = journal(success=success, extract=extract)
    assert old.dispatched_at is not None and old.completed_at is not None
    assert old.observation is not None
    data = old.binding.model_dump(mode="json")
    data["supplier_quote"]["budget_accounting"] = "matched-log-full-reservation-v1"
    binding = OfficialWebCollectionBinding.model_validate_json(json.dumps(data))
    # Freeze the new quote before dispatch; never convert the historical journal.
    value = OfficialWebCollectionRecord(
        version="official-web-collection-record-v2",
        binding=binding,
        revision=1,
        state="reserved",
        updated_at=binding.created_at,
    ).dispatch(old.dispatched_at)
    value = value.observe(old.observation, old.completed_at)
    if old.snapshot is not None:
        return value.project(old.snapshot, old.completed_at)
    assert old.failure is not None
    return value.fail(old.failure, old.completed_at)


def credited(
    *, credits: int = 1, success: bool = False, extract: bool = False
) -> tuple[OfficialWebCollectionRecord, WebCreditVerification]:
    value = fresh(success=success, extract=extract)
    proof = verify(
        value,
        logs([log_row(endpoint="extract" if extract else "search", credits=credits)]),
    )
    return value.verify_credits(proof.evidence, proof.evidence.verified_at), proof


@pytest.mark.parametrize("credits", [0, 1])
@pytest.mark.parametrize("kind", ["search", "extract", "search-success"])
@pytest.mark.parametrize("delayed_log", [False, True])
def test_assessment_consumes_entire_quote_without_inventing_usd(
    credits: int,
    kind: str,
    delayed_log: bool,
) -> None:
    value = fresh(extract=kind == "extract", success=kind == "search-success")
    logged_at = NOW + timedelta(seconds=65 if delayed_log else 1)
    now = NOW + timedelta(seconds=66 if delayed_log else 4)
    proof = verify(
        value,
        logs(
            [
                log_row(
                    endpoint="extract" if kind == "extract" else "search",
                    credits=credits,
                    timestamp=logged_at.isoformat(),
                )
            ]
        ),
        at=now,
    )
    value = value.verify_credits(proof.evidence, now)
    before = canonical(value)
    assessment = prepare_web_budget_assessment(value, proof, now=now)
    after = value.assess_budget(assessment, now)
    reserve = value.binding.supplier_quote.reserve_usd_nano
    assert reserve == 100
    assert after.actual_usd_nano is None and after.money is None
    assert after.held_usd_nano == 0 and after.assessed_usd_nano == reserve
    assert after.held_credits == 0 and after.credits == value.credits
    assert after.failure == value.failure and after.snapshot == value.snapshot
    assert after.binding == value.binding and after.revision == value.revision + 1
    assert assessment.request_log_sha256 == proof.receipt.sha256
    assert assessment.log_response_sha256 == proof.log_response_sha256
    assert canonical(value) == before
    assert OfficialWebCollectionRecord.model_validate_json(canonical(after)) == after


def test_late_replay_preserves_first_assessment_and_original_clock() -> None:
    value, proof = credited()
    now = NOW + timedelta(days=2)
    assessment = prepare_web_budget_assessment(value, proof, now=now)
    after = value.assess_budget(assessment, now)
    later = now + timedelta(days=1)
    reread = replace(proof, log_response_sha256="d" * 64)
    assert prepare_web_budget_assessment(after, reread, now=later) == assessment
    assert after.assess_budget(assessment, later) is after
    assert after.binding.deadline_at == value.binding.deadline_at


@pytest.mark.parametrize("amount", [0, 50, 101])
def test_attributable_actual_reconciles_once_preserving_assessment(amount: int) -> None:
    value, proof = credited()
    now = NOW + timedelta(seconds=4)
    assessment = prepare_web_budget_assessment(value, proof, now=now)
    after = value.assess_budget(assessment, now)
    later = now + timedelta(days=2)
    money = WebMoneyEvidence(
        binding_sha256=value.binding.sha256,
        evidence_sha256="f" * 64,
        actual_usd_nano=amount,
        verified_at=later,
    )
    reconciled = after.verify_money(money, later)
    assert reconciled.budget_assessment == assessment
    assert reconciled.actual_usd_nano == amount
    assert reconciled.held_usd_nano == reconciled.assessed_usd_nano == 0
    assert reconciled.exceeded_quote is (amount > 100)
    assert reconciled.verify_money(money, later) is reconciled
    with pytest.raises(ValueError):
        reconciled.verify_money(money.model_copy(update={"actual_usd_nano": 49}), later)


def test_delayed_posting_keeps_earlier_verified_money_timestamp() -> None:
    value, proof = credited()
    assessment_at = NOW + timedelta(seconds=4)
    assessment = prepare_web_budget_assessment(value, proof, now=assessment_at)
    after = value.assess_budget(assessment, assessment_at)
    earlier = WebMoneyEvidence(
        binding_sha256=value.binding.sha256,
        evidence_sha256="e" * 64,
        actual_usd_nano=75,
        verified_at=NOW + timedelta(seconds=3),
    )
    reconciled = after.verify_money(earlier, NOW + timedelta(days=1))
    assert reconciled.money == earlier
    assert reconciled.budget_assessment == assessment
    assert reconciled.actual_usd_nano == 75
    assert reconciled.assessed_usd_nano == reconciled.held_usd_nano == 0


def test_historical_quote_is_not_opted_in_and_roundtrips_unchanged() -> None:
    old = journal()
    before = canonical(old)
    proof = verify(old, logs())
    old = old.verify_credits(proof.evidence, proof.evidence.verified_at)
    with pytest.raises(ValueError, match="exactly matched"):
        prepare_web_budget_assessment(old, proof, now=NOW + timedelta(seconds=4))
    assert old.actual_usd_nano is None and old.held_usd_nano == 100
    assert b"budget_accounting" not in before
    assert b"budget_assessment" not in before
    assert canonical(OfficialWebCollectionRecord.model_validate_json(before)) == before


@pytest.mark.parametrize(
    "fault", ["missing", "overage", "foreign", "unfinished", "known"]
)
def test_unmatched_unfinished_or_over_quote_calls_keep_original_accounting(
    fault: str,
) -> None:
    value, proof = credited(credits=2 if fault == "overage" else 1)
    if fault == "missing":
        value = fresh()
    elif fault == "foreign":
        proof = replace(
            proof,
            receipt=proof.receipt.model_copy(update={"account_sha256": "9" * 64}),
        )
    elif fault == "unfinished":
        data = value.model_dump()
        data.update(state="returned", failure=None, completed_at=None, revision=4)
        value = OfficialWebCollectionRecord.model_validate(data)
    elif fault == "known":
        value = value.verify_money(
            WebMoneyEvidence(
                binding_sha256=value.binding.sha256,
                evidence_sha256="e" * 64,
                actual_usd_nano=0,
                verified_at=NOW + timedelta(seconds=3),
            ),
            NOW + timedelta(seconds=3),
        )
    before = canonical(value)
    with pytest.raises(ValueError):
        prepare_web_budget_assessment(value, proof, now=NOW + timedelta(seconds=4))
    assert canonical(value) == before
    assert value.assessed_usd_nano == 0
    assert value.held_usd_nano == (0 if fault == "known" else 100)


@pytest.mark.parametrize(
    "field,changed",
    [
        ("binding_sha256", "a" * 64),
        ("quote_sha256", "a" * 64),
        ("request_log_sha256", "a" * 64),
        ("assessed_usd_nano", 99),
        ("assessed_at", NOW),
    ],
)
def test_assessment_cannot_change_binding_amount_or_verification_time(
    field: str,
    changed: Any,
) -> None:
    value, proof = credited()
    now = NOW + timedelta(seconds=4)
    assessment = prepare_web_budget_assessment(value, proof, now=now)
    with pytest.raises(ValueError):
        value.assess_budget(assessment.model_copy(update={field: changed}), now)
    assert value.held_usd_nano == 100 and value.actual_usd_nano is None


@pytest.mark.parametrize(
    "version",
    ["official-web-collection-record-v1", "official-web-collection-record-v2"],
)
def test_version_and_pre_dispatch_quote_must_agree(version: str) -> None:
    value = fresh() if version.endswith("v1") else journal()
    data = value.model_dump()
    data["version"] = version
    with pytest.raises(ValueError, match="version"):
        OfficialWebCollectionRecord.model_validate(data)
