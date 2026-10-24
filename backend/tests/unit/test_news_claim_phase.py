"""C first-pass reporting must not be mistaken for the root synthesis phase."""

from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.daily_product_usage import ProductExecutionBinding
from game_market_intel.research_reports.cost_policy import CostStage
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql import daily_product as module

if TYPE_CHECKING:
    from test_news_phase_preparation import prepared
else:
    from tests.unit.test_news_phase_preparation import prepared


@pytest.mark.parametrize("stage", ["extraction", "synthesis"])
@pytest.mark.parametrize("worker", [False, True])
def test_news_claim_preserves_logical_stage_and_reports_actual_model_phase(
    monkeypatch: pytest.MonkeyPatch, stage: CostStage, worker: bool
) -> None:
    captured, _, checkpoint = prepared()
    value = captured.attempt
    assert captured.execution.policy.news is not None
    policy = captured.execution.policy.news.cost
    assert checkpoint.current is not None
    now = checkpoint.current.started_at
    if stage == "synthesis":
        value = value.dispatch("news_research", now).settle("news_research", 1, now)
    context = ProductExecutionContext(
        value.owner_user_id, value.attempt_id, value.request_sha256
    )
    request = ModelRequestBinding(
        operation_id=UUID(int=731),
        stage=stage,
        model=policy.model,
        request_sha256="d" * 64,
    )
    session = MagicMock(spec=Session)
    repo = module.PostgresqlDailyProductRepository(session, value.owner_user_id, Mock())
    change = Mock(side_effect=lambda _id, _action, transition: transition(value, now))
    monkeypatch.setattr(repo, "_change", change)
    jobs = Mock()
    monkeypatch.setattr(module, "PostgresqlProductJobRepository", lambda *args: jobs)
    monkeypatch.setattr(
        module, "current_product_job_execution", lambda _: object() if worker else None
    )
    claimed = repo.claim_bound(context, "news", request, policy)
    selected = next(s for s in claimed.stages if s.execution is not None)
    assert selected.execution == ProductExecutionBinding(kind="news", request=request)
    assert selected.stage == (
        "news_research" if stage == "extraction" else "news_review"
    )
    assert claimed.result is None
    assert [s for s in claimed.stages if s.stage in {"extraction", "synthesis"}] == [
        s for s in value.stages if s.stage in {"extraction", "synthesis"}
    ]
    if worker:
        jobs.checkpoint.assert_called_once_with(context, stage)
    else:
        jobs.checkpoint.assert_not_called()
    session.commit.assert_not_called()
