"""Offline C atomic dispatch faults; no provider, database or live authority."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any, Literal, cast
from unittest.mock import MagicMock, Mock, call
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.news_provider import (
    NewsCostClient,
    NewsModelBinding,
)
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.news_cost_execution import (
    NewsModelCostExecution,
    PostgresqlNewsModelCostRepository,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_daily_product_execution import transaction
    from test_news_evidence import NOW
    from test_news_provider import Ledger, Transport, binding, run
    from test_news_relations import record
else:
    from tests.unit.test_daily_product_execution import transaction
    from tests.unit.test_news_evidence import NOW
    from tests.unit.test_news_provider import Ledger, Transport, binding, run
    from tests.unit.test_news_relations import record


def setup() -> tuple[Any, ...]:
    frozen = binding((record(),))
    unit = transaction()
    factory = Mock(return_value=unit)
    authorization = BusinessSessionAuthorization(
        frozen.owner_user_id, UUID(int=901), bytes(32), frozen.deadline_at
    )
    changed = Mock()
    with product_execution_scope(frozen.context):
        recorder = BoundModelExecution(
            factory,
            "news",
            frozen.operation_id,
            frozen.owner_user_id,
            authorization,
            on_change=changed,
        )
        operation = ResearchCostOperation(
            frozen.operation_id,
            frozen.owner_user_id,
            frozen.cost,
            authorization=authorization,
            execution=recorder,
        )
    execution = NewsModelCostExecution(factory, operation, frozen)
    return frozen, unit, factory, recorder, operation, execution, changed


@pytest.mark.parametrize("stage", ["extraction", "synthesis"])
@pytest.mark.parametrize(
    "fault", ["none", "lock", "fee", "budget", "record", "journal", "commit"]
)
def test_atomic_dispatch_gives_no_permit_before_known_commit(
    stage: CostStage, fault: str
) -> None:
    frozen, unit, factory, recorder, operation, execution, changed = setup()
    request = ModelRequestBinding(
        operation_id=frozen.operation_id,
        stage=stage,
        model=frozen.cost.model,
        request_sha256="c" * 64,
    )
    targets = {
        "lock": unit.daily_products.lock_execution,
        "fee": unit.news_model_cost.command,
        "budget": unit.daily_products.validate_news_execution_budget,
        "record": unit.model_executions.record,
        "journal": unit.daily_products.claim_bound,
        "commit": unit.commit,
    }
    if fault != "none":
        targets[fault].side_effect = TimeoutError("Synthetic fault.")
    with product_execution_scope(frozen.context):
        if fault == "none":
            execution.dispatch_product(operation, request)
            assert recorder._uncalled == request
            changed.assert_called_once_with()
        else:
            with pytest.raises(
                ResearchCostUncertain if fault == "commit" else ResearchCostUnavailable
            ):
                execution.dispatch_product(operation, request)
            assert recorder._uncalled is None
            changed.assert_not_called()
    factory.assert_called_once_with(frozen.owner_user_id)
    if fault in {"lock", "fee", "record", "journal"}:
        unit.commit.assert_not_called()
    if fault == "none":
        calls = unit.mock_calls
        assert (
            calls.index(call.news_model_cost.command(frozen, "dispatch", stage, None))
            < calls.index(
                call.daily_products.validate_news_execution_budget(frozen.context)
            )
            < calls.index(call.model_executions.record("news", request, None))
            < calls.index(
                call.daily_products.claim_bound(
                    frozen.context, "news", request, frozen.cost
                )
            )
            < calls.index(call.commit())
        )


@pytest.mark.parametrize("fault", ["none", "fee", "record", "journal", "commit"])
def test_news_transport_runs_only_after_atomic_commit_and_outside_transaction(
    fault: str,
) -> None:
    frozen, unit, factory, recorder, operation, execution, changed = setup()
    records = (record(),)
    ledger = Ledger(frozen, Mock())
    opened = False

    def enter() -> Any:
        nonlocal opened
        assert not opened
        opened = True
        return unit

    def leave(*_: object) -> bool:
        nonlocal opened
        opened = False
        return False

    unit.__enter__.side_effect = enter
    unit.__exit__.side_effect = leave

    def command(_binding: object, action: str, stage: str, _amount: object) -> None:
        if action == "dispatch":
            if fault == "fee":
                raise ValueError("Synthetic fee fault.")
            ledger.events.append("dispatch:" + stage)

    unit.news_model_cost.command.side_effect = command
    if fault == "record":
        unit.model_executions.record.side_effect = ValueError(
            "Synthetic receipt fault."
        )
    if fault == "journal":
        unit.daily_products.claim_bound.side_effect = ValueError(
            "Synthetic journal fault."
        )
    if fault == "commit":
        unit.commit.side_effect = TimeoutError("Synthetic unknown commit.")

    class CheckedTransport(Transport):
        def create(self, **request: Any) -> dict[str, Any]:
            assert not opened and recorder._uncalled is not None
            assert unit.commit.call_count > len(self.requests)
            return super().create(**request)

    transport = CheckedTransport(ledger, records)
    with product_execution_scope(frozen.context):
        client = NewsCostClient(
            cast(OpenAIClient, transport),
            execution,
            operation,
            frozen,
            records,
            clock=lambda: NOW,
            check=lambda: None,
        )
        if fault == "none":
            run(client, records)
            assert len(transport.requests) == 2
            assert unit.daily_products.settle_bound.call_count == 2
            assert [
                c.args[1]
                for c in unit.model_executions.record.call_args_list
                if c.args[2] is None
            ] == [c.args[2] for c in unit.daily_products.claim_bound.call_args_list]
        else:
            with pytest.raises(ProviderExecutionError):
                run(client, records)
            assert isinstance(
                client.failure,
                ResearchCostUncertain if fault == "commit" else ResearchCostUnavailable,
            )
            assert transport.requests == []
            unit.daily_products.settle_bound.assert_not_called()
    assert not opened


@pytest.mark.parametrize("fault", ["none", "binding", "fees"])
def test_preflight_releases_each_lock_and_never_grants_dispatch(fault: str) -> None:
    frozen, _unit, factory, recorder, operation, execution, _changed = setup()
    first, second = transaction(), transaction()
    factory.side_effect = [first, second]
    events: list[str] = []

    def leave_first(*_: object) -> Literal[False]:
        events.append("released")
        return False

    first.__exit__.side_effect = leave_first

    def enter_second() -> Any:
        assert events == ["released"]
        return second

    second.__enter__.side_effect = enter_second
    if fault == "binding":
        first.daily_products.operation.side_effect = ResearchCostUnavailable()
    if fault == "fees":
        second.news_model_cost.require_binding.side_effect = ResearchCostUnavailable()
    with product_execution_scope(frozen.context):
        if fault == "none":
            execution.require_news(frozen)
        else:
            with pytest.raises(ResearchCostUnavailable):
                execution.require_news(frozen)
    first.daily_products.operation.assert_called_once_with(
        frozen.context, "news", frozen.operation_id
    )
    first.__exit__.assert_called_once()
    first.commit.assert_not_called()
    second.commit.assert_not_called()
    first.model_executions.record.assert_not_called()
    second.model_executions.record.assert_not_called()
    assert recorder._uncalled is None
    assert factory.call_args_list == [call(frozen.owner_user_id)] * (
        1 if fault == "binding" else 2
    )
    if fault != "binding":
        second.daily_products.lock_execution.assert_called_once_with(required=True)
        second.news_model_cost.require_binding.assert_called_once_with(frozen)
        second.__exit__.assert_called_once()


def test_successful_preflight_cannot_bypass_later_revocation() -> None:
    frozen, unit, _factory, recorder, operation, execution, changed = setup()
    request = ModelRequestBinding(
        operation_id=frozen.operation_id,
        stage="extraction",
        model=frozen.cost.model,
        request_sha256="c" * 64,
    )
    with product_execution_scope(frozen.context):
        execution.require_news(frozen)
        unit.news_model_cost.command.side_effect = ResearchCostUnavailable()
        with pytest.raises(ResearchCostUnavailable):
            execution.dispatch_product(operation, request)
    unit.commit.assert_not_called()
    unit.model_executions.record.assert_not_called()
    unit.daily_products.claim_bound.assert_not_called()
    assert recorder._uncalled is None
    changed.assert_not_called()


def test_retargeted_operation_or_request_never_opens_transaction() -> None:
    frozen, unit, factory, recorder, operation, execution, changed = setup()
    request = ModelRequestBinding(
        operation_id=frozen.operation_id,
        stage="extraction",
        model=frozen.cost.model,
        request_sha256="c" * 64,
    )
    with pytest.raises(ResearchCostUnavailable):
        execution.require_news(frozen)
    with product_execution_scope(frozen.context):
        with pytest.raises(ResearchCostUnavailable):
            execution.dispatch_product(replace(operation), request)
        with pytest.raises(ResearchCostUnavailable):
            execution.dispatch(operation, "extraction")
        with pytest.raises(ResearchCostUnavailable):
            execution.dispatch_product(
                operation, request.model_copy(update={"operation_id": UUID(int=8)})
            )
    factory.assert_not_called()


@pytest.mark.parametrize("fault", ["none", "fee", "journal", "commit"])
def test_known_settlement_and_daily_cost_share_original_transaction(fault: str) -> None:
    frozen, unit, factory, recorder, operation, execution, changed = setup()
    if fault != "none":
        {
            "fee": unit.news_model_cost.command,
            "journal": unit.daily_products.settle_bound,
            "commit": unit.commit,
        }[fault].side_effect = TimeoutError("Synthetic settlement.")
    if fault == "none":
        execution.settle(operation, "synthesis", 3)
        unit.daily_products.settle_bound.assert_called_once_with(
            frozen.context, "news", frozen.operation_id, "synthesis", 3
        )
        unit.commit.assert_called_once()
    else:
        with pytest.raises(ResearchCostUncertain):
            execution.settle(operation, "synthesis", 3)
        if fault != "commit":
            unit.commit.assert_not_called()
    unit.news_model_cost.command.assert_called_once_with(
        frozen, "settle", "synthesis", 3
    )
    unit.model_executions.finish.assert_not_called()


@pytest.mark.parametrize("value", [True, False, None, 0, 1, "true"])
def test_repository_refuses_missing_or_nonboolean_binding(value: object) -> None:
    frozen = binding((record(),))
    session = MagicMock(spec=Session)
    session.scalar.return_value = value
    repo = PostgresqlNewsModelCostRepository(session, frozen.owner_user_id, Mock())
    if value is True:
        repo.require_binding(frozen)
    else:
        with pytest.raises(ResearchCostUnavailable):
            repo.require_binding(frozen)
    assert session.scalar.call_args.args[1]["digest"] == frozen.sha256
    statement = str(session.scalar.call_args.args[0])
    assert "news_model_cost_command" in statement and "'check',NULL,NULL" in statement
    assert "model_execution_item" not in statement
    session.commit.assert_not_called()


@pytest.mark.parametrize("action", ["dispatch", "settle", "close"])
@pytest.mark.parametrize("value", [True, False, None, 0, 1])
def test_idempotent_reply_is_not_a_dispatch_permit(
    action: Literal["dispatch", "settle", "close"], value: object
) -> None:
    frozen = binding((record(),))
    session = MagicMock(spec=Session)
    session.scalar.return_value = value
    repo = PostgresqlNewsModelCostRepository(session, frozen.owner_user_id, Mock())
    args: tuple[
        NewsModelBinding,
        Literal["dispatch", "settle", "close"],
        CostStage | None,
        int | None,
    ] = (
        frozen,
        action,
        None if action == "close" else "extraction",
        3 if action == "settle" else None,
    )
    if type(value) is bool and (value or action != "dispatch"):
        repo.command(*args)
    else:
        with pytest.raises(ResearchCostUnavailable):
            repo.command(*args)


@pytest.mark.parametrize("fault", ["none", "commit", "release"])
def test_close_never_releases_execution_before_confirmed_fee_closure(
    fault: str,
) -> None:
    frozen, unit, factory, recorder, operation, execution, changed = setup()
    if fault == "commit":
        unit.commit.side_effect = TimeoutError("Synthetic closure commit unknown.")
    elif fault == "release":
        unit.model_executions.finish.side_effect = TimeoutError("Synthetic release.")
    if fault == "none":
        execution.close(operation)
        assert unit.commit.call_count == 2
        calls = unit.mock_calls
        assert calls.index(call.commit()) < calls.index(
            call.model_executions.finish("news", frozen.operation_id)
        )
    else:
        with pytest.raises(ResearchCostUncertain):
            execution.close(operation)
        assert unit.commit.call_count == 1
    if fault == "commit":
        unit.model_executions.finish.assert_not_called()
    unit.news_model_cost.command.assert_called_once_with(frozen, "close", None, None)
    unit.daily_products.settle_bound.assert_not_called()
