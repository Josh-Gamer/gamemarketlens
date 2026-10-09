"""Only committed late observations wake bounded recovery; no provider IO."""

from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelExecutionObservation,
    ModelRequestBinding,
)
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)

if TYPE_CHECKING:
    from test_daily_product_execution import context, proof, transaction
    from test_research_cost_provider import OWNER
else:
    from tests.unit.test_daily_product_execution import context, proof, transaction
    from tests.unit.test_research_cost_provider import OWNER


@pytest.mark.parametrize("kind", ["research", "translation", "strategy"])
@pytest.mark.parametrize("commit_fails", [False, True])
def test_late_observation_wakes_only_after_joint_commit(
    kind: ExecutionKind,
    commit_fails: bool,
) -> None:
    unit = transaction()
    changed = Mock()
    request = ModelRequestBinding(
        operation_id=UUID(int=91),
        stage="translation" if kind == "translation" else "extraction",
        model="synthetic-model",
        request_sha256="a" * 64,
    )
    observation = ModelExecutionObservation(
        binding=request,
        response_id="resp_synthetic_late",
        status="completed",
        response_sha256="b" * 64,
    )

    def commit() -> None:
        changed.assert_not_called()
        unit.model_executions.record.assert_called_once_with(kind, request, observation)
        unit.daily_products.confirm_invocation.assert_called_once_with(
            context(), kind, request
        )
        if commit_fails:
            raise TimeoutError("Synthetic unknown commit")

    unit.commit.side_effect = commit
    with product_execution_scope(context()):
        recorder = BoundModelExecution(
            Mock(return_value=unit),
            kind,
            request.operation_id,
            OWNER,
            proof(),
            on_change=changed,
        )
    if commit_fails:
        with pytest.raises(ResearchCostUncertain):
            recorder.observe(observation)
        changed.assert_not_called()
    else:
        recorder.observe(observation)
        changed.assert_called_once_with()
    unit.daily_products.claim_bound.assert_not_called()
    unit.daily_products.complete.assert_not_called()
