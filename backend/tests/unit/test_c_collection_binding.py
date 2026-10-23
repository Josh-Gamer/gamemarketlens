"""C source identity binding must not acquire model admission or change A/B."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql import daily_product as module

if TYPE_CHECKING:
    import test_owned_automatic_collection as collection_fixture
    from test_automatic_news_planning import news_policy
    from test_owned_automatic_product import AutomaticProductOwner
else:
    from tests.unit import test_owned_automatic_collection as collection_fixture
    from tests.unit.test_automatic_news_planning import news_policy
    from tests.unit.test_owned_automatic_product import AutomaticProductOwner


@pytest.mark.parametrize("c_phase", [False, True])
def test_preparation_chooses_source_admission_only_for_c(
    monkeypatch: pytest.MonkeyPatch,
    c_phase: bool,
) -> None:
    if c_phase:
        monkeypatch.setattr(
            collection_fixture,
            "policy",
            lambda: news_policy(version="uniform-research-policy-v7"),
        )
    db = AutomaticProductOwner()
    db.daily_products.collection_operation.side_effect = lambda context, run, **kw: (
        db.bind(context, "strategy", run, **kw)
    )
    with authorization_scope(db.proof), product_execution_scope(db.product):
        operation, binding = db.service._bind_automatic(
            db.start, db.target.original_report_id, db.request
        )
    assert binding == db.target and operation.operation_id == db.current.receipt.run_id
    called = (
        db.daily_products.collection_operation
        if c_phase
        else db.daily_products.operation
    )
    unused = (
        db.daily_products.operation
        if c_phase
        else db.daily_products.collection_operation
    )
    called.assert_called_once()
    unused.assert_not_called()
    assert db.bound
    db.assert_no_dispatch()


@pytest.mark.parametrize("accepted", [True, False, None])
def test_repository_binding_uses_only_restricted_gate(
    monkeypatch: pytest.MonkeyPatch,
    accepted: bool | None,
) -> None:
    owner, request, operation = UUID(int=1), UUID(int=2), UUID(int=3)
    context = ProductExecutionContext(owner, request, "a" * 64)
    session = MagicMock(spec=Session)
    session.scalar.side_effect = [True, accepted]
    active = MagicMock()
    repo = module.PostgresqlDailyProductRepository(session, owner, active)
    monkeypatch.setattr(module, "admit_product_transaction", lambda _: "candidate-only")
    if accepted:
        repo.collection_operation(context, operation, bind=True)
    else:
        with pytest.raises(PersistenceConflictError):
            repo.collection_operation(context, operation, bind=True)
    calls = session.scalar.call_args_list
    assert "lock_daily_product_execution" in str(calls[0].args[0])
    assert "bind_product_job_collection" in str(calls[1].args[0])
    assert calls[1].args[1] == dict(
        owner=owner, request=request, hash="a" * 64, operation=operation, bind=True
    )
    assert len(calls) == 2
    active.assert_called_once_with()
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


def test_other_owner_is_rejected_before_sql() -> None:
    session = MagicMock(spec=Session)
    repo = module.PostgresqlDailyProductRepository(session, UUID(int=1), lambda: None)
    with pytest.raises(PersistenceValidationError):
        repo.collection_operation(
            ProductExecutionContext(UUID(int=2), UUID(int=3), "a" * 64), UUID(int=4)
        )
    session.execute.assert_not_called()
    session.scalar.assert_not_called()
