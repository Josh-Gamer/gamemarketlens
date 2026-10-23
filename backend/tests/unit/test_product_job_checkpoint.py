"""Pure checkpoint receipts; no SQL custody, worker admission or provider calls."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.daily_product_usage import ProductAttempt, VerifiedNewsAbsence
from game_market_intel.product_job_checkpoint import (
    CompletedProductPhase,
    ProductJobCheckpoint,
    ProductPhaseClock,
    ProductPhaseReference,
)
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext

if TYPE_CHECKING:
    from test_automatic_news_planning import attempt, news_policy
    from test_automatic_research_planning import compile
else:
    from tests.unit.test_automatic_news_planning import attempt, news_policy
    from tests.unit.test_automatic_research_planning import compile


def frozen() -> tuple[AutomaticResearchPlan, ProductJobQuote, ProductAttempt]:
    candidate = compile(
        news_policy(version="uniform-research-policy-v7"), translate=True
    )
    quote = ProductJobQuote.automatic(candidate)
    issued = candidate.created_at + timedelta(seconds=5)
    plan = AutomaticResearchPlan.model_validate(
        {
            **candidate.model_dump(),
            "created_at": issued,
            "model_plan": candidate.policy.model_plan(candidate.owner_user_id, issued),
        }
    )
    return plan, quote, attempt(plan)


def context(plan: AutomaticResearchPlan) -> ProductExecutionContext:
    return ProductExecutionContext(
        plan.owner_user_id, plan.attempt_id, plan.request_sha256
    )


def root_saved(value: ProductAttempt) -> ProductAttempt:
    for name in ("extraction", "synthesis"):
        assert name in {"extraction", "synthesis"}
        value = value.dispatch(name, value.created_at).settle(name, 1, value.created_at)
    return value.bind_original("report-000000000001", "b" * 64, value.created_at)


def receipt(
    plan: AutomaticResearchPlan,
    quote: ProductJobQuote,
    *,
    prefix: int = 0,
    entered: bool = True,
) -> ProductJobCheckpoint:
    inventory = ProductJobPhaseInventory.automatic(plan)
    clocks = [
        ProductPhaseClock(
            phase=row.phase,
            started_at=plan.created_at + timedelta(seconds=index * 10),
            deadline_at=plan.created_at + timedelta(seconds=index * 10 + row.seconds),
        )
        for index, row in enumerate(inventory.phases)
    ]
    kinds = ("original", "collection", "news", "strategy", "translation")
    completed = tuple(
        CompletedProductPhase.model_validate(
            {
                **clock.model_dump(),
                "completed_at": clock.started_at + timedelta(seconds=2),
                "reference": {
                    "kind": kinds[index],
                    "report_id": "report-000000000001",
                    "content_sha256": "b" * 64 if index == 0 else "c" * 64,
                    "operation_id": None if index == 0 else UUID(int=index),
                },
            }
        )
        for index, clock in enumerate(clocks[:prefix])
    )
    return ProductJobCheckpoint(
        owner_user_id=plan.owner_user_id,
        request_id=plan.attempt_id,
        request_sha256=plan.request_sha256,
        quote_sha256=quote.sha256,
        plan_sha256=plan.sha256,
        execution_started_at=plan.created_at,
        execution_deadline=plan.deadline_at,
        inventory=inventory,
        completed=completed,
        current=clocks[prefix] if entered and prefix < len(clocks) else None,
    )


def test_accepted_quote_and_issued_plan_have_distinct_exact_clocks() -> None:
    plan, quote, value = frozen()
    checkpoint = receipt(plan, quote)
    checkpoint.require_bound(context(plan), quote, plan, value)
    assert quote.quoted_at < plan.created_at
    assert quote.sha256 != ProductJobQuote.automatic(plan).sha256
    assert checkpoint.execution_deadline == value.expires_at == plan.deadline_at
    with pytest.raises(ValueError, match="frozen product binding"):
        checkpoint.require_bound(
            context(plan), ProductJobQuote.automatic(plan), plan, value
        )


def test_historical_read_does_not_rebase_or_require_a_live_session() -> None:
    plan, quote, value = frozen()
    checkpoint = receipt(plan, quote, prefix=1, entered=False)
    saved = root_saved(value)
    raw = checkpoint.model_dump_json()
    reread = ProductJobCheckpoint.model_validate_json(raw)
    reread.require_bound(context(plan), quote, plan, saved)
    reread.require_continuation(checkpoint)
    assert reread.model_dump_json() == raw
    assert reread.current is None and reread.next_phase == "competition_collection"
    assert "next_phase" not in reread.model_dump()


@pytest.mark.parametrize("field", ["quote_sha256", "plan_sha256", "request_sha256"])
def test_receipt_cannot_retarget_frozen_hashes(field: str) -> None:
    plan, quote, value = frozen()
    data = receipt(plan, quote).model_dump()
    changed = ProductJobCheckpoint.model_validate({**data, field: "d" * 64})
    with pytest.raises(ValueError, match="frozen product binding"):
        changed.require_bound(context(plan), quote, plan, value)


@pytest.mark.parametrize("which", ["context", "attempt", "plan"])
def test_foreign_owned_records_are_rejected(which: str) -> None:
    plan, quote, value = frozen()
    checkpoint = receipt(plan, quote)
    execution = context(plan)
    if which == "context":
        execution = ProductExecutionContext(
            UUID(int=99), plan.attempt_id, plan.request_sha256
        )
    elif which == "attempt":
        value = ProductAttempt.model_validate(
            {**value.model_dump(), "owner_user_id": UUID(int=99)}
        )
    else:
        plan = compile(
            news_policy(version="uniform-research-policy-v7"), owner=99, translate=True
        )
    with pytest.raises(ValueError):
        checkpoint.require_bound(execution, quote, plan, value)


@pytest.mark.parametrize(
    "mode", ["skip", "duplicate", "extended", "late", "overlap", "headroom", "kind"]
)
def test_invalid_prefix_and_phase_clocks_fail_closed(mode: str) -> None:
    plan, quote, _ = frozen()
    data = receipt(plan, quote, prefix=2).model_dump()
    rows = list(data["completed"])
    if mode == "skip":
        rows.pop(0)
    elif mode == "duplicate":
        rows[1] = rows[0]
    elif mode == "extended":
        data["current"]["deadline_at"] += timedelta(seconds=1)
    elif mode == "late":
        rows[0]["completed_at"] = rows[0]["deadline_at"]
    elif mode == "overlap":
        rows[1]["started_at"] = rows[0]["started_at"]
        rows[1]["deadline_at"] = rows[1]["started_at"] + timedelta(seconds=588)
    elif mode == "headroom":
        data["current"]["started_at"] += timedelta(seconds=1800)
        data["current"]["deadline_at"] += timedelta(seconds=1800)
    else:
        rows[1]["reference"]["kind"] = "news"
    with pytest.raises(ValidationError):
        ProductJobCheckpoint.model_validate({**data, "completed": tuple(rows)})


@pytest.mark.parametrize(
    "change",
    [{"unexpected": True}, {"content_sha256": "bad"}, {"operation_id": UUID(int=0)}],
)
def test_saved_references_are_bounded_and_closed(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ProductPhaseReference.model_validate(
            {
                "kind": "original",
                "report_id": "report-000000000001",
                "content_sha256": "b" * 64,
                **change,
            }
        )


def test_journal_and_original_are_cross_checked_but_never_marked_complete() -> None:
    plan, quote, value = frozen()
    checkpoint = receipt(plan, quote, prefix=1)
    with pytest.raises(ValueError, match="saved original"):
        checkpoint.require_bound(context(plan), quote, plan, value)
    saved = root_saved(value)
    checkpoint.require_bound(context(plan), quote, plan, saved)
    news = receipt(plan, quote, prefix=3, entered=False)
    with pytest.raises(ValueError, match="contradicts its journal"):
        news.require_bound(context(plan), quote, plan, saved)
    assert saved.result is None and not saved.successful_report
    assert saved.stages[2].state == "planned"


def test_no_evidence_requires_the_exact_journal_outcome_kind() -> None:
    plan, quote, value = frozen()
    saved = root_saved(value)
    assert saved.original is not None
    absence = VerifiedNewsAbsence(
        owner_user_id=plan.owner_user_id,
        attempt_id=plan.attempt_id,
        request_sha256=plan.request_sha256,
        execution_sha256=plan.sha256,
        news_plan_sha256="d" * 64,
        collection_sha256="e" * 64,
        original=saved.original,
        verified_at=plan.created_at + timedelta(seconds=21),
    )
    saved = saved.accept_news_absence(absence)
    checkpoint = receipt(plan, quote, prefix=3, entered=False)
    with pytest.raises(ValueError, match="contradicts its journal"):
        checkpoint.require_bound(context(plan), quote, plan, saved)
    data = checkpoint.model_dump()
    rows = list(data["completed"])
    rows[2]["reference"]["kind"] = "news_absence"
    changed = ProductJobCheckpoint.model_validate({**data, "completed": tuple(rows)})
    changed.require_bound(context(plan), quote, plan, saved)
    assert saved.result is None and not saved.successful_report
    assert saved.news_absence == absence


def test_first_entry_clock_survives_completion_and_reauthentication() -> None:
    plan, quote, _ = frozen()
    entered = receipt(plan, quote, prefix=1)
    paused = receipt(plan, quote, prefix=2, entered=False)
    paused.require_continuation(entered)
    next_entered = receipt(plan, quote, prefix=2)
    next_entered.require_continuation(paused)
    reread = ProductJobCheckpoint.model_validate_json(next_entered.model_dump_json())
    reread.require_continuation(next_entered)
    assert reread.current == next_entered.current
    data = next_entered.model_dump()
    data["current"]["started_at"] += timedelta(seconds=1)
    data["current"]["deadline_at"] += timedelta(seconds=1)
    reset = ProductJobCheckpoint.model_validate(data)
    with pytest.raises(ValueError, match="resets an entered phase"):
        reset.require_continuation(next_entered)
    with pytest.raises(ValueError, match="resets an entered phase"):
        paused.require_continuation(next_entered)


@pytest.mark.parametrize("mode", ["truncate", "reference", "quote"])
def test_continuation_cannot_erase_or_rewrite_history(mode: str) -> None:
    plan, quote, _ = frozen()
    previous = receipt(plan, quote, prefix=2, entered=False)
    if mode == "truncate":
        revised = receipt(plan, quote, prefix=1, entered=False)
    else:
        data = previous.model_dump()
        if mode == "quote":
            data["quote_sha256"] = "d" * 64
        else:
            data["completed"][1]["reference"]["content_sha256"] = "d" * 64
        revised = ProductJobCheckpoint.model_validate(data)
    with pytest.raises(ValueError, match="rewrites frozen history"):
        revised.require_continuation(previous)


def test_full_prefix_is_a_structural_receipt_not_complete_product_success() -> None:
    plan, quote, value = frozen()
    completed = receipt(plan, quote, prefix=5)
    assert completed.current is None and completed.next_phase is None
    with pytest.raises(ValueError, match="saved original"):
        completed.require_bound(context(plan), quote, plan, value)
    assert not value.successful_report and value.result is None
