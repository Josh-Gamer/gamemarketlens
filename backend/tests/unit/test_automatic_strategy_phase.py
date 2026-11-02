"""The post-C strategy clock is fixed, owned and large enough before dispatch."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import (
    CommercialTargetPhaseReference,
    CompletedProductPhase,
    ProductJobCheckpoint,
    ProductPhaseClock,
    ProductPhaseReference,
)
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.automatic_strategy_phase import strategy_phase_deadline

if TYPE_CHECKING:
    from test_automatic_gamalytic_comparisons import case as commercial_case
    from test_automatic_news_binding import saved
    from test_automatic_research_planning import context, target
    from test_commercial_product_phases import planned
    from test_news_phase_preparation import prepared
else:
    from tests.unit.test_automatic_gamalytic_comparisons import case as commercial_case
    from tests.unit.test_automatic_news_binding import saved
    from tests.unit.test_automatic_research_planning import context, target
    from tests.unit.test_commercial_product_phases import planned
    from tests.unit.test_news_phase_preparation import prepared


def commercial_prepared(
    original_only: bool,
) -> tuple[AutomaticNewsInput, ProductJobQuote, ProductJobCheckpoint]:
    """Typed synthetic custody, reusing real B derivation without collection."""
    if original_only:
        captured, _, _ = prepared(original_only=True)
        execution = planned(0, without_collection=True)
        captured = replace(
            captured,
            execution=execution,
            attempt=saved(execution, captured.original_bytes),
            target=target(execution, captured.original_bytes),
        )
    else:
        captured = commercial_case().source
    execution = captured.execution
    quote = ProductJobQuote.automatic(execution)
    inventory = ProductJobPhaseInventory.automatic(execution)
    root = captured.attempt.original
    assert root is not None
    rows: list[CompletedProductPhase] = []
    start = execution.created_at
    for item in inventory.phases:
        if item.phase == "news":
            break
        reference: ProductPhaseReference | CommercialTargetPhaseReference
        if item.phase == "research":
            end = root.bound_at
            reference = ProductPhaseReference(
                kind="original",
                report_id=root.report_id,
                content_sha256=root.content_sha256,
            )
        elif item.phase == "competition_collection":
            collection = captured.collection
            assert collection is not None and collection.closed_at is not None
            assert collection.bundle_sha256 is not None
            end = collection.closed_at
            reference = ProductPhaseReference(
                kind="collection",
                report_id=root.report_id,
                content_sha256=collection.bundle_sha256,
                operation_id=captured.run_id,
            )
        elif item.phase == "commercial_comparisons":
            end = start
            reference = ProductPhaseReference(
                kind="commercial_comparisons",
                report_id=root.report_id,
                content_sha256="d" * 64,
                operation_id=UUID(int=801),
            )
        else:
            assert item.phase == "commercial_target"
            end = start
            reference = CommercialTargetPhaseReference(
                kind="commercial_target",
                content_sha256="c" * 64,
                operation_id=UUID(int=800),
            )
        rows.append(
            CompletedProductPhase(
                phase=item.phase,
                started_at=start,
                deadline_at=start + timedelta(seconds=item.seconds),
                completed_at=end,
                reference=reference,
            )
        )
        start = end
    before = ProductJobCheckpoint(
        version="product-job-checkpoint-v2",
        owner_user_id=execution.owner_user_id,
        request_id=execution.attempt_id,
        request_sha256=execution.request_sha256,
        quote_sha256=quote.sha256,
        plan_sha256=execution.sha256,
        execution_started_at=execution.created_at,
        execution_deadline=execution.deadline_at,
        inventory=inventory,
        completed=tuple(rows),
        current=ProductPhaseClock(
            phase="news",
            started_at=start,
            deadline_at=start + timedelta(seconds=inventory.phases[len(rows)].seconds),
        ),
    )
    before.require_bound(context(), quote, execution, captured.attempt)
    return captured, quote, before


def strategy_ready(
    original_only: bool = False,
    *,
    commercial: bool = False,
) -> tuple[AutomaticNewsInput, ProductAttempt, ProductJobCheckpoint, ProductJobQuote]:
    captured, quoted, before = (
        commercial_prepared(original_only)
        if commercial
        else prepared(original_only=original_only)
    )
    # Admission can precede worker planning; only the admitted quote is bound.
    quote = ProductJobQuote.model_validate(
        {**quoted.model_dump(), "quoted_at": quoted.quoted_at - timedelta(seconds=20)}
    )
    before = before.model_copy(update={"quote_sha256": quote.sha256})
    news = before.current
    assert news is not None and captured.attempt.original is not None
    original = captured.attempt.original
    # A valid slow C phase must not consume the subsequent model phase.
    ended = news.deadline_at - timedelta(seconds=1)
    attempt = captured.attempt
    attempt = attempt.dispatch("news_research", news.started_at).settle(
        "news_research", 1, ended
    )
    attempt = attempt.dispatch("news_review", ended).settle("news_review", 1, ended)
    rows = (
        *before.completed,
        CompletedProductPhase(
            **news.model_dump(),
            completed_at=ended,
            reference=ProductPhaseReference(
                kind="news",
                report_id=original.report_id,
                content_sha256="e" * 64,
                operation_id=UUID(int=77),
            ),
        ),
    )
    phase = ProductPhaseClock(
        phase="strategy",
        started_at=ended,
        deadline_at=ended
        + timedelta(seconds=before.inventory.phases[len(rows)].seconds),
    )
    checkpoint = ProductJobCheckpoint.model_validate(
        {**before.model_dump(), "completed": rows, "current": phase}
    )
    return captured, attempt, checkpoint, quote


@pytest.mark.parametrize("original_only", [False, True])
def test_slow_news_has_its_own_time_and_reads_never_renew_strategy(
    original_only: bool,
) -> None:
    captured, attempt, checkpoint, quote = strategy_ready(original_only)
    phase = checkpoint.current
    assert phase is not None
    evidence = checkpoint.model_dump_json(), attempt.model_dump_json()
    for delay in (0, 10, 330):
        assert (
            strategy_phase_deadline(
                captured.execution,
                context(),
                attempt,
                checkpoint,
                quote,
                now=phase.started_at + timedelta(seconds=delay),
            )
            == phase.deadline_at
        )
    assert (checkpoint.model_dump_json(), attempt.model_dump_json()) == evidence
    if captured.collection is not None:
        old_cutoff = captured.collection.created_at + timedelta(
            seconds=captured.collection.collection_seconds + 330 + 270 + 30
        )
        assert phase.deadline_at > old_cutoff


@pytest.mark.parametrize("original_only", [False, True])
@pytest.mark.parametrize("delay", [-1, 331, 630, 631])
def test_no_future_expired_or_insufficient_model_and_close_allowance(
    original_only: bool, delay: int
) -> None:
    captured, attempt, checkpoint, quote = strategy_ready(original_only)
    phase = checkpoint.current
    assert phase is not None
    with pytest.raises(ResearchCostUnavailable):
        strategy_phase_deadline(
            captured.execution,
            context(),
            attempt,
            checkpoint,
            quote,
            now=phase.started_at + timedelta(seconds=delay),
        )


@pytest.mark.parametrize("original_only", [False, True])
def test_news_cannot_be_bypassed_by_using_the_product_deadline(
    original_only: bool,
) -> None:
    captured, quote, checkpoint = prepared(original_only=original_only)
    assert checkpoint.current is not None
    with pytest.raises(ResearchCostUnavailable):
        strategy_phase_deadline(
            captured.execution,
            context(),
            captured.attempt,
            checkpoint,
            quote,
            now=checkpoint.current.started_at,
        )


@pytest.mark.parametrize("field", ["owner_user_id", "request_sha256", "plan_sha256"])
def test_cross_owner_request_and_plan_are_not_interchangeable(field: str) -> None:
    captured, attempt, checkpoint, quote = strategy_ready()
    assert checkpoint.current is not None
    altered = checkpoint.model_copy(
        update={field: UUID(int=99) if field == "owner_user_id" else "f" * 64}
    )
    with pytest.raises(ValueError):
        strategy_phase_deadline(
            captured.execution,
            context(),
            attempt,
            altered,
            quote,
            now=checkpoint.current.started_at,
        )


def test_recreated_execution_quote_cannot_replace_the_admitted_quote() -> None:
    captured, attempt, checkpoint, quote = strategy_ready()
    assert checkpoint.current is not None
    recreated = ProductJobQuote.automatic(captured.execution)
    assert recreated.sha256 != quote.sha256
    with pytest.raises(
        ValueError, match="Checkpoint differs from its frozen product binding"
    ):
        strategy_phase_deadline(
            captured.execution,
            context(),
            attempt,
            checkpoint,
            recreated,
            now=checkpoint.current.started_at,
        )


def test_consumed_strategy_and_not_entered_phase_do_not_restart() -> None:
    captured, attempt, checkpoint, quote = strategy_ready()
    phase = checkpoint.current
    assert phase is not None
    charged = attempt.dispatch("strategic_synthesis", phase.started_at)
    for parent, receipt in (
        (charged, checkpoint),
        (attempt, checkpoint.model_copy(update={"current": None})),
    ):
        with pytest.raises(ResearchCostUnavailable):
            strategy_phase_deadline(
                captured.execution,
                context(),
                parent,
                receipt,
                quote,
                now=phase.started_at,
            )
    with pytest.raises(ValueError):
        strategy_phase_deadline(
            captured.execution,
            replace(context(), attempt_id=UUID(int=99)),
            attempt,
            checkpoint,
            quote,
            now=phase.started_at,
        )
