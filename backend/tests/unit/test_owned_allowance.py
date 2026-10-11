"""Admission consumes the exact owner/day projection and never hides failures."""

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock

import pytest
from sqlalchemy.orm import Session

from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
    PRODUCT_EXECUTION_CONTRACTS,
)
from game_market_intel.storage.postgresql.owned_allowance import (
    ADMINISTRATION_SECURITY_CONTRACT,
    ALLOWANCE_SECURITY_CONTRACTS,
    OwnedDailyAllowance,
    effective_daily_limits,
)

if TYPE_CHECKING:
    from test_administration_allowance_projection import RECEIPT, STATE
else:
    from tests.unit.test_administration_allowance_projection import RECEIPT, STATE

BASE = STATE.policy
CHANGED = RECEIPT.proposed.with_policy(BASE)
VALUE = OwnedDailyAllowance(
    owner_user_id=STATE.target_user_id,
    day=STATE.day,
    policy_version=BASE.version,
    revision=RECEIPT.next_revision,
    limits=CHANGED,
)


def read(session: Session, profile: str = ADMINISTRATION_SECURITY_CONTRACT) -> Any:
    return effective_daily_limits(
        session, STATE.target_user_id, STATE.usage.window, BASE, profile
    )


@pytest.mark.parametrize("profile", sorted(ALLOWANCE_SECURITY_CONTRACTS))
def test_valid_projection_uses_changed_limits_with_original_policy_version(
    profile: str,
) -> None:
    session = Mock(spec=Session)
    session.scalar.return_value = VALUE.model_dump(mode="json")
    assert read(session, profile) == CHANGED
    assert session.scalar.call_args.args[1] == {
        "owner": STATE.target_user_id,
        "day": STATE.day,
        "policy": BASE.version,
    }


@pytest.mark.parametrize(
    "profile",
    sorted(PRODUCT_EXECUTION_CONTRACTS - ALLOWANCE_SECURITY_CONTRACTS),
)
def test_predecessor_does_not_query_absent_allowance_objects(profile: str) -> None:
    session = Mock(spec=Session)
    assert read(session, profile) == BASE
    session.scalar.assert_not_called()


@pytest.mark.parametrize("profile", ["", "unknown", "gml-security-v99-future"])
def test_unknown_profile_is_not_treated_as_predecessor(profile: str) -> None:
    session = Mock(spec=Session)
    with pytest.raises(PersistenceValidationError):
        read(session, profile)
    session.scalar.assert_not_called()


@pytest.mark.parametrize(
    "replacement",
    [
        {"owner_user_id": "00000000-0000-0000-0000-000000000000"},
        {"day": (STATE.day + timedelta(days=1)).isoformat()},
        {"policy_version": "changed"},
        {"revision": -1},
        {"revision": True},
        {"revision": 0},
        {"limits": {**CHANGED.model_dump(), "version": "other"}},
        {"limits": {**CHANGED.model_dump(), "risk_units": -1}},
        {"limits": {**CHANGED.model_dump(), "paid_attempts": "9"}},
        {"private_body": "not a public field"},
    ],
)
def test_mismatched_or_malformed_projection_cannot_fall_back(
    replacement: dict[str, Any],
) -> None:
    session = Mock(spec=Session)
    session.scalar.return_value = {**VALUE.model_dump(mode="json"), **replacement}
    with pytest.raises(PersistenceValidationError):
        read(session)
    session.scalar.assert_called_once()


@pytest.mark.parametrize("raw", [None, [], {}, "not-json"])
def test_absent_projection_is_not_an_unconfigured_policy(raw: object) -> None:
    session = Mock(spec=Session)
    session.scalar.return_value = raw
    with pytest.raises(PersistenceValidationError):
        read(session)


def test_zero_revision_requires_exact_base_policy() -> None:
    session = Mock(spec=Session)
    session.scalar.return_value = VALUE.model_copy(
        update={"revision": 0, "limits": BASE}
    ).model_dump(mode="json")
    assert read(session) == BASE


def test_read_failure_propagates_without_fallback_or_retry() -> None:
    session = Mock(spec=Session)
    session.scalar.side_effect = TimeoutError("Synthetic allowance read timeout")
    with pytest.raises(TimeoutError):
        read(session)
    session.scalar.assert_called_once()
