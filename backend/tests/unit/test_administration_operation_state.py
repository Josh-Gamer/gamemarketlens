"""Fee uncertainty is independent of execution release and remote completion."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.administration_operation_state import (
    FeeStage,
    IncidentOperationState,
    IncidentStateQuery,
)
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.storage.persistence_errors import PersistenceOperationError

if TYPE_CHECKING:
    from test_postgresql_administration import PROOF, fixture
else:
    from tests.unit.test_postgresql_administration import PROOF, fixture

NOW = datetime(2026, 10, 10, 12, tzinfo=UTC)
STATE = IncidentOperationState.model_validate(
    dict(
        incident_id=UUID(int=1),
        owner_user_id=UUID(int=2),
        observed_at=NOW,
        basis="current_operation_records",
        operations=(
            dict(
                operation_kind="research",
                operation_id=UUID(int=3),
                ledger=dict(
                    slot_released=True,
                    stages=(
                        dict(
                            stage="extraction",
                            state="settled",
                            reserved_units=100,
                            actual_units=4,
                            held_units=0,
                        ),
                        dict(
                            stage="synthesis",
                            state="dispatched",
                            reserved_units=200,
                            actual_units=None,
                            held_units=200,
                        ),
                    ),
                ),
                queue=dict(
                    state="expired",
                    created_at=NOW - timedelta(minutes=6),
                    deadline=NOW - timedelta(minutes=1),
                    finished_at=NOW,
                ),
                remote=(
                    dict(
                        stage="synthesis",
                        status="completed",
                        created_at=NOW - timedelta(minutes=5),
                        updated_at=NOW,
                    ),
                ),
                isolation=dict(
                    held_at_isolation=200,
                    isolated_at=NOW - timedelta(minutes=1),
                    remote_status_known_at=NOW,
                ),
            ),
        ),
    )
)


def test_remote_completion_and_released_slot_do_not_erase_unknown_cost() -> None:
    result = IncidentOperationState.model_validate_json(STATE.model_dump_json())
    operation = result.operations[0]
    assert operation.queue is not None and operation.queue.state == "expired"
    assert operation.ledger is not None and operation.ledger.slot_released
    assert operation.remote[0].status == "completed"
    assert operation.ledger.stages[1].actual_units is None
    assert operation.ledger.stages[1].held_units == 200
    store, _, session = fixture(result.model_dump(mode="json"))
    with authorization_scope(PROOF):
        assert (
            store.read_incident_state(IncidentStateQuery(incident_id=STATE.incident_id))
            == result
        )
    assert session.scalar.call_args.args[1] == dict(
        owner=PROOF.owner, incident=STATE.incident_id
    )


def test_absent_records_remain_absent_not_free_or_completed() -> None:
    raw = STATE.model_dump()
    raw["operations"][0].update(ledger=None, queue=None, remote=(), isolation=None)
    result = IncidentOperationState.model_validate(raw).operations[0]
    assert result.ledger is None and result.queue is None
    assert result.remote == () and result.isolation is None


@pytest.mark.parametrize(
    "change",
    [
        {"held_units": 0},
        {"actual_units": 0},
        {"reserved_units": True},
        {"reserved_units": 0},
        {"state": "settled"},
        {"response_id": "PRIVATE"},
        {"private_body": "PRIVATE"},
    ],
)
def test_inconsistent_or_private_fee_facts_fail_closed(change: dict[str, Any]) -> None:
    stage = STATE.operations[0].ledger
    assert stage is not None
    with pytest.raises(ValidationError):
        FeeStage(**{**stage.stages[1].model_dump(), **change})


@pytest.mark.parametrize(
    "change",
    [
        {"incident_id": UUID(int=999)},
        {"basis": "guessed"},
        {"operations": ()},
    ],
)
def test_database_wrong_binding_or_basis_rolls_back(change: dict[str, Any]) -> None:
    raw = {**STATE.model_dump(mode="json"), **change}
    if "incident_id" in raw:
        raw["incident_id"] = str(raw["incident_id"])
    if change == {"operations": ()}:
        # An empty incident is permitted; a foreign incident ID still is not.
        raw["incident_id"] = str(UUID(int=999))
    store, _, session = fixture(raw)
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.read_incident_state(IncidentStateQuery(incident_id=STATE.incident_id))
    assert session.begin.return_value.__exit__.call_args.args[0] is (
        PersistenceOperationError
    )


@pytest.mark.parametrize(
    "case", ["duplicate", "wrong_stage", "naive", "future", "terminal"]
)
def test_operation_binding_and_observation_constraints(case: str) -> None:
    raw = STATE.model_dump()
    operation = raw["operations"][0]
    if case == "duplicate":
        raw["operations"] = (operation, operation)
    elif case == "wrong_stage":
        operation["operation_kind"] = "translation"
    elif case == "naive":
        operation["remote"][0]["updated_at"] = NOW.replace(tzinfo=None)
    elif case == "future":
        operation["remote"][0]["updated_at"] = NOW + timedelta(seconds=1)
    else:
        operation["queue"]["finished_at"] = None
    with pytest.raises(ValidationError):
        IncidentOperationState.model_validate(raw)
