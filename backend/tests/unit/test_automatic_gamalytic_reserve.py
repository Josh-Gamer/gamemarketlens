"""Reservation acknowledgements preserve exact custody and unknown outcomes."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.gamalytic_allowance import (
    GamalyticAllowanceReservation,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.automatic_gamalytic_target import (
    reserve_target,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_read import Result
    from test_automatic_gamalytic_target import inputs
    from test_gamalytic_phase_binding import phase
    from test_joint_game_evidence import scope
else:
    from tests.unit.test_automatic_gamalytic_read import Result
    from tests.unit.test_automatic_gamalytic_target import inputs
    from tests.unit.test_gamalytic_phase_binding import phase
    from tests.unit.test_joint_game_evidence import scope


class Writer:
    def __init__(self, raw: object) -> None:
        self.raw = raw
        self.calls: list[tuple[str, object]] = []

    def execute(self, statement: object, parameters: object = None) -> Result:
        command = str(statement)
        self.calls.append((command, parameters))
        assert command.startswith(
            ("SET LOCAL", "SELECT gmi.reserve_automatic_gamalytic_target(")
        )
        if isinstance(self.raw, Exception) and parameters is not None:
            raise self.raw
        return Result(self.raw)


def record(value: GamalyticPhaseBinding, state: str) -> GamalyticCollectionRecord:
    call = value.calls[0]
    quota = GamalyticAllowanceReservation(
        operation_id=call.operation_id,
        owner_user_id=call.owner_user_id,
        attempt_id=call.attempt_id,
        binding_sha256=call.sha256,
        allowance_sha256=call.supplier_allowance_sha256,
        state="denied" if state == "denied" else "reserved",
        revision=1,
        created_at=call.created_at,
        updated_at=call.created_at,
        dispatched_at=None,
        closed_at=call.created_at if state == "denied" else None,
    )
    initial = GamalyticCollectionRecord.start(call, quota)
    if state != "dispatched":
        return initial
    sent = call.created_at + timedelta(seconds=1)
    return GamalyticCollectionRecord(
        binding=call,
        revision=2,
        receipt=initial.receipt.dispatch(call, sent),
        allowance=GamalyticAllowanceReservation.model_validate(
            {
                **quota.model_dump(),
                "state": "dispatched",
                "revision": 2,
                "updated_at": sent,
                "dispatched_at": sent,
            }
        ),
        snapshot=None,
    )


@pytest.mark.parametrize("state", ["reserved", "denied", "dispatched"])
def test_readback_keeps_original_reservation_or_existing_outcome(state: str) -> None:
    value = phase("target")
    saved = record(value, state)
    writer = Writer(saved.model_dump(mode="json"))
    assert reserve_target(cast(Session, writer), value) == saved
    assert len(writer.calls) == 3
    assert writer.calls[2][1] == {
        "owner": value.owner_user_id,
        "attempt": value.attempt_id,
        "content": canonical(value),
    }
    if state == "dispatched":
        assert saved.receipt.spent_usd_nano is None
        assert saved.allowance.state == "dispatched"


@pytest.mark.parametrize("raw", [None, {}, [], "private-response", {"version": "bad"}])
def test_missing_record_cannot_become_source_omission(raw: object) -> None:
    writer = Writer(raw)
    with pytest.raises(ResearchCostUnavailable) as error:
        reserve_target(cast(Session, writer), phase("target"))
    assert "private-response" not in str(error.value)
    assert len(writer.calls) == 3


@pytest.mark.parametrize(
    "field", ["binding", "revision", "receipt", "allowance", "snapshot"]
)
def test_required_acknowledgement_is_not_defaulted(field: str) -> None:
    value = phase("target")
    raw = record(value, "reserved").model_dump(mode="json")
    raw.pop(field)
    with pytest.raises(ResearchCostUnavailable):
        reserve_target(cast(Session, Writer(raw)), value)


def test_mismatched_call_or_extra_private_data_is_not_exposed() -> None:
    value = phase("target")
    for changed in ("binding", "extra"):
        raw: dict[str, Any] = record(value, "reserved").model_dump(mode="json")
        if changed == "binding":
            raw["binding"]["request"]["steam_app_id"] = 999
        else:
            raw["private"] = "must-not-be-reported"
        with pytest.raises(ResearchCostUnavailable) as error:
            reserve_target(cast(Session, Writer(raw)), value)
        assert "must-not-be-reported" not in str(error.value)


def test_only_a_derived_zero_call_accepts_null() -> None:
    selected = scope()
    selected = JointScope.model_validate(
        {
            **selected.model_dump(),
            "bindings": tuple(
                b for b in selected.bindings if b.stream != "steam_store"
            ),
        }
    )
    case = inputs(selected)
    value = GamalyticPhaseBinding.bind(case.execution, case.bind())
    assert reserve_target(cast(Session, Writer(None)), value) is None
    with pytest.raises(ResearchCostUnavailable):
        reserve_target(cast(Session, Writer({})), value)


def test_wrong_phase_never_reaches_sql() -> None:
    writer = Writer(None)
    with pytest.raises(ResearchCostUnavailable):
        reserve_target(cast(Session, writer), phase("comparisons"))
    assert not writer.calls


def test_unknown_database_outcome_is_preserved_without_retry() -> None:
    failure = ConnectionError("synthetic lost acknowledgement")
    writer = Writer(failure)
    with pytest.raises(ConnectionError) as error:
        reserve_target(cast(Session, writer), phase("target"))
    assert error.value is failure
    assert len(writer.calls) == 3
