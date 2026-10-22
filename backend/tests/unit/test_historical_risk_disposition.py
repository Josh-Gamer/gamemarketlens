"""Audited risk release never becomes fabricated usage or a free execution."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.administration_operation_state import (
    FeeStage,
    HistoricalRiskDisposition,
    IncidentOperationState,
    OperationSnapshot,
)
from game_market_intel.storage.postgresql.automatic_recovery_settlement import RECONCILE
from game_market_intel.storage.postgresql.historical_risk_successors import (
    reconciliation,
)
from game_market_intel.storage.postgresql.model_risk_successors import (
    RECONCILE_WITH_ISOLATION,
)

NOW = datetime(2026, 10, 21, 12, tzinfo=UTC)
RECEIPT = dict(
    request_id=UUID(int=5),
    revision=1,
    action="close",
    original_units=265_572_000,
    changed_at=NOW,
)
STAGE = dict(
    stage="extraction",
    state="dispatched",
    reserved_units=265_572_000,
    actual_units=None,
    held_units=0,
    risk_disposition=RECEIPT,
)


def operation(**changes: Any) -> dict[str, Any]:
    return dict(
        operation_kind="research",
        operation_id=UUID(int=3),
        ledger=dict(
            slot_released=True,
            stages=(
                STAGE,
                dict(
                    stage="synthesis",
                    state="released",
                    reserved_units=100,
                    actual_units=None,
                    held_units=0,
                ),
            ),
        ),
        queue=None,
        remote=(),
        isolation=None,
        **changes,
    )


def test_closed_risk_preserves_original_reservation_and_unknown_usage() -> None:
    stage = FeeStage.model_validate(STAGE)
    assert stage.actual_units is None and stage.reserved_units == 265_572_000
    assert stage.held_units == 0 and stage.state == "dispatched"
    assert stage.risk_disposition is not None
    result = OperationSnapshot.model_validate(operation())
    assert result.ledger is not None and result.ledger.slot_released


@pytest.mark.parametrize(
    "changes",
    [
        {"risk_disposition": None},
        {"reserved_units": 1},
        {"state": "reserved"},
        {"state": "released"},
        {"held_units": 1},
        {"actual_units": 0},
        {"stage": "synthesis"},
        {"private_input": "forbidden"},
    ],
)
def test_unproven_or_mismatched_release_fails_closed(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        FeeStage.model_validate({**STAGE, **changes})


@pytest.mark.parametrize(
    "changes",
    [
        {"request_id": UUID(int=0)},
        {"revision": 0},
        {"revision": 2},
        {"original_units": 0},
        {"action": "settled"},
        {"actual_units": 0},
        {"changed_at": NOW.replace(tzinfo=None)},
    ],
)
def test_invalid_disposition_receipts_fail_closed(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        HistoricalRiskDisposition.model_validate({**RECEIPT, **changes})


def test_restoration_retains_unknown_cost_and_restores_only_the_hold() -> None:
    stage = FeeStage.model_validate(
        {
            **STAGE,
            "held_units": 265_572_000,
            "risk_disposition": {**RECEIPT, "revision": 2, "action": "reinstate"},
        }
    )
    assert stage.actual_units is None
    assert stage.reserved_units == stage.held_units


def test_later_known_settlement_can_retain_the_prior_closure_receipt() -> None:
    stage = FeeStage.model_validate({**STAGE, "state": "settled", "actual_units": 123})
    assert stage.held_units == 0 and stage.actual_units == 123
    assert stage.risk_disposition is not None
    assert stage.risk_disposition.action == "close"


@pytest.mark.parametrize("kind,released", [("strategy", True), ("research", False)])
def test_disposition_cannot_authorize_active_or_unimplemented_operations(
    kind: str, released: bool
) -> None:
    raw = operation()
    raw["operation_kind"] = kind
    raw["ledger"]["slot_released"] = released
    with pytest.raises(ValidationError):
        OperationSnapshot.model_validate(raw)


def test_future_disposition_is_not_a_valid_observation() -> None:
    with pytest.raises(ValidationError, match="future"):
        IncidentOperationState.model_validate(
            dict(
                incident_id=UUID(int=1),
                owner_user_id=UUID(int=2),
                observed_at=NOW - timedelta(seconds=1),
                basis="current_operation_records",
                operations=(operation(),),
            )
        )


@pytest.mark.parametrize("definition", [RECONCILE_WITH_ISOLATION, RECONCILE])
def test_both_settlement_paths_keep_usage_bound_and_effective_release_separate(
    definition: str,
) -> None:
    updated = reconciliation(definition)
    assert "amount>original_reserved" in updated
    assert "released IS NULL OR released<0" in updated
    assert "historical_risk_revision" in updated
    assert "held_units=held_units-released" in updated
    assert (
        "released IS NULL OR released<1 OR amount<0 OR amount>released" not in updated
    )
    assert "Model recovery execution binding changed." in updated
    assert "Model recovery usage exceeds its frozen policy." in updated
