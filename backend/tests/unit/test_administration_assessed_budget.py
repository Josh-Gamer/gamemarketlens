"""Versioned management budgets and allowance changes conserve assessed spending."""

from typing import Any

import pytest
from pydantic import ValidationError
from test_administration_admission_state import ADMISSION, WINDOW
from test_administration_allowance import ACCOUNT, CHANGE, CURRENT, USAGE
from test_administration_allowance import NOW as ALLOWANCE_NOW

from game_market_intel.administration_admission_state import IncidentAdmissionState
from game_market_intel.administration_allowance import (
    AllowanceChange,
    preview_allowance,
)
from game_market_intel.public_product_configuration import PUBLIC_DAILY_LIMITS
from game_market_intel.storage.postgresql import administration_admission_schema as old
from game_market_intel.storage.postgresql import (
    administration_allowance_schema as quota,
)
from game_market_intel.storage.postgresql import official_web_budget_admission as sql
from game_market_intel.storage.postgresql.event_product_transforms import TRANSFORMS


def snapshot(amount: int = 100) -> dict[str, Any]:
    raw = ADMISSION.model_dump()
    raw["budget_accounting_version"] = "separate-assessed-v1"
    for key in ("owner_budget", "platform_budget"):
        raw[key]["assessed_units"] = amount
    raw["daily"]["assessed_units"] = amount
    raw["daily"]["usage"] = dict(
        owner_user_id=ADMISSION.owner_user_id,
        window=WINDOW,
        successful_reports=0,
        reserved_reports=0,
        paid_attempts=1,
        reserved_attempts=0,
        spent_units=0,
        held_units=0,
        assessed_units=amount,
    )
    return raw


@pytest.mark.parametrize("amount", [0, 100])
def test_versioned_projection_separates_actual_held_and_assessed(amount: int) -> None:
    value = IncidentAdmissionState.model_validate(snapshot(amount))
    assert value.owner_budget is not None and value.platform_budget is not None
    assert value.owner_budget.assessed_units == amount
    assert value.owner_budget.spent_units == 10
    assert value.owner_budget.held_units == 500
    assert value.daily.assessed_units == amount and not value.dispatch_authorized
    assert "assessed_units" in value.model_dump()["daily"]
    assert "budget_accounting_version" not in ADMISSION.model_dump()
    assert "assessed_units" not in ADMISSION.model_dump()["owner_budget"]


@pytest.mark.parametrize(
    "fault",
    [
        "owner_missing",
        "platform_missing",
        "daily_missing",
        "daily_mismatch",
        "version_missing",
        "version_unknown",
        "owner_over_limit",
        "platform_over_limit",
        "boolean_money",
        "absent_daily",
    ],
)
def test_new_snapshot_cannot_silently_drop_an_assessment(fault: str) -> None:
    raw = snapshot()
    if fault.endswith("_missing") and fault != "version_missing":
        key = fault.removesuffix("_missing")
        raw[
            {"owner": "owner_budget", "platform": "platform_budget", "daily": "daily"}[
                key
            ]
        ].pop("assessed_units")
    elif fault == "daily_mismatch":
        raw["daily"]["assessed_units"] = 0
    elif fault == "version_missing":
        raw.pop("budget_accounting_version")
    elif fault == "version_unknown":
        raw["budget_accounting_version"] = "unknown-v1"
    elif fault.endswith("_over_limit"):
        raw[fault.removesuffix("_over_limit") + "_budget"]["limit_units"] = 609
    elif fault == "boolean_money":
        raw["owner_budget"]["assessed_units"] = True
    else:
        raw["daily"]["usage"] = None
    with pytest.raises(ValidationError):
        IncidentAdmissionState.model_validate(raw)


def test_allowance_cannot_remove_assessed_consumption() -> None:
    usage = USAGE.model_copy(update={"assessed_units": 8_000_000})
    change = AllowanceChange.model_validate(
        {
            **CHANGE.model_dump(),
            "expected_usage": usage,
            "values": {**CHANGE.values.model_dump(), "risk_units": 1_307_999_999},
        }
    )
    with pytest.raises(ValueError, match="consumed or reserved"):
        preview_allowance(
            change,
            account=ACCOUNT,
            policy=PUBLIC_DAILY_LIMITS,
            usage=usage,
            current=CURRENT,
            revision=0,
            now=ALLOWANCE_NOW,
        )
    accepted = change.model_copy(
        update={
            "values": change.values.model_copy(update={"risk_units": 1_308_000_000})
        }
    )
    result = preview_allowance(
        accepted,
        account=ACCOUNT,
        policy=PUBLIC_DAILY_LIMITS,
        usage=usage,
        current=CURRENT,
        revision=0,
        now=ALLOWANCE_NOW,
    )
    assert result.committed.risk_units == 1_308_000_000
    assert result.remaining.risk_units == 0
    assert result.committed.paid_attempts == 5


@pytest.mark.parametrize(
    "signature,previous",
    [
        (sql.ADMISSION_SIGNATURE, old.READ),
        (sql.ALLOWANCE_SIGNATURE, quota.APPLY),
    ],
)
def test_exact_successors_keep_identity_and_reject_reinstallation(
    signature: str,
    previous: str,
) -> None:
    after = TRANSFORMS[signature](previous)
    assert "assessed_units" in after
    assert (
        "gmi.administration_guard" in after
        or "gmi.administration_allowance_lock" in after
    )
    assert "assessed_units" not in previous
    with pytest.raises(ValueError):
        TRANSFORMS[signature](after)
