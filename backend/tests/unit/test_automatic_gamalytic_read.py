"""Read adapter trust boundary; SQL custody is checked by the isolated proof."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, cast

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_gamalytic_input import (
    AutomaticGamalyticTargetInput,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.automatic_gamalytic_input import (
    read_phase_document,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_input import snapshot
    from test_automatic_gamalytic_target import Inputs, inputs
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_gamalytic_input import snapshot
    from tests.unit.test_automatic_gamalytic_target import Inputs, inputs
    from tests.unit.test_strategy_core import NOW


class Result:
    def __init__(self, value: object) -> None:
        self.value = value

    def scalar_one(self) -> object:
        return self.value


class Reader:
    def __init__(self, case: Inputs) -> None:
        self.document: object = snapshot(case)
        self.policy: object = canonical(case.current_policy)
        self.stamp: object = NOW
        self.calls: list[tuple[str, object]] = []

    def execute(self, command: object, params: object = None) -> Result:
        sql = str(command)
        self.calls.append((sql, params))
        assert sql.startswith(
            ("SET LOCAL", "SELECT gmi.read_automatic_gamalytic_input(")
        )
        return Result(self.document)

    def scalar(self, command: object, params: object = None) -> object:
        sql = str(command)
        self.calls.append((sql, params))
        if sql == "SELECT gmi.read_uniform_research_policy(:owner)":
            return self.policy
        assert sql == "SELECT clock_timestamp()"
        return self.stamp


@pytest.mark.parametrize("translate", [False, True])
@pytest.mark.parametrize("buffer", [False, True])
def test_owned_snapshot_preserves_original_clock_and_all_inputs(
    translate: bool, buffer: bool
) -> None:
    case = inputs(translate=translate)
    reader = Reader(case)
    if buffer:
        assert isinstance(reader.policy, bytes)
        reader.policy = memoryview(reader.policy)
    document, policy, stamp = read_phase_document(cast(Session, reader), case.execution)
    captured = AutomaticGamalyticTargetInput.capture(document)
    assert (
        captured.prepare(
            case.context,
            case.current_policy,
            authorization=case.authorization,
            now=stamp,
        )
        == case.bind()
    )
    assert policy == canonical(case.current_policy)
    assert len(reader.calls) == 5
    assert reader.calls[2][1] == {
        "owner": case.context.owner_user_id,
        "attempt": case.context.attempt_id,
        "execution": case.execution.sha256,
    }
    assert reader.calls[3][1] == {"owner": case.context.owner_user_id}


@pytest.mark.parametrize("value", [None, [], "", {}, {"execution": "00"}])
def test_missing_or_foreign_snapshot_is_not_an_omission(value: object) -> None:
    case = inputs()
    reader = Reader(case)
    reader.document = value
    with pytest.raises(ResearchCostUnavailable):
        read_phase_document(cast(Session, reader), case.execution)
    assert len(reader.calls) == 3


@pytest.mark.parametrize("field", ["execution", "execution_sha256"])
def test_digest_and_exact_frozen_bytes_both_have_to_match(field: str) -> None:
    case = inputs()
    reader = Reader(case)
    foreign = snapshot(inputs(owner=2, request=101))
    assert isinstance(reader.document, dict)
    reader.document[field] = foreign[field]
    with pytest.raises(ResearchCostUnavailable):
        read_phase_document(cast(Session, reader), case.execution)


@pytest.mark.parametrize(
    "value",
    [None, "", b"", b"{}", b" " * 65537],
    ids=["missing", "string", "empty", "changed", "oversize"],
)
def test_missing_changed_or_oversize_policy_is_rejected(value: object) -> None:
    case = inputs()
    reader = Reader(case)
    reader.policy = value
    with pytest.raises(ResearchCostUnavailable):
        read_phase_document(cast(Session, reader), case.execution)


@pytest.mark.parametrize("value", [None, "", 1, datetime(2026, 10, 26)])
def test_server_time_must_be_an_aware_datetime(value: object) -> None:
    case = inputs()
    reader = Reader(case)
    reader.stamp = value
    with pytest.raises(ResearchCostUnavailable):
        read_phase_document(cast(Session, reader), case.execution)


def test_private_command_is_never_in_the_admission_error() -> None:
    case = inputs()
    reader = Reader(case)
    value: dict[str, Any] = snapshot(case)
    value["execution"] = "synthetic-private-value"
    reader.document = value
    with pytest.raises(ResearchCostUnavailable) as error:
        read_phase_document(cast(Session, reader), case.execution)
    assert "synthetic-private-value" not in str(error.value)
