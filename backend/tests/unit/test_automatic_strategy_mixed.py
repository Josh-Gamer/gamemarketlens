"""Owned v7 strategy input; fake SQL and model transports, no dispatch authority."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from game_market_intel.product_job_checkpoint import (
    CommercialTargetPhaseReference,
    CompletedProductPhase,
    ProductJobCheckpoint,
    ProductPhaseClock,
    ProductPhaseReference,
)
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_execution import (
    ProductModelExecutionRecorder,
)
from game_market_intel.services import automatic_strategy_news as reader
from game_market_intel.services import automatic_strategy_phase as phase_reader
from game_market_intel.storage.event_snapshot import StoredEventSnapshot
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_strategy_mixed_events import (
        commercial_snapshot,
        composed,
        execution_plan,
        saved_case,
    )
else:
    from tests.unit.test_strategy_mixed_events import (
        commercial_snapshot,
        composed,
        execution_plan,
        saved_case,
    )


@pytest.mark.parametrize("mode", ["mixed", "web", "gap", "absence"])
@pytest.mark.parametrize(
    "fault", [None, "changed_plan", "missing_commercial", "deadline"]
)
def test_owned_strategy_capture_uses_mixed_journal_without_recollection(
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    fault: str | None,
) -> None:
    canonical, snapshot, bundle = composed(mode)
    plan = execution_plan()
    assert plan.sha256 == bundle.news_view.binding.execution_sha256
    commercial = commercial_snapshot(snapshot, plan)
    # Fault cases stop at journal validation, before a report can be produced.
    expected = saved_case(mode)[3].artifact.bundle if fault is None else None
    context, binding = snapshot.context, bundle.news_view.binding
    now = bundle.news.completed_at
    quote = ProductJobQuote.automatic(plan)
    inventory = ProductJobPhaseInventory.automatic(plan)
    assert tuple(p.phase for p in inventory.phases[:4]) == (
        "commercial_target",
        "research",
        "news",
        "strategy",
    )
    rows = []
    start = plan.created_at
    for index, timing in enumerate(inventory.phases[:3]):
        end = (start, binding.original.bound_at, now)[index]
        reference = (
            CommercialTargetPhaseReference(
                kind="commercial_target",
                operation_id=UUID(int=5),
                content_sha256="5" * 64,
            )
            if index == 0
            else ProductPhaseReference(
                kind="original"
                if index == 1
                else "news_absence"
                if mode == "absence"
                else "news",
                report_id=snapshot.report_id,
                content_sha256=binding.original.content_sha256
                if index == 1
                else snapshot.seal.outcome_sha256,
                operation_id=None if index == 1 else UUID(int=907),
            )
        )
        rows.append(
            CompletedProductPhase(
                phase=timing.phase,
                started_at=start,
                deadline_at=start + timedelta(seconds=timing.seconds),
                completed_at=end,
                reference=reference,
            )
        )
        start = end
    checkpoint = ProductJobCheckpoint(
        version="product-job-checkpoint-v3",
        owner_user_id=context.owner_user_id,
        request_id=context.attempt_id,
        request_sha256=context.request_sha256,
        quote_sha256=quote.sha256,
        plan_sha256=plan.sha256,
        execution_started_at=plan.created_at,
        execution_deadline=plan.deadline_at,
        inventory=inventory,
        completed=tuple(rows),
        current=ProductPhaseClock(
            phase="strategy",
            started_at=now,
            deadline_at=now + timedelta(seconds=inventory.phases[3].seconds),
        ),
    )
    proof = object()
    worker: Any = SimpleNamespace(product=context, authorization=proof)
    for module in (reader, phase_reader):
        monkeypatch.setattr(module, "current_product_job_execution", lambda *_: worker)
    work, opened = MagicMock(), False

    def enter() -> Any:
        nonlocal opened
        assert not opened
        opened = True
        return work

    def leave(*_: Any) -> None:
        nonlocal opened
        opened = False

    def original() -> Any:
        assert not opened
        return SimpleNamespace(report_json_bytes=canonical)

    validate = StoredEventSnapshot.validate

    def detached(self: StoredEventSnapshot, *args: Any, **kwargs: Any) -> Any:
        assert not opened
        return validate(self, *args, **kwargs)

    monkeypatch.setattr(StoredEventSnapshot, "validate", detached)
    work.__enter__.side_effect, work.__exit__.side_effect = enter, leave
    work.strategy.read_automatic_plan_bytes.return_value = (
        b"{}" if fault == "changed_plan" else plan.model_dump_json().encode()
    )
    work.daily_products.read.return_value = snapshot.attempt
    work.strategy.capture_strategy_phase_clock.return_value = (
        checkpoint.model_dump_json().encode(),
        plan.deadline_at if fault == "deadline" else now,
    )
    work.news_outcomes.read_events.return_value = snapshot
    work.strategy.capture_commercial_sources.return_value = (
        None if fault == "missing_commercial" else commercial
    )
    work.automatic_reports.read_active_snapshot.return_value.validate.side_effect = (
        original
    )
    operation = ResearchCostOperation(
        UUID(int=79),
        context.owner_user_id,
        plan.model_plan.cost,
        authorization=cast(Any, proof),
        execution=MagicMock(spec=ProductModelExecutionRecorder),
        product=context,
    )

    def run() -> Any:
        return reader.read_news_strategy(
            MagicMock(return_value=work),
            operation,
            plan,
            bundle.base,
            quote,
            collection_binding_sha256=binding.collection_binding_sha256,
            clock=lambda: now,
            check=lambda: None,
        )

    if fault is not None:
        with pytest.raises((ValueError, ResearchCostUnavailable)):
            run()
    else:
        assert expected is not None and run() == expected
        work.news_outcomes.read_events.assert_called_once_with(
            context, snapshot.report_id, UUID(int=907)
        )
        work.news_outcomes.read.assert_not_called()
    assert not opened
    work.commit.assert_not_called()
    work.strategy.command.assert_not_called()
    work.news_outcomes.publish_events.assert_not_called()
