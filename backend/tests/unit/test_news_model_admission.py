"""C admission keeps evidence, original identity and unknown commits distinct."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.research_reports.news_model_input import prepare_news_model_input
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.storage.postgresql.news_cost_execution import (
    PostgresqlNewsModelCostRepository,
)
from game_market_intel.storage.postgresql.news_model_admission import NewsModelAdmission

if TYPE_CHECKING:
    from test_automatic_research_planning import context
    from test_daily_product_execution import transaction
    from test_news_model_input import fresh
else:
    from tests.unit.test_automatic_research_planning import context
    from tests.unit.test_daily_product_execution import transaction
    from tests.unit.test_news_model_input import fresh


def setup(*, original_only: bool = False, empty: bool = False) -> tuple[Any, ...]:
    captured, quote, checkpoint, journal, projections, now = fresh(
        original_only=original_only, empty=empty
    )
    prepared = prepare_news_model_input(
        captured,
        context(),
        captured.execution.policy,
        quote,
        checkpoint,
        journal,
        projections,
        now=now,
    )
    unit = transaction()
    active: list[bool] = []

    def enter() -> Any:
        active.append(True)
        return unit

    def leave(*_args: Any) -> bool:
        active.pop()
        return False

    unit.__enter__.side_effect = enter
    unit.__exit__.side_effect = leave
    factory, queue = Mock(return_value=unit), Mock()
    proof = BusinessSessionAuthorization(
        context().owner_user_id, UUID(int=701), bytes(32), now + timedelta(hours=1)
    )
    lease = ProductJobLease(
        owner_user_id=context().owner_user_id,
        request_id=context().attempt_id,
        request_sha256=context().request_sha256,
        worker_id=UUID(int=702),
        fence=1,
        claimed_at=now,
        expires_at=now + timedelta(seconds=30),
    )

    def acquire(*_args: Any, **_kwargs: Any) -> None:
        assert not active and unit.commit.call_count == 1
        assert unit.daily_products.operation.call_args.kwargs == {"bind": True}
        unit.news_model_cost.reserve.assert_not_called()

    queue.acquire.side_effect = acquire
    unit.news_model_cost.reserve.side_effect = lambda value, operation: (
        value.model_binding(operation, now=now + timedelta(seconds=7))
    )
    return prepared, now, unit, factory, queue, proof, lease


@pytest.mark.parametrize("original_only", [False, True])
def test_wait_has_no_transaction_or_fee_and_only_confirmed_commit_returns(
    original_only: bool,
) -> None:
    prepared, now, unit, factory, queue, proof, lease = setup(
        original_only=original_only
    )
    with product_job_execution_scope(lease, proof, now=now):
        result = NewsModelAdmission(factory, queue, clock=lambda: now).reserve(prepared)
    assert result.binding.created_at == now + timedelta(seconds=7)
    assert result.operation.product == context()
    assert result.operation.authorization == proof
    assert result.records == prepared.records
    assert result.operation.policy == result.binding.cost
    assert result.operation.operation_id == result.binding.operation_id
    assert unit.commit.call_count == 2
    unit.daily_products.operation.assert_called_once_with(
        context(), "news", result.binding.operation_id, bind=True
    )
    unit.daily_products.validate_news_execution_budget.assert_called_once_with(
        context()
    )
    queue.cancel.assert_not_called()
    unit.model_executions.record.assert_not_called()


@pytest.mark.parametrize("reason", ["queue_full", "queue_expired", "queue_duplicate"])
def test_queue_refusal_returns_no_reservation_or_retry(reason: Any) -> None:
    prepared, now, unit, factory, queue, proof, lease = setup()
    queue.acquire.side_effect = ModelQueueUnavailable(reason)
    with product_job_execution_scope(lease, proof, now=now):
        with pytest.raises(ModelQueueUnavailable) as caught:
            NewsModelAdmission(factory, queue, clock=lambda: now).reserve(prepared)
    assert caught.value.reason == reason
    unit.news_model_cost.reserve.assert_not_called()
    assert unit.commit.call_count == 1 and queue.acquire.call_count == 1
    queue.cancel.assert_not_called()  # The shared acquire owns its own cleanup.


@pytest.mark.parametrize("fault", ["lock", "reserve", "budget", "commit"])
def test_reservation_fault_cannot_return_a_call_capability(fault: str) -> None:
    prepared, now, unit, factory, queue, proof, lease = setup()
    if fault == "lock":
        unit.daily_products.lock_execution.side_effect = RuntimeError("locked")
    elif fault == "reserve":
        unit.news_model_cost.reserve.side_effect = RuntimeError("write failed")
    elif fault == "budget":

        def reject_budget(_context: object) -> None:
            unit.news_model_cost.reserve.assert_called_once()
            raise ResearchCostUnavailable()

        unit.daily_products.validate_news_execution_budget.side_effect = reject_budget
    else:
        unit.commit.side_effect = [None, RuntimeError("acknowledgement lost")]
    expected = ResearchCostUncertain if fault == "commit" else ResearchCostUnavailable
    with product_job_execution_scope(lease, proof, now=now), pytest.raises(expected):
        NewsModelAdmission(factory, queue, clock=lambda: now).reserve(prepared)
    assert queue.acquire.call_count == 1
    if fault == "commit":
        queue.cancel.assert_not_called()
    else:
        assert unit.commit.call_count == 1  # Only the operation link committed.
        queue.cancel.assert_called_once()
    unit.model_executions.record.assert_not_called()


def test_wrong_operation_in_reservation_receipt_rolls_back_before_commit() -> None:
    prepared, now, unit, factory, queue, proof, lease = setup()
    unit.news_model_cost.reserve.side_effect = lambda value, _: value.model_binding(
        UUID(int=770), now=now
    )
    with (
        product_job_execution_scope(lease, proof, now=now),
        pytest.raises(ResearchCostUnavailable),
    ):
        NewsModelAdmission(factory, queue, clock=lambda: now).reserve(prepared)
    assert unit.commit.call_count == 1
    unit.daily_products.validate_news_execution_budget.assert_not_called()
    queue.cancel.assert_called_once()
    unit.model_executions.record.assert_not_called()


@pytest.mark.parametrize("commit_failure", [False, True])
def test_link_failure_never_enters_model_queue(commit_failure: bool) -> None:
    prepared, now, unit, factory, queue, proof, lease = setup()
    if commit_failure:
        unit.commit.side_effect = RuntimeError("acknowledgement lost")
    else:
        unit.daily_products.operation.side_effect = ResearchCostUnavailable()
    expected = ResearchCostUncertain if commit_failure else ResearchCostUnavailable
    with product_job_execution_scope(lease, proof, now=now), pytest.raises(expected):
        NewsModelAdmission(factory, queue, clock=lambda: now).reserve(prepared)
    queue.acquire.assert_not_called()
    queue.cancel.assert_not_called()
    unit.news_model_cost.reserve.assert_not_called()


@pytest.mark.parametrize("after_wait", [False, True])
def test_cancel_before_reserve_never_holds_c_model_money(after_wait: bool) -> None:
    prepared, now, unit, factory, queue, proof, lease = setup()
    cancelled = Mock(side_effect=[False, True] if after_wait else [True])
    with product_job_execution_scope(lease, proof, now=now):
        with pytest.raises(ResearchCostUnavailable):
            NewsModelAdmission(factory, queue, clock=lambda: now).reserve(
                prepared, cancelled=cancelled
            )
    unit.news_model_cost.reserve.assert_not_called()
    assert queue.acquire.call_count == int(after_wait)
    assert queue.cancel.call_count == int(after_wait)


def test_no_evidence_never_binds_queues_or_reserves() -> None:
    prepared, now, unit, factory, queue, proof, lease = setup(empty=True)
    with product_job_execution_scope(lease, proof, now=now), pytest.raises(ValueError):
        NewsModelAdmission(factory, queue, clock=lambda: now).reserve(prepared)
    factory.assert_not_called()
    queue.acquire.assert_not_called()
    unit.news_model_cost.reserve.assert_not_called()


def test_product_context_without_current_worker_is_not_admission() -> None:
    prepared, now, _unit, factory, queue, proof, _lease = setup()
    with authorization_scope(proof), product_execution_scope(context()):
        with pytest.raises(SessionAuthorizationRequired):
            NewsModelAdmission(factory, queue, clock=lambda: now).reserve(prepared)
    factory.assert_not_called()
    queue.acquire.assert_not_called()


def test_session_change_during_wait_cancels_unreserved_ticket() -> None:
    prepared, now, unit, factory, queue, proof, lease = setup()
    with (
        product_job_execution_scope(lease, proof, now=now),
        patch(
            "game_market_intel.storage.postgresql.news_model_admission."
            "current_authorization",
            side_effect=[proof, None],
        ),
        pytest.raises(SessionAuthorizationRequired),
    ):
        NewsModelAdmission(factory, queue, clock=lambda: now).reserve(prepared)
    unit.news_model_cost.reserve.assert_not_called()
    queue.cancel.assert_called_once()


def test_cleanup_uncertainty_is_not_silently_zero_or_retried() -> None:
    prepared, now, unit, factory, queue, proof, lease = setup()
    unit.news_model_cost.reserve.side_effect = ResearchCostUnavailable()
    queue.cancel.side_effect = RuntimeError("cleanup unavailable")
    with product_job_execution_scope(lease, proof, now=now):
        with pytest.raises(ResearchCostUncertain):
            NewsModelAdmission(factory, queue, clock=lambda: now).reserve(prepared)
    assert queue.acquire.call_count == queue.cancel.call_count == 1


@pytest.mark.parametrize("receipt", [None, False, 1, "changed", "correct"])
def test_repository_requires_exact_reservation_receipt(receipt: Any) -> None:
    prepared, now, *_ = setup()
    operation = UUID(int=703)
    binding = prepared.model_binding(operation, now=now)
    session = Mock(spec=Session)
    session.scalar.side_effect = [
        now,
        binding.sha256 if receipt == "correct" else receipt,
    ]
    repository = PostgresqlNewsModelCostRepository(
        session, context().owner_user_id, lambda: None
    )
    if receipt == "correct":
        assert repository.reserve(prepared, operation) == binding
    else:
        with pytest.raises(ResearchCostUnavailable):
            repository.reserve(prepared, operation)
    session.commit.assert_not_called()


@pytest.mark.parametrize("stamp", [None, 1, "2026-10-24", datetime(2026, 10, 24)])
def test_repository_rejects_invalid_database_clock(stamp: Any) -> None:
    prepared, _now, *_ = setup()
    session = Mock(spec=Session)
    session.scalar.return_value = stamp
    repository = PostgresqlNewsModelCostRepository(
        session, context().owner_user_id, lambda: None
    )
    with pytest.raises(ResearchCostUnavailable):
        repository.reserve(prepared, UUID(int=703))
    assert session.scalar.call_count == 1
