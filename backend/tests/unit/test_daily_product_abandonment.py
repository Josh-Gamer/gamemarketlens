"""No-invocation evidence cannot erase invoked or uncertain request risk."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import ProductExecutionBinding
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import (
    CostBoundOpenAIClient,
    ProviderResponseMetadata,
)
from game_market_intel.research_reports.model_abandonment import ModelRequestAbandonment
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelRequestBinding,
)
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_daily_product_execution import (
        context,
        proof,
        research_admission,
        transaction,
    )
    from test_daily_product_usage import NOW, attempt, usage
    from test_research_cost_provider import OWNER, invoke
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_daily_product_execution import (
        context,
        proof,
        research_admission,
        transaction,
    )
    from tests.unit.test_daily_product_usage import NOW, attempt, usage
    from tests.unit.test_research_cost_provider import OWNER, invoke


def receipt(kind: ExecutionKind, stage: CostStage) -> ModelRequestAbandonment:
    return ModelRequestAbandonment(
        kind=kind,
        binding=ModelRequestBinding(
            operation_id=UUID(int=981),
            stage=stage,
            model="synthetic-model",
            request_sha256="d" * 64,
        ),
        reason="deadline_before_create",
        registered_at=NOW,
        permit_dispatched_at=NOW if kind == "translation" else None,
        abandoned_at=NOW + timedelta(seconds=1),
        prior_state_sha256="c" * 64,
        released_units=20,
    )


@pytest.mark.parametrize(
    ("kind", "stage", "index"),
    [
        ("research", "extraction", 0),
        ("research", "synthesis", 1),
        ("strategy", "extraction", 2),
        ("strategy", "synthesis", 3),
        ("translation", "translation", 4),
    ],
)
def test_each_required_stage_abandons_without_fake_usage(
    kind: ExecutionKind, stage: CostStage, index: int
) -> None:
    value = attempt(expanded=True)
    for item in value.stages[:index]:
        value = value.dispatch(item.stage, NOW).settle(item.stage, 2, NOW)
    record = receipt(kind, stage)
    binding = ProductExecutionBinding(kind=kind, request=record.binding)
    claimed = value.claim_bound(binding, NOW)
    after = claimed.abandon_before_invocation(record, record.abandoned_at)
    assert after.stages[index].actual_units is None
    assert after.stages[index].dispatched_at is None
    assert after.stages[index].abandonment == record
    assert all(s.state == "cancelled" for s in after.stages[index:])
    totals = usage(after)
    assert (totals.paid_attempts, totals.held_units, totals.spent_units) == (
        int(index > 0),
        0,
        index * 2,
    )
    assert totals.successful_reports == totals.reserved_reports == 0
    assert after.abandon_before_invocation(record, record.abandoned_at) == after
    with pytest.raises(ValueError):
        after.confirm_invocation(binding, record.abandoned_at)
    with pytest.raises(ValueError):
        after.claim_bound(binding, record.abandoned_at)


@pytest.mark.parametrize("state", ["invoked", "settled", "fenced", "foreign"])
def test_abandonment_cannot_be_inferred_from_missing_response(state: str) -> None:
    record = receipt("research", "extraction")
    binding = ProductExecutionBinding(kind=record.kind, request=record.binding)
    value = attempt().claim_bound(binding, NOW)
    if state in {"invoked", "settled"}:
        value = value.confirm_invocation(binding, NOW)
    if state == "settled":
        value = value.settle("extraction", 2, NOW)
    if state == "fenced":
        value = value.fail_after_fencing(NOW)
    if state == "foreign":
        record = record.model_copy(
            update={
                "binding": record.binding.model_copy(
                    update={"request_sha256": "f" * 64}
                )
            }
        )
    with pytest.raises(ValueError):
        value.abandon_before_invocation(record, record.abandoned_at)
    assert value.stages[0].abandonment is None


@pytest.mark.parametrize("fault", ["fee", "daily", "commit"])
def test_abandonment_write_failure_never_invokes_or_retries_create(fault: str) -> None:
    model = SyntheticModel()
    original = model.costs.reserve(OWNER, "synthetic-model")
    unit = transaction()
    with product_execution_scope(context()):
        recorder = BoundModelExecution(
            Mock(return_value=unit), "research", original.operation_id, OWNER, proof()
        )
        operation = replace(original, execution=recorder)
    client = CostBoundOpenAIClient(model, research_admission(unit), operation)
    commits = 0

    def commit() -> None:
        nonlocal commits
        commits += 1
        if commits == 1:
            client._deadline = 0
        elif fault == "commit":
            raise RuntimeError("Synthetic lost acknowledgement")

    unit.commit.side_effect = commit
    if fault == "fee":
        unit.model_executions.abandon_before_invocation.side_effect = RuntimeError()
    elif fault == "daily":
        unit.daily_products.abandon_before_invocation.side_effect = RuntimeError()
    with pytest.raises(ResearchCostUncertain):
        invoke(client)
    assert model.requests == []
    unit.model_executions.abandon_before_invocation.assert_called_once()
    unit.daily_products.confirm_invocation.assert_not_called()


@pytest.mark.parametrize(
    "state", ["restarted", "invoked", "registration_lost", "abort_lost"]
)
def test_same_worker_attestation_does_not_survive_unknown_writes(state: str) -> None:
    unit = transaction()
    factory = Mock(return_value=unit)
    request = receipt("research", "extraction").binding
    recorder = BoundModelExecution(
        factory, "research", request.operation_id, OWNER, proof()
    )
    if state == "registration_lost":
        unit.commit.side_effect = RuntimeError()
        with pytest.raises(ResearchCostUncertain):
            recorder.register(request)
    elif state != "restarted":
        recorder.register(request)
        if state == "invoked":
            recorder.invoked(request)
        else:
            unit.commit.side_effect = RuntimeError()
            with pytest.raises(ResearchCostUncertain):
                recorder.abandon_before_invocation(request)
    before = factory.call_count
    with pytest.raises(ResearchCostUncertain):
        recorder.abandon_before_invocation(request)
    assert factory.call_count == before


def test_invocation_write_failure_remains_visible_without_bound_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model = SyntheticModel()
    original = model.costs.reserve(OWNER, "synthetic-model")
    recorder = Mock()
    recorder.invoked.side_effect = RuntimeError()
    create = Mock(side_effect=TimeoutError())
    monkeypatch.setattr(model, "create", create)
    operation = replace(original, execution=recorder)
    _, states = model.costs.operations[operation.operation_id]
    model.costs.operations[operation.operation_id] = operation, states
    diagnostics: list[ProviderResponseMetadata] = []
    with pytest.raises(ResearchCostUncertain):
        invoke(
            CostBoundOpenAIClient(
                model, model.costs, operation, on_response=diagnostics.append
            )
        )
    assert diagnostics[-1].execution_evidence == "failed"
    recorder.abandon_before_invocation.assert_not_called()
    create.assert_called_once()
