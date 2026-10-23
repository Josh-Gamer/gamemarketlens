"""Fixed C phase clocks and source waiting cannot borrow later-stage time."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.product_job_checkpoint import (
    CompletedProductPhase,
    ProductJobCheckpoint,
    ProductPhaseClock,
    ProductPhaseReference,
)
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_news_phase import prepare_news_phase
from game_market_intel.source_scheduling import SourceWaitRejected

if TYPE_CHECKING:
    from test_automatic_news_inputs import document
    from test_automatic_research_planning import context
    from test_news_source_turns import Probe
else:
    from tests.unit.test_automatic_news_inputs import document
    from tests.unit.test_automatic_research_planning import context
    from tests.unit.test_news_source_turns import Probe


def prepared(
    *,
    original_only: bool = False,
) -> tuple[AutomaticNewsInput, ProductJobQuote, ProductJobCheckpoint]:
    captured = AutomaticNewsInput.capture(document(original_only=original_only))
    execution, attempt = captured.execution, captured.attempt
    assert attempt.original is not None
    quote = ProductJobQuote.automatic(execution)
    inventory = ProductJobPhaseInventory.automatic(execution)
    root = attempt.original
    completed = [
        CompletedProductPhase(
            phase="research",
            started_at=execution.created_at,
            deadline_at=execution.created_at
            + timedelta(seconds=inventory.phases[0].seconds),
            completed_at=root.bound_at,
            reference=ProductPhaseReference(
                kind="original",
                report_id=root.report_id,
                content_sha256=root.content_sha256,
            ),
        )
    ]
    ending = root.bound_at
    if captured.collection is not None:
        collection = captured.collection
        assert collection.closed_at is not None and collection.bundle_sha256 is not None
        ending = collection.closed_at
        completed.append(
            CompletedProductPhase(
                phase="competition_collection",
                started_at=root.bound_at,
                deadline_at=root.bound_at
                + timedelta(seconds=inventory.phases[1].seconds),
                completed_at=ending,
                reference=ProductPhaseReference(
                    kind="collection",
                    report_id=root.report_id,
                    content_sha256=collection.bundle_sha256,
                    operation_id=captured.run_id,
                ),
            )
        )
    start = ending + timedelta(seconds=1)
    clock = ProductPhaseClock(
        phase="news",
        started_at=start,
        deadline_at=start + timedelta(seconds=inventory.phases[len(completed)].seconds),
    )
    checkpoint = ProductJobCheckpoint(
        owner_user_id=execution.owner_user_id,
        request_id=execution.attempt_id,
        request_sha256=execution.request_sha256,
        quote_sha256=quote.sha256,
        plan_sha256=execution.sha256,
        execution_started_at=execution.created_at,
        execution_deadline=execution.deadline_at,
        inventory=inventory,
        completed=tuple(completed),
        current=clock,
    )
    return captured, quote, checkpoint


@pytest.mark.parametrize("original_only", [False, True])
def test_delayed_preparation_keeps_first_entry_window_and_remaining_budget(
    original_only: bool,
) -> None:
    captured, quote, checkpoint = prepared(original_only=original_only)
    assert checkpoint.current is not None
    first = checkpoint.current.started_at
    before = checkpoint.model_dump_json(), captured.attempt.model_dump_json()
    earlier = prepare_news_phase(
        captured,
        context(),
        captured.execution.policy,
        quote,
        checkpoint,
        now=first + timedelta(seconds=1),
    )
    later = prepare_news_phase(
        captured,
        context(),
        captured.execution.policy,
        quote,
        checkpoint,
        now=first + timedelta(seconds=70),
    )
    assert earlier == later and earlier.sha256 == later.sha256
    assert earlier.plan is not None
    assert earlier.created_at == earlier.plan.created_at == first
    assert all(source.request.window_end == first for source in earlier.plan.sources)
    assert earlier.plan.deadline_at <= checkpoint.current.deadline_at
    assert before == (checkpoint.model_dump_json(), captured.attempt.model_dump_json())


def test_delayed_preparation_does_not_restart_an_expired_source_window() -> None:
    captured, quote, checkpoint = prepared(original_only=True)

    async def scenario() -> None:
        assert checkpoint.current is not None
        started = checkpoint.current.started_at
        now = started + timedelta(seconds=99)
        before = captured.attempt.model_dump_json()
        binding = prepare_news_phase(
            captured, context(), captured.execution.policy, quote, checkpoint, now=now
        )
        assert binding.plan is not None and binding.plan.collection_seconds == 98
        assert binding.plan.deadline_at == checkpoint.current.deadline_at
        assert binding.plan.deadline_at > now
        probe = Probe()
        probe.plan, probe.now = binding.plan, now
        with pytest.raises(SourceWaitRejected) as rejected:
            await probe.turns().acquire(binding.plan.sources[0])
        assert rejected.value.outcome_reason == "source_wait_expired"
        assert not probe.states and not probe.requests and not probe.observations
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0
        assert captured.attempt.model_dump_json() == before

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "case", ["not_entered", "future", "expired", "owner", "quote", "plan"]
)
def test_wrong_phase_authority_does_not_rebase_or_prepare(case: str) -> None:
    captured, quote, checkpoint = prepared()
    assert checkpoint.current is not None
    now = checkpoint.current.started_at
    data: dict[str, Any] = checkpoint.model_dump()
    if case == "not_entered":
        data["current"] = None
    elif case == "future":
        now -= timedelta(microseconds=1)
    elif case == "expired":
        now = checkpoint.current.deadline_at
    elif case == "owner":
        data["owner_user_id"] = UUID(int=99)
    else:
        data[f"{case}_sha256"] = "f" * 64
    changed = ProductJobCheckpoint.model_validate(data)
    with pytest.raises(ValueError):
        prepare_news_phase(
            captured,
            context(),
            captured.execution.policy,
            quote,
            changed,
            now=now,
        )


@pytest.mark.parametrize("field", ["content_sha256", "operation_id"])
def test_collection_reference_must_identify_captured_output(field: str) -> None:
    captured, quote, checkpoint = prepared()
    assert checkpoint.current is not None
    data = checkpoint.model_dump()
    data["completed"][1]["reference"][field] = (
        "f" * 64 if field == "content_sha256" else UUID(int=999)
    )
    changed = ProductJobCheckpoint.model_validate(data)
    with pytest.raises(ValueError, match="saved collection"):
        prepare_news_phase(
            captured,
            context(),
            captured.execution.policy,
            quote,
            changed,
            now=checkpoint.current.started_at,
        )


def test_current_policy_is_not_replaced_by_old_phase_authority() -> None:
    captured, quote, checkpoint = prepared()
    assert checkpoint.current is not None
    policy = captured.execution.policy.model_copy(
        update={"authorization_reference": "revoked"}
    )
    with pytest.raises(ValueError, match="no longer current"):
        prepare_news_phase(
            captured,
            context(),
            policy,
            quote,
            checkpoint,
            now=checkpoint.current.started_at + timedelta(seconds=10),
        )


@pytest.mark.parametrize("case", ["future", "before_root", "before_collection"])
def test_unbound_clock_cannot_precede_its_custody(case: str) -> None:
    captured, _, checkpoint = prepared()
    assert checkpoint.current is not None and captured.attempt.original is not None
    now = checkpoint.current.started_at
    started = (
        now + timedelta(seconds=1)
        if case == "future"
        else captured.attempt.original.bound_at - timedelta(seconds=1)
        if case == "before_root"
        else captured.attempt.original.bound_at
    )
    with pytest.raises(ValueError):
        captured.prepare(
            context(), captured.execution.policy, now=now, started_at=started
        )
