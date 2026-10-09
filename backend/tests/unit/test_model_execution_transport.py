"""One POST and independent terminal/cost evidence with synthetic transport only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import (
    CostBoundOpenAIClient,
    ProviderResponseMetadata,
)
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_research_cost_provider import OWNER, invoke
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_research_cost_provider import OWNER, invoke


class Recorder:
    def __init__(self, fault: str) -> None:
        self.fault = fault
        self.bindings: list[ModelRequestBinding] = []
        self.observations: list[ModelExecutionObservation] = []

    def register(
        self, binding: ModelRequestBinding, policy: ResearchCostPolicy | None = None
    ) -> None:
        assert policy is not None and binding.model == policy.model
        self.bindings.append(binding)
        if self.fault == "register":
            raise ResearchCostUncertain()

    def invoked(self, binding: ModelRequestBinding) -> None:
        assert binding in self.bindings

    def abandon_before_invocation(self, binding: ModelRequestBinding) -> None:
        raise AssertionError("This fixture reached create; abandonment is forbidden.")

    def observe(self, observation: ModelExecutionObservation) -> None:
        self.observations.append(observation)
        if self.fault == "record":
            raise ResearchCostUncertain()

    def finish(self) -> None:
        raise AssertionError("Provider transport cannot release execution occupancy.")


@pytest.mark.parametrize(
    "fault", ["none", "register", "record", "timeout", "missing_usage", "binding"]
)
def test_durable_binding_before_post_and_independent_usage(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    model = SyntheticModel()
    recorder = Recorder(fault)
    original = model.costs.reserve(OWNER, "synthetic-model")
    operation = replace(original, execution=recorder)
    _, stages = model.costs.operations[operation.operation_id]
    model.costs.operations[operation.operation_id] = operation, stages
    create = model.create

    def produce(**request: Any) -> dict[str, Any]:
        assert len(recorder.bindings) == 1
        assert (
            recorder.bindings[0].request_sha256
            == request["metadata"]["gml_request_sha256"]
        )
        if fault == "timeout":
            model.requests.append(request)
            raise TimeoutError("Synthetic POST timeout")
        raw = create(**request)
        raw["metadata"] = dict(request["metadata"])
        if fault == "missing_usage":
            raw["usage"] = None
        elif fault == "binding":
            raw["metadata"]["gml_stage"] = "translation"
        return raw

    monkeypatch.setattr(model, "create", produce)
    observations: list[ProviderResponseMetadata] = []
    client = CostBoundOpenAIClient(
        model, model.costs, operation, on_response=observations.append
    )
    if fault in {"register", "timeout", "missing_usage"}:
        with pytest.raises(ResearchCostUncertain):
            invoke(client)
    else:
        assert invoke(client) is not None
    model.costs.close(operation)
    assert len(model.requests) == (0 if fault == "register" else 1)
    assert model.costs.spent == (
        0 if fault in {"register", "timeout", "missing_usage"} else 440
    )
    assert model.costs.held == (
        operation.policy.reserve("extraction")
        if fault in {"register", "timeout", "missing_usage"}
        else 0
    )
    assert len(recorder.bindings) == 1
    assert len(recorder.observations) == (
        0 if fault in {"register", "timeout", "binding"} else 1
    )
    assert all(row.terminal for row in recorder.observations)
    if fault != "register":
        assert observations[-1].execution_evidence == (
            "failed"
            if fault == "record"
            else "unverified"
            if fault in {"timeout", "binding"}
            else "recorded"
        )
