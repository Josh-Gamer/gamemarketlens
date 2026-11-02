"""Repository timing uses the restricted stored receipt after the SQL gate."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql import daily_product as module

if TYPE_CHECKING:
    from test_automatic_official_web_planning import product
    from test_automatic_official_web_search import case as web_case
    from test_commercial_product_phases import checkpoint as commercial_checkpoint
    from test_daily_product_usage import attempt as legacy_attempt
    from test_execution_wait_budget import proof as legacy_proof
    from test_phase_execution_budget import authorization
    from test_product_job_checkpoint import frozen, receipt
else:
    from tests.unit.test_automatic_official_web_planning import product
    from tests.unit.test_automatic_official_web_search import case as web_case
    from tests.unit.test_commercial_product_phases import (
        checkpoint as commercial_checkpoint,
    )
    from tests.unit.test_daily_product_usage import attempt as legacy_attempt
    from tests.unit.test_execution_wait_budget import proof as legacy_proof
    from tests.unit.test_phase_execution_budget import authorization
    from tests.unit.test_product_job_checkpoint import frozen, receipt


@pytest.mark.parametrize("web", [False, True])
@pytest.mark.parametrize(
    "mode", ["bytes", "memoryview", "missing", "malformed", "wrong_owner"]
)
def test_phase_receipt_is_read_in_same_transaction_after_operation_gate(
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    web: bool,
) -> None:
    plan, quote, value = frozen()
    checkpoint = receipt(plan, quote)
    if web:
        captured, quote, _, _ = web_case()
        plan = captured.execution
        value = product(plan)
        checkpoint = commercial_checkpoint(plan, prefix=1)
    content = checkpoint.model_dump_json().encode()
    raw: object = content
    if mode == "memoryview":
        raw = memoryview(content)
    elif mode == "missing":
        raw = None
    elif mode == "malformed":
        raw = b'{"credential":"private-must-not-escape"}'
    elif mode == "wrong_owner":
        raw = (
            checkpoint.model_copy(update={"owner_user_id": UUID(int=72)})
            .model_dump_json()
            .encode()
        )
    session = MagicMock(spec=Session)
    session.scalar.side_effect = [True, True, raw]
    session.execute.return_value.one_or_none.return_value = (
        value.window.day,
        1,
        value.model_dump(mode="json"),
    )
    active = MagicMock()
    repo = module.PostgresqlDailyProductRepository(session, value.owner_user_id, active)
    monkeypatch.setattr(module, "admit_product_transaction", lambda _: "test-c-catalog")
    monkeypatch.setattr(
        module, "current_authorization", lambda: authorization(checkpoint)
    )
    assert checkpoint.current is not None
    now = checkpoint.current.started_at
    monkeypatch.setattr(repo, "_now", lambda: now)
    context = ProductExecutionContext(
        value.owner_user_id, value.attempt_id, value.request_sha256
    )
    if mode in {"bytes", "memoryview"}:
        repo.operation(context, "research", UUID(int=99), bind=True)
    else:
        with pytest.raises(
            (PersistenceValidationError, ModelQueueUnavailable)
        ) as error:
            repo.operation(context, "research", UUID(int=99), bind=True)
        assert "private-must-not-escape" not in str(error.value)
        assert session.begin_nested.return_value.__exit__.call_args.args[0] is not None
    calls = session.scalar.call_args_list
    assert "lock_daily_product_execution" in str(calls[0].args[0])
    assert "daily_product_operation" in str(calls[1].args[0])
    assert "read_product_job_checkpoint" in str(calls[2].args[0])
    assert calls[2].args[1] == {
        "owner": value.owner_user_id,
        "request": value.attempt_id,
    }
    active.assert_called_once_with()
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


def test_legacy_attempt_never_requires_uninstalled_checkpoint_function(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    value = legacy_attempt(expanded=True)
    session = MagicMock(spec=Session)
    session.scalar.side_effect = [True, True]
    session.execute.return_value.one_or_none.return_value = (
        value.window.day,
        1,
        value.model_dump(mode="json"),
    )
    repo = module.PostgresqlDailyProductRepository(
        session, value.owner_user_id, lambda: None
    )
    monkeypatch.setattr(module, "admit_product_transaction", lambda _: "test-legacy")
    monkeypatch.setattr(module, "current_authorization", legacy_proof)
    monkeypatch.setattr(repo, "_now", lambda: value.created_at)
    repo.operation(
        ProductExecutionContext(
            value.owner_user_id, value.attempt_id, value.request_sha256
        ),
        "research",
        UUID(int=99),
        bind=True,
    )
    assert session.scalar.call_count == 2
