"""The post-C strategy clock is fixed, owned and large enough before dispatch."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import (
    CompletedProductPhase,
    ProductJobCheckpoint,
    ProductPhaseClock,
    ProductPhaseReference,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.automatic_strategy_phase import strategy_phase_deadline

if TYPE_CHECKING:
    from test_automatic_research_planning import context
    from test_news_phase_preparation import prepared
else:
    from tests.unit.test_automatic_research_planning import context
    from tests.unit.test_news_phase_preparation import prepared


def strategy_ready(
    original_only: bool = False,
) -> tuple[AutomaticNewsInput, ProductAttempt, ProductJobCheckpoint, ProductJobQuote]:
    captured, quoted, before = prepared(original_only=original_only)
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
