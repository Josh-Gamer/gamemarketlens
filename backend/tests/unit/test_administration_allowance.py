"""Allowance changes cannot erase spent/held capacity or escape their UTC day."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from game_market_intel.administration_allowance import (
    AllowanceChange,
    AllowanceValues,
    preview_allowance,
)
from game_market_intel.daily_product_usage import DailyUsage, DailyWindow
from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.public_product_configuration import PUBLIC_DAILY_LIMITS

NOW = datetime(2026, 10, 10, 23, 59, 50, tzinfo=UTC)
OWNER = UUID(int=71)
ACCOUNT = AccountProductPolicy(OWNER, False)
USAGE = DailyUsage(
    owner_user_id=OWNER,
    window=DailyWindow.containing(NOW),
    successful_reports=2,
    reserved_reports=1,
    paid_attempts=4,
    reserved_attempts=1,
    spent_units=300_000_000,
    held_units=1_000_000_000,
)
CURRENT = AllowanceValues.from_limits(PUBLIC_DAILY_LIMITS)
CHANGE = AllowanceChange(
    request_id=UUID(int=80),
    target_user_id=OWNER,
    day=USAGE.window.day,
    policy_version=PUBLIC_DAILY_LIMITS.version,
    expected_revision=0,
    expected_usage=USAGE,
    values=AllowanceValues(
        successful_reports=6, paid_attempts=9, risk_units=11_000_000_000
    ),
    reason="approved_supplement",
)


def test_preview_preserves_commitments_and_expires_at_midnight() -> None:
    before = USAGE.model_dump_json()
    preview = preview_allowance(
        CHANGE,
        account=ACCOUNT,
        policy=PUBLIC_DAILY_LIMITS,
        usage=USAGE,
        current=CURRENT,
        revision=0,
        now=NOW,
    )
    assert preview.expires_at == NOW + timedelta(seconds=10)
    assert preview.previous == CURRENT
    assert preview.next_revision == 1
    assert preview.committed == AllowanceValues(
        successful_reports=3, paid_attempts=5, risk_units=1_300_000_000
    )
    assert preview.remaining == AllowanceValues(
        successful_reports=3, paid_attempts=4, risk_units=9_700_000_000
    )
    assert USAGE.model_dump_json() == before
    effective = preview.proposed.with_policy(PUBLIC_DAILY_LIMITS)
    assert effective.version == PUBLIC_DAILY_LIMITS.version
    assert effective.timezone == "UTC"


@pytest.mark.parametrize(
    "field,value",
    [("successful_reports", 2), ("paid_attempts", 4), ("risk_units", 1_299_999_999)],
)
def test_adjustment_cannot_remove_used_or_reserved_capacity(
    field: str, value: int
) -> None:
    changed = AllowanceChange.model_validate(
        {
            **CHANGE.model_dump(),
            "values": {**CHANGE.values.model_dump(), field: value},
        }
    )
    with pytest.raises(ValueError, match="consumed or reserved"):
        preview_allowance(
            changed,
            account=ACCOUNT,
            policy=PUBLIC_DAILY_LIMITS,
            usage=USAGE,
            current=CURRENT,
            revision=0,
            now=NOW,
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("expected_revision", 1),
        ("policy_version", "obsolete-v1"),
        ("expected_usage", {**USAGE.model_dump(), "paid_attempts": 3}),
    ],
)
def test_concurrent_usage_revision_and_policy_require_new_preview(
    field: str, value: object
) -> None:
    stale = AllowanceChange.model_validate({**CHANGE.model_dump(), field: value})
    with pytest.raises(ValueError, match="stale"):
        preview_allowance(
            stale,
            account=ACCOUNT,
            policy=PUBLIC_DAILY_LIMITS,
            usage=USAGE,
            current=CURRENT,
            revision=0,
            now=NOW,
        )


@pytest.mark.parametrize(
    "now", [USAGE.window.starts_at - timedelta(microseconds=1), USAGE.window.resets_at]
)
def test_preview_never_applies_to_a_different_day(now: datetime) -> None:
    with pytest.raises(ValueError, match="stale"):
        preview_allowance(
            CHANGE,
            account=ACCOUNT,
            policy=PUBLIC_DAILY_LIMITS,
            usage=USAGE,
            current=CURRENT,
            revision=0,
            now=now,
        )


def test_ordinary_enrolment_is_not_long_term_and_long_term_has_no_quota() -> None:
    with pytest.raises(ValueError, match="Long-term"):
        preview_allowance(
            CHANGE,
            account=AccountProductPolicy(OWNER, True),
            policy=PUBLIC_DAILY_LIMITS,
            usage=USAGE,
            current=CURRENT,
            revision=0,
            now=NOW,
        )
    preview = preview_allowance(
        CHANGE,
        account=AccountProductPolicy(OWNER, False, True),
        policy=PUBLIC_DAILY_LIMITS,
        usage=USAGE,
        current=CURRENT,
        revision=0,
        now=NOW,
    )
    assert preview.proposed == CHANGE.values


def test_other_owner_and_no_effect_are_rejected() -> None:
    with pytest.raises(ValueError, match="stale"):
        preview_allowance(
            CHANGE,
            account=AccountProductPolicy(UUID(int=72), False),
            policy=PUBLIC_DAILY_LIMITS,
            usage=USAGE,
            current=CURRENT,
            revision=0,
            now=NOW,
        )
    same = AllowanceChange.model_validate(
        {**CHANGE.model_dump(), "values": CURRENT.model_dump()}
    )
    with pytest.raises(ValueError, match="no effect"):
        preview_allowance(
            same,
            account=ACCOUNT,
            policy=PUBLIC_DAILY_LIMITS,
            usage=USAGE,
            current=CURRENT,
            revision=0,
            now=NOW,
        )
