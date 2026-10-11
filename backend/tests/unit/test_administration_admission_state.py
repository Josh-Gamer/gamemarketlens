"""Admission snapshots cannot authorize dispatch or erase held financial risk."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.administration_admission_state import IncidentAdmissionState
from game_market_intel.administration_operation_state import IncidentStateQuery
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import DailyWindow
from game_market_intel.storage.persistence_errors import PersistenceOperationError

if TYPE_CHECKING:
    from test_postgresql_administration import PROOF, fixture
else:
    from tests.unit.test_postgresql_administration import PROOF, fixture

NOW = datetime(2026, 10, 10, 12, tzinfo=UTC)
WINDOW = DailyWindow.containing(NOW)
ADMISSION = IncidentAdmissionState.model_validate(
    dict(
        incident_id=UUID(int=1),
        owner_user_id=UUID(int=2),
        observed_at=NOW,
        basis="current_admission_records",
        dispatch_authorized=False,
        account_active=True,
        long_term_exempt=False,
        owner_budget=dict(
            eligible=True,
            limit_units=None,
            spent_units=10,
            held_units=500,
            active=0,
            max_active=1,
        ),
        platform_budget=dict(
            enabled=True,
            limit_units=10000,
            spent_units=10,
            held_units=500,
            active=2,
            max_active=2,
        ),
        risk=dict(
            enabled=True,
            max_active=2,
            max_unresolved=4,
            max_held_units=10000,
            recent_unresolved=1,
        ),
        queue=dict(waiting=1, ready=0, running=2, recovering=0),
        daily=dict(window=WINDOW, policy=None, usage=None, allowance=None),
        cooldown=dict(
            short_isolation_until=NOW + timedelta(seconds=30),
            personal_until=None,
            personal_basis="legacy_operation_isolations",
        ),
    )
)


def test_read_keeps_no_limit_unknown_and_busy_dimensions_separate() -> None:
    store, _, session = fixture(ADMISSION.model_dump(mode="json"))
    with authorization_scope(PROOF):
        actual = store.read_incident_admission(
            IncidentStateQuery(incident_id=ADMISSION.incident_id)
        )
    assert actual.owner_budget is not None
    assert actual.owner_budget.limit_units is None
    assert actual.owner_budget.held_units == 500
    assert actual.owner_budget.active == 0
    assert actual.platform_budget is not None
    assert actual.platform_budget.active == 2 and actual.queue.waiting == 1
    assert actual.daily.policy is None and actual.daily.usage is None
    assert actual.dispatch_authorized is False
    assert session.scalar.call_args.args[1] == dict(
        owner=PROOF.owner, incident=ADMISSION.incident_id
    )


@pytest.mark.parametrize(
    "case",
    [
        "authorized",
        "private",
        "foreign_owner",
        "wrong_day",
        "naive",
        "expired",
        "unbounded",
        "exempt_cooldown",
        "wrong_basis",
        "overdrawn",
        "overactive",
        "boolean_money",
    ],
)
def test_invalid_or_misleading_snapshot_fails_closed(case: str) -> None:
    raw = ADMISSION.model_dump()
    if case in {"foreign_owner", "wrong_day"}:
        raw["daily"]["usage"] = dict(
            owner_user_id=UUID(int=999) if case == "foreign_owner" else UUID(int=2),
            window=DailyWindow.containing(NOW - timedelta(days=1))
            if case == "wrong_day"
            else WINDOW,
            successful_reports=0,
            reserved_reports=0,
            paid_attempts=0,
            reserved_attempts=0,
            spent_units=0,
            held_units=500,
        )
    elif case == "authorized":
        raw["dispatch_authorized"] = True
    elif case == "private":
        raw["prompt"] = "PRIVATE"
    elif case == "naive":
        raw["observed_at"] = NOW.replace(tzinfo=None)
    elif case == "expired":
        raw["cooldown"]["short_isolation_until"] = NOW
    elif case == "unbounded":
        raw["cooldown"]["personal_until"] = NOW + timedelta(hours=4)
    elif case == "exempt_cooldown":
        raw["long_term_exempt"] = True
        raw["cooldown"]["personal_until"] = NOW + timedelta(hours=1)
    elif case == "wrong_basis":
        raw["cooldown"]["personal_basis"] = "public_product_failures"
    elif case == "overdrawn":
        raw["owner_budget"]["limit_units"] = 499
    elif case == "overactive":
        raw["platform_budget"]["active"] = 3
    else:
        raw["owner_budget"]["held_units"] = True
    with pytest.raises(ValidationError):
        IncidentAdmissionState.model_validate(raw)


@pytest.mark.parametrize(
    "change", [{"incident_id": str(UUID(int=999))}, {"basis": "guess"}]
)
def test_wrong_database_binding_rolls_back(change: dict[str, Any]) -> None:
    store, _, session = fixture({**ADMISSION.model_dump(mode="json"), **change})
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.read_incident_admission(
            IncidentStateQuery(incident_id=ADMISSION.incident_id)
        )
    assert (
        session.begin.return_value.__exit__.call_args.args[0]
        is PersistenceOperationError
    )


def test_missing_cost_records_and_expired_cooldown_are_not_free_dispatch() -> None:
    raw = ADMISSION.model_dump()
    raw.update(owner_budget=None, platform_budget=None, risk=None)
    raw["cooldown"]["short_isolation_until"] = None
    actual = IncidentAdmissionState.model_validate(raw)
    assert actual.owner_budget is None and actual.platform_budget is None
    assert actual.risk is None and actual.dispatch_authorized is False
