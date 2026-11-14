"""First model progress observation without per-poll writes or changed fees."""

from __future__ import annotations

import time
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.cost_provider import (
    CostBoundOpenAIClient,
    ProviderResponseMetadata,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_model_execution_transport import Recorder
    from test_research_cost_provider import OWNER, invoke
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_model_execution_transport import Recorder
    from tests.unit.test_research_cost_provider import OWNER, invoke


@pytest.mark.parametrize("initial", ["queued", "in_progress"])
@pytest.mark.parametrize("fault", ["none", "record", "sink", "timeout", "foreign"])
def test_first_progress_is_recorded_once_and_never_changes_fee_protection(
    monkeypatch: pytest.MonkeyPatch, initial: str, fault: str
) -> None:
    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(
        time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds)
    )
    model = SyntheticModel()
    recorder = Recorder("none")
    operation = replace(
        model.costs.reserve(OWNER, "synthetic-model"), execution=recorder
    )
    _, stages = model.costs.operations[operation.operation_id]
    model.costs.operations[operation.operation_id] = operation, stages
    create = model.create
    record = recorder.observe
    completed: dict[str, Any] = {}
    polls: list[str] = []
    rows: list[ProviderResponseMetadata] = []

    def produce(**request: Any) -> dict[str, Any]:
        clock[0] += 3
        completed.update(create(**request))
        completed["metadata"] = request["metadata"]
        return dict(completed, status=initial, output=[], usage=None)

    def retrieve(response_id: str) -> dict[str, Any]:
        assert response_id == completed["id"]
        polls.append(response_id)
        clock[0] += 5
        if len(polls) == 4:
            if fault == "timeout":
                raise TimeoutError("Synthetic read only")
            if fault == "foreign":
                return dict(completed, id="resp_other")
            return completed
        status = initial if len(polls) == 1 else "in_progress"
        return dict(completed, status=status, output=[], usage=None)

    def observe(*args: Any) -> None:
        record(*args)
        if fault == "record" and args[0].status == "in_progress":
            raise ResearchCostUncertain()

    def sink(row: ProviderResponseMetadata) -> None:
        rows.append(row)
        if fault == "sink":
            raise RuntimeError("Synthetic diagnostic sink failure")

    monkeypatch.setattr(model, "create", produce)
    monkeypatch.setattr(model, "retrieve", retrieve, raising=False)
    monkeypatch.setattr(recorder, "observe", observe)
    client = CostBoundOpenAIClient(model, model.costs, operation, on_response=sink)
    failed = fault in {"timeout", "foreign"}
    if failed:
        with pytest.raises(ResearchCostUncertain):
            invoke(client)
    else:
        assert invoke(client) is not None
    model.costs.close(operation)
    progress = [
        row
        for row in rows
        if row.remote_status == "in_progress" and row.transport_outcome == "response"
    ]
    assert len(progress) == 1
    assert progress[0].poll_count == (2 if initial == "queued" else 0)
    assert progress[0].response_received_elapsed_ms == (
        17000 if initial == "queued" else 3000
    )
    assert progress[0].execution_evidence == (
        "failed" if fault == "record" else "recorded"
    )
    expected = (["queued"] if initial == "queued" else []) + ["in_progress"]
    if not failed:
        expected.append("completed")
    assert [item.status for item in recorder.observations] == expected
    assert len(rows) == len(expected) + int(failed)
    assert len(model.requests) == 1 and len(polls) == 4
    assert rows[-1].poll_count == 4
    assert rows[-1].transport_total_ms == 23000
    assert rows[-1].elapsed_ms == 31000
    assert rows[-1].response_received_elapsed_ms == (24000 if failed else 31000)
    assert rows[-1].transport_outcome == ("unknown" if failed else "response")
    assert model.costs.spent == (0 if failed else 440)
    assert model.costs.held == (operation.policy.reserve("extraction") if failed else 0)
