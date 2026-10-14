"""Offline automatic admission boundaries; not PostgreSQL or live acceptance."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.daily_product_usage import (
    DailyUsage,
    DailyWindow,
    ProductAttempt,
)
from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.public_product_configuration import PUBLIC_DAILY_LIMITS
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
    compile_research_plan,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql import daily_product as module
from game_market_intel.storage.postgresql.daily_product import (
    DailyProductRefused,
    DailyProductReservation,
    PostgresqlDailyProductRepository,
)
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, context, policy
    from test_owned_product_request import setup
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_research_planning import compile, context, policy
    from tests.unit.test_owned_product_request import setup
    from tests.unit.test_strategy_core import NOW


def reservation(execution: AutomaticResearchPlan) -> DailyProductReservation:
    return DailyProductReservation(
        ProductAttempt(
            owner_user_id=execution.owner_user_id,
            attempt_id=execution.attempt_id,
            request_sha256=execution.request_sha256,
            policy_version="synthetic-daily-v1",
            kind="report",
            window=DailyWindow.containing(execution.created_at),
            created_at=execution.created_at,
            stages=execution.stages,
            execution_budget=execution.budget,
        ),
        False,
        execution,
    )


@pytest.mark.parametrize("translate", [False, True])
def test_committed_start_uses_bound_plan_without_account_catalog(
    translate: bool,
) -> None:
    service, uow, ctx = setup(automatic_enabled=True, competition_enabled=True)
    selected = JointReportExport.model_validate_json(originals(NOW)[0])
    game = selected.descriptor.scope.research_object
    execution = compile_research_plan(
        policy(),
        ctx,
        game,
        uow.research_cost.policy(),
        translation_cost=uow.report_translation.policy() if translate else None,
        authorization=BusinessSessionAuthorization(
            ctx.owner_user_id, UUID(int=901), b"s" * 32, NOW + timedelta(hours=2)
        ),
        now=NOW,
    )
    uow.reset_mock()
    uow.daily_products.reserve_automatic.return_value = reservation(execution)
    start = service.begin(
        ctx,
        language="zh-CN" if translate else None,
        strategy_enabled=True,
        selected=game,
    )
    assert (
        start.automatic_plan == execution
        and start.strategy_plan == execution.model_plan
    )
    assert start.competition_authority is None and not start.replayed
    assert len(start.attempt.stages) == (5 if translate else 4)
    assert (
        sum(s.reserved_units for s in start.attempt.stages)
        == execution.reserved_usd_nano
    )
    uow.strategy.plan.assert_not_called()
    uow.strategy.competition_plan.assert_not_called()
    uow.daily_products.reserve.assert_not_called()
    uow.commit.assert_called_once()
    # Replay after changed/closed policy remains read-only and grants no execution.
    uow.reset_mock()
    uow.daily_products.read.return_value = start.attempt
    uow.daily_products.reserve_automatic.side_effect = AssertionError("new reservation")
    replay = service.begin(ctx, language=None, strategy_enabled=True)
    assert replay.replayed and replay.attempt == start.attempt
    assert replay.automatic_plan is None and replay.strategy_plan is None
    uow.research_cost.policy.assert_not_called()
    uow.commit.assert_not_called()
    uow.rollback.assert_called_once()


@pytest.mark.parametrize(
    "case", ["missing-game", "disabled-strategy", "quota", "commit"]
)
def test_no_start_on_missing_inputs_refusal_or_unknown_commit(case: str) -> None:
    service, uow, ctx = setup(automatic_enabled=True)
    game = JointReportExport.model_validate_json(
        originals(NOW)[0]
    ).descriptor.scope.research_object
    if case in {"missing-game", "disabled-strategy"}:
        with pytest.raises(PersistenceValidationError):
            service.begin(
                ctx,
                language=None,
                strategy_enabled=case != "disabled-strategy",
                selected=None if case == "missing-game" else game,
            )
        uow.daily_products.reserve_automatic.assert_not_called()
    else:
        error = PersistenceUnavailableError()
        if case == "quota":
            uow.daily_products.reserve_automatic.side_effect = error
        else:
            execution = compile_research_plan(
                policy(),
                ctx,
                game,
                uow.research_cost.policy(),
                translation_cost=None,
                authorization=BusinessSessionAuthorization(
                    ctx.owner_user_id,
                    UUID(int=901),
                    b"s" * 32,
                    NOW + timedelta(hours=2),
                ),
                now=NOW,
            )
            uow.daily_products.reserve_automatic.return_value = reservation(execution)
            uow.commit.side_effect = error
        with pytest.raises(PersistenceUnavailableError):
            service.begin(ctx, language=None, strategy_enabled=True, selected=game)
        uow.daily_products.reserve_automatic.assert_called_once()
    uow.daily_products.reserve.assert_not_called()
    uow.strategy.plan.assert_not_called()
    if case != "commit":
        uow.commit.assert_not_called()


@pytest.mark.parametrize(
    "case", ["owner", "request", "subject", "clock", "budget", "replay"]
)
def test_inconsistent_reservation_never_grants_execution(case: str) -> None:
    service, uow, ctx = setup(automatic_enabled=True)
    game = JointReportExport.model_validate_json(
        originals(NOW)[0]
    ).descriptor.scope.research_object
    execution = compile_research_plan(
        policy(),
        ctx,
        game,
        uow.research_cost.policy(),
        translation_cost=None,
        authorization=BusinessSessionAuthorization(
            ctx.owner_user_id, UUID(int=901), b"s" * 32, NOW + timedelta(hours=2)
        ),
        now=NOW,
    )
    result = reservation(execution)
    if case in {"owner", "request", "subject"}:
        field, value = {
            "owner": ("owner_user_id", UUID(int=99)),
            "request": ("request_sha256", "c" * 64),
            "subject": ("selected_object_sha256", "d" * 64),
        }[case]
        # Simulate a corrupted repository return without weakening production parsing.
        result = replace(
            result, automatic_plan=execution.model_copy(update={field: value})
        )
    elif case in {"clock", "budget"}:
        changed = (
            {"created_at": NOW + timedelta(seconds=1)}
            if case == "clock"
            else {"execution_budget": None}
        )
        result = replace(result, attempt=result.attempt.model_copy(update=changed))
    else:
        result = replace(result, replayed=True)
    uow.daily_products.reserve_automatic.return_value = result
    with pytest.raises(PersistenceConflictError):
        service.begin(ctx, language=None, strategy_enabled=True, selected=game)
    uow.commit.assert_not_called()


def repository(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[
    PostgresqlDailyProductRepository, MagicMock, MagicMock, list[AutomaticResearchPlan]
]:
    """Keep actual repository control flow; substitute only database responses."""
    session = MagicMock(spec=Session)
    session.begin_nested.return_value.__exit__.return_value = False
    repo = PostgresqlDailyProductRepository(session, UUID(int=1), lambda: None)
    monkeypatch.setattr(
        module,
        "admit_product_transaction",
        lambda _: "gml-security-v33-automatic-research",
    )
    monkeypatch.setattr(module, "require_transaction_authorization", lambda *_: None)
    monkeypatch.setattr(repo, "_lock_execution", lambda: None)
    monkeypatch.setattr(repo, "_read", lambda _: None)
    monkeypatch.setattr(repo, "_now", lambda: NOW)
    monkeypatch.setattr(
        repo,
        "_policy",
        lambda *_: (AccountProductPolicy(UUID(int=1), True), PUBLIC_DAILY_LIMITS),
    )
    monkeypatch.setattr(
        repo, "_day", lambda window: DailyUsage.from_attempts(UUID(int=1), window, ())
    )
    saved = MagicMock()
    monkeypatch.setattr(repo, "_save", saved)
    bound: list[AutomaticResearchPlan] = []

    def scalar(statement: Any, parameters: dict[str, Any] | None = None) -> Any:
        sql = str(statement)
        if "read_uniform_research_policy" in sql:
            return policy().model_dump_json().encode()
        if "bind_automatic_research_plan" in sql:
            assert parameters is not None
            execution = AutomaticResearchPlan.model_validate_json(parameters["plan"])
            bound.append(execution)
            return execution.sha256
        return True

    session.scalar.side_effect = scalar
    return repo, session, saved, bound


def reserve(repo: PostgresqlDailyProductRepository) -> DailyProductReservation:
    execution = compile(policy())
    game = JointReportExport.model_validate_json(
        originals(NOW)[0]
    ).descriptor.scope.research_object
    proof = BusinessSessionAuthorization(
        UUID(int=1), UUID(int=701), b"s" * 32, NOW + timedelta(hours=2)
    )
    with authorization_scope(proof):
        return repo.reserve_automatic(context(), game, execution.root_cost, None)


def test_plan_and_quota_share_database_time_and_no_paid_attempt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, session, saved, bound = repository(monkeypatch)
    result = reserve(repo)
    assert result.automatic_plan == bound[0]
    assert result.attempt.created_at == bound[0].created_at == NOW
    assert result.attempt.execution_budget == bound[0].budget
    usage = DailyUsage.from_attempts(
        UUID(int=1), result.attempt.window, (result.attempt,)
    )
    assert (usage.reserved_reports, usage.reserved_attempts, usage.paid_attempts) == (
        1,
        1,
        0,
    )
    assert usage.held_units == bound[0].reserved_usd_nano
    saved.assert_called_once()
    session.commit.assert_not_called()


@pytest.mark.parametrize(
    "profile",
    ["gml-security-v30-bound-completion", "gml-security-v32-competition-product"],
)
def test_old_schema_refuses_before_policy_or_plan_write(
    monkeypatch: pytest.MonkeyPatch, profile: str
) -> None:
    repo, session, saved, bound = repository(monkeypatch)
    monkeypatch.setattr(module, "admit_product_transaction", lambda _: profile)
    with pytest.raises(PersistenceValidationError):
        reserve(repo)
    assert bound == []
    assert not any(
        "uniform_research" in str(call) for call in session.scalar.call_args_list
    )
    saved.assert_not_called()


@pytest.mark.parametrize("exempt", [False, True])
def test_daily_limits_remain_independent_of_automatic_feature(
    monkeypatch: pytest.MonkeyPatch, exempt: bool
) -> None:
    repo, session, saved, bound = repository(monkeypatch)
    limits = PUBLIC_DAILY_LIMITS.model_copy(
        update={"version": "synthetic-daily-v1", "successful_reports": 0}
    )
    monkeypatch.setattr(
        repo, "_policy", lambda *_: (AccountProductPolicy(UUID(int=1), exempt), limits)
    )
    if exempt:
        reserve(repo)
        saved.assert_called_once()
    else:
        with pytest.raises(DailyProductRefused) as error:
            reserve(repo)
        assert error.value.reason == "daily_reports"
        saved.assert_not_called()
        # The exception reaches the savepoint; SQL rollback is a separate gate.
        exit_call = session.begin_nested.return_value.__exit__.call_args
        assert exit_call.args[0] is DailyProductRefused
    assert len(bound) == 1


def test_public_cost_guard_is_not_bypassed_by_uniform_policy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, session, saved, _ = repository(monkeypatch)
    monkeypatch.setattr(
        repo,
        "_policy",
        lambda *_: (AccountProductPolicy(UUID(int=1), False), PUBLIC_DAILY_LIMITS),
    )
    with pytest.raises(PersistenceValidationError):
        reserve(repo)
    saved.assert_not_called()
    assert (
        session.begin_nested.return_value.__exit__.call_args.args[0]
        is PersistenceValidationError
    )


def test_journal_failure_propagates_out_of_plan_savepoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, session, saved, bound = repository(monkeypatch)
    saved.side_effect = PersistenceUnavailableError()
    with pytest.raises(PersistenceUnavailableError):
        reserve(repo)
    assert len(bound) == 1
    assert (
        session.begin_nested.return_value.__exit__.call_args.args[0]
        is PersistenceUnavailableError
    )
    session.commit.assert_not_called()


@pytest.mark.parametrize(
    "raw", [None, b"", b"x" * 65537], ids=["absent", "empty", "oversize"]
)
def test_missing_or_oversized_policy_cannot_bind_or_reserve(
    monkeypatch: pytest.MonkeyPatch, raw: bytes | None
) -> None:
    repo, session, saved, bound = repository(monkeypatch)
    original = session.scalar.side_effect

    def scalar(statement: Any, parameters: dict[str, Any] | None = None) -> Any:
        if "read_uniform_research_policy" in str(statement):
            return raw
        return original(statement, parameters)

    session.scalar.side_effect = scalar
    with pytest.raises(PersistenceValidationError):
        reserve(repo)
    assert not bound
    saved.assert_not_called()


def test_wrong_binding_acknowledgement_prevents_quota_write(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, session, saved, bound = repository(monkeypatch)
    original = session.scalar.side_effect

    def scalar(statement: Any, parameters: dict[str, Any] | None = None) -> Any:
        result = original(statement, parameters)
        return "0" * 64 if "bind_automatic_research_plan" in str(statement) else result

    session.scalar.side_effect = scalar
    with pytest.raises(PersistenceConflictError):
        reserve(repo)
    assert len(bound) == 1
    saved.assert_not_called()
    assert (
        session.begin_nested.return_value.__exit__.call_args.args[0]
        is PersistenceConflictError
    )


def test_wrong_owner_stops_before_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, session, saved, bound = repository(monkeypatch)
    game = JointReportExport.model_validate_json(
        originals(NOW)[0]
    ).descriptor.scope.research_object
    with pytest.raises(PersistenceValidationError):
        repo.reserve_automatic(
            context(owner=2), game, compile(policy()).root_cost, None
        )
    assert not bound
    saved.assert_not_called()
    session.begin_nested.assert_not_called()
