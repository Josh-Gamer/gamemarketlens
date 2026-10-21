"""Request replay and full stage planning without a database or model client."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest

from game_market_intel.daily_product_usage import (
    DailyWindow,
    ProductAttempt,
    ProductKind,
    StageCharge,
)
from game_market_intel.research_reports.competition_product_budget import (
    CompetitionProductBudget,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_request import (
    OwnedProductRequestService,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.daily_product import DailyProductReservation
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from test_research_cost_policy import synthetic_policy
    from test_strategy_core import NOW
    from test_strategy_provider import OWNER, plan
else:
    from tests.unit.test_research_cost_policy import synthetic_policy
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_provider import OWNER, plan


def setup(
    *, competition_enabled: bool = False, automatic_enabled: bool = False
) -> tuple[OwnedProductRequestService, MagicMock, ProductExecutionContext]:
    context = ProductExecutionContext(OWNER, uuid4(), "b" * 64)
    uow = MagicMock(spec=PostgresqlAuthenticatedPersistenceUnitOfWork)
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False
    uow.owner_user_id = OWNER
    uow.daily_products.read.return_value = None
    uow.research_cost.policy.return_value = synthetic_policy()
    uow.strategy.plan.return_value = plan()
    uow.report_translation.policy.return_value = synthetic_policy(
        version="synthetic-language", translation_output=128
    )

    def reserve(
        attempt_id: UUID,
        digest: str,
        kind: ProductKind,
        stages: tuple[StageCharge, ...],
        *,
        execution_budget: CompetitionProductBudget | None = None,
    ) -> DailyProductReservation:
        return DailyProductReservation(
            ProductAttempt(
                owner_user_id=OWNER,
                attempt_id=attempt_id,
                request_sha256=digest,
                policy_version="synthetic-v1",
                kind=kind,
                window=DailyWindow.containing(NOW),
                created_at=NOW,
                execution_budget=execution_budget,
                stages=stages,
            ),
            False,
        )

    uow.daily_products.reserve.side_effect = reserve
    service = OwnedProductRequestService(
        cast(
            Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
            MagicMock(return_value=uow),
        ),
        clock=lambda: NOW,
        competition_enabled=competition_enabled,
        automatic_enabled=automatic_enabled,
    )
    return service, uow, context


def test_full_plan_reserves_both_strategy_roles_and_selected_language() -> None:
    service, uow, context = setup()
    start = service.begin(context, language="en", strategy_enabled=True)
    assert not start.replayed and start.context == context
    assert tuple(s.stage for s in start.attempt.stages) == (
        "extraction",
        "synthesis",
        "strategic_synthesis",
        "strategic_review",
        "language",
    )
    assert start.strategy_plan is not None
    assert start.attempt.stages[4].cost_policy is not None
    assert start.attempt.stages[2].cost_policy == start.strategy_plan.cost
    assert start.attempt.stages[3].cost_policy == start.strategy_plan.cost
    assert start.attempt.stages[4].cost_policy.version == "synthetic-language"
    calls = [str(call[0]) for call in uow.mock_calls]
    assert calls.index("daily_products.lock_execution") < calls.index(
        "daily_products.read"
    )
    assert calls.index("daily_products.read") < calls.index("research_cost.policy")
    assert calls.index("daily_products.reserve") < calls.index("commit")
    uow.commit.assert_called_once()


def test_replay_does_not_require_current_policy_or_reserve_again() -> None:
    service, uow, context = setup()
    first = service.begin(context, language="en", strategy_enabled=True)
    uow.reset_mock()
    uow.daily_products.read.return_value = first.attempt
    uow.research_cost.policy.side_effect = RuntimeError("No new policy")
    replay = service.begin(context, language="en", strategy_enabled=True)
    assert replay.replayed and replay.attempt == first.attempt
    assert replay.strategy_plan is None
    uow.research_cost.policy.assert_not_called()
    uow.strategy.plan.assert_not_called()
    uow.report_translation.policy.assert_not_called()
    uow.daily_products.reserve.assert_not_called()
    uow.commit.assert_not_called()
    uow.rollback.assert_called_once()


def test_same_id_cannot_change_scope() -> None:
    service, uow, context = setup()
    first = service.begin(context, language=None, strategy_enabled=False)
    uow.reset_mock()
    uow.daily_products.read.return_value = first.attempt
    wrong = ProductExecutionContext(OWNER, context.attempt_id, "c" * 64)
    with pytest.raises(PersistenceConflictError):
        service.begin(wrong, language=None, strategy_enabled=False)
    uow.research_cost.policy.assert_not_called()
    uow.daily_products.reserve.assert_not_called()
    uow.commit.assert_not_called()


def test_unconfigured_strategy_never_becomes_implicit_new_purpose_authority() -> None:
    service, uow, context = setup()
    uow.strategy.plan.return_value = None
    result = service.begin(context, language=None, strategy_enabled=True)
    assert tuple(s.stage for s in result.attempt.stages) == ("extraction", "synthesis")
    assert result.strategy_plan is None
    uow.report_translation.policy.assert_not_called()


def test_unfinished_close_uses_database_fence_and_commits_once() -> None:
    service, uow, context = setup()
    before = service.begin(context, language=None, strategy_enabled=False).attempt
    uow.reset_mock()
    uow.daily_products.read.return_value = before
    closed = before.fail_after_fencing(NOW)
    uow.daily_products.fail_after_fencing.return_value = closed
    assert service.close_unfinished(context) == closed
    uow.daily_products.lock_execution.assert_called_once()
    uow.daily_products.fail_after_fencing.assert_called_once_with(context.attempt_id)
    uow.commit.assert_called_once()
    uow.research_cost.policy.assert_not_called()


def test_close_refusal_never_commits_or_reserves_another_task() -> None:
    service, uow, context = setup()
    before = service.begin(context, language=None, strategy_enabled=False).attempt
    uow.reset_mock()
    uow.daily_products.read.return_value = before
    uow.daily_products.fail_after_fencing.side_effect = PersistenceConflictError()
    with pytest.raises(PersistenceConflictError):
        service.close_unfinished(context)
    uow.commit.assert_not_called()
    uow.daily_products.reserve.assert_not_called()


def test_already_closed_product_remains_read_only() -> None:
    service, uow, context = setup()
    before = service.begin(context, language=None, strategy_enabled=False).attempt
    closed = before.fail_after_fencing(NOW)
    uow.reset_mock()
    uow.daily_products.read.return_value = closed
    uow.daily_products.lock_execution.side_effect = PersistenceUnavailableError()
    assert service.close_unfinished(context) == closed
    uow.daily_products.lock_execution.assert_not_called()
    uow.daily_products.fail_after_fencing.assert_not_called()
    uow.commit.assert_not_called()
    uow.rollback.assert_called_once()


def test_cleanup_rechecks_closure_after_acquiring_execution_lock() -> None:
    service, uow, context = setup()
    before = service.begin(context, language=None, strategy_enabled=False).attempt
    closed = before.fail_after_fencing(NOW)
    uow.reset_mock()
    uow.daily_products.read.side_effect = [before, closed]
    assert service.close_unfinished(context) == closed
    assert uow.daily_products.read.call_count == 2
    calls = [str(call[0]) for call in uow.mock_calls]
    assert calls.index("rollback") < calls.index("daily_products.lock_execution")
    uow.daily_products.lock_execution.assert_called_once()
    uow.daily_products.fail_after_fencing.assert_not_called()
    uow.commit.assert_not_called()


@pytest.mark.parametrize("invalid", ["missing", "digest", "owner"])
def test_cleanup_precheck_preserves_owner_and_request_binding(invalid: str) -> None:
    service, uow, context = setup()
    before = service.begin(context, language=None, strategy_enabled=False).attempt
    uow.reset_mock()
    uow.daily_products.read.return_value = before.fail_after_fencing(NOW)
    expected: type[Exception] = PersistenceConflictError
    if invalid == "missing":
        uow.daily_products.read.return_value = None
    elif invalid == "digest":
        context = ProductExecutionContext(OWNER, context.attempt_id, "c" * 64)
    else:
        uow.owner_user_id = uuid4()
        expected = PersistenceValidationError
    with pytest.raises(expected):
        service.close_unfinished(context)
    uow.daily_products.lock_execution.assert_not_called()
    uow.daily_products.fail_after_fencing.assert_not_called()
    uow.commit.assert_not_called()


def test_owned_status_is_read_only_and_does_not_refresh_a_lease() -> None:
    service, uow, context = setup()
    before = service.begin(context, language=None, strategy_enabled=False).attempt
    uow.reset_mock()
    uow.daily_products.read.return_value = before
    assert service.read(OWNER, context.attempt_id) == before
    uow.daily_products.lock_execution.assert_not_called()
    uow.daily_products.reserve.assert_not_called()
    uow.research_cost.policy.assert_not_called()
    uow.commit.assert_not_called()
    uow.rollback.assert_called_once()
