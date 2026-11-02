"""Offline phase routing boundary; SQL custody remains separately native-tested."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import ProductStage, VerifiedNewsAbsence
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_phase import (
    OwnedProductPhase,
    PhaseAction,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.product_phase_commands import execution_phase
from game_market_intel.storage.postgresql.product_phase_snapshot import (
    ProductPhaseSnapshot,
)

if TYPE_CHECKING:  # Keep fixture imports compatible with the native test loader.
    from test_product_job_checkpoint import frozen, receipt, root_saved
    from test_product_job_start import prepared
else:
    from tests.unit.test_product_job_checkpoint import frozen, receipt, root_saved
    from tests.unit.test_product_job_start import prepared


def case(
    prefix: int = 0, *, paused: bool = False, absence: bool = False
) -> tuple[
    OwnedProductPhase,
    ProductJobClaim,
    MagicMock,
    list[ProductJobCheckpoint],
    list[str],
    ProductJobCheckpoint,
]:
    plan, quote, attempt = frozen()
    prior_claim, _ = prepared()
    claim = replace(
        prior_claim,
        lease=prior_claim.lease.model_copy(
            update=dict(
                owner_user_id=plan.owner_user_id,
                request_id=plan.attempt_id,
                request_sha256=plan.request_sha256,
            )
        ),
        authorization=replace(prior_claim.authorization, owner=plan.owner_user_id),
        quote=quote,
    )
    attempt = root_saved(attempt)
    before = receipt(plan, quote, prefix=prefix, entered=not paused)
    after = receipt(plan, quote, prefix=prefix if paused else prefix + 1)
    if prefix >= 2:
        if absence:
            assert attempt.original is not None
            empty = VerifiedNewsAbsence(
                owner_user_id=plan.owner_user_id,
                attempt_id=plan.attempt_id,
                request_sha256=plan.request_sha256,
                execution_sha256=plan.sha256,
                news_plan_sha256="d" * 64,
                collection_sha256="e" * 64,
                original=attempt.original,
                verified_at=plan.created_at + timedelta(seconds=21),
            )
            attempt = attempt.accept_news_absence(empty)
            data = after.model_dump()
            data["completed"][2]["reference"]["kind"] = "news_absence"
            after = ProductJobCheckpoint.model_validate(data)
        else:
            for role in ("news_research", "news_review"):
                assert role == "news_research" or role == "news_review"
                attempt = attempt.dispatch(role, plan.created_at).settle(
                    role, 2, plan.created_at
                )
    if prefix >= 3:
        strategy_roles: tuple[ProductStage, ...] = (
            "strategic_synthesis",
            "strategic_review",
        )
        for strategy_role in strategy_roles:
            attempt = attempt.dispatch(strategy_role, plan.created_at).settle(
                strategy_role, 2, plan.created_at
            )
    if prefix >= 4:
        attempt = attempt.dispatch("language", plan.created_at).settle(
            "language", 2, plan.created_at
        )
    work = MagicMock()
    work.__enter__.return_value = work
    work.owner_user_id = plan.owner_user_id
    work.strategy.read_automatic_plan_bytes.return_value = (
        plan.model_dump_json().encode()
    )
    work.daily_products.read.return_value = attempt
    state = [before]
    commands: list[str] = []

    def command(_context: ProductExecutionContext, action: str) -> bytes:
        assert _context == claim.context
        commands.append(action)
        if action != "read":
            state[0] = after
        return state[0].model_dump_json().encode()

    work.product_jobs.execution_phase.side_effect = command

    def capture(context: ProductExecutionContext) -> ProductPhaseSnapshot:
        return ProductPhaseSnapshot(
            work.strategy.read_automatic_plan_bytes.return_value,
            work.daily_products.read.return_value,
            work.product_jobs.execution_phase(context, "read"),
        )

    work.product_jobs.capture_phase.side_effect = capture
    service = OwnedProductPhase(lambda _owner: work, clock=lambda: plan.created_at)
    return service, claim, work, state, commands, after


@pytest.mark.parametrize("prefix", [0, 1, 2, 3, 4])
def test_each_sealed_phase_advances_without_sources_models_or_new_attempt(
    prefix: int,
) -> None:
    service, claim, work, state, commands, after = case(prefix)
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        before = service.read(claim)
        assert before.checkpoint.current is not None
        action = before.checkpoint.current.phase
        assert action in (
            "research",
            "competition_collection",
            "news",
            "strategy",
            "translation",
        )
        result = service.advance(claim, before, action)
    assert result.checkpoint == after and state[0] == after
    assert result.attempt == before.attempt
    assert result.execution == before.execution
    assert result.attempt.successful_report is False
    assert commands == ["read", "read", action]
    assert work.commit.call_count == 1
    assert set(work.method_calls[i][0] for i in range(len(work.method_calls))) <= {
        "product_jobs.execution_phase",
        "product_jobs.capture_phase",
        "strategy.read_automatic_plan_bytes",
        "daily_products.read",
        "daily_products.lock_execution",
        "rollback",
        "commit",
    }


def test_known_news_absence_advances_without_counting_success() -> None:
    service, claim, work, _state, _commands, _after = case(2, absence=True)
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        before = service.read(claim)
        result = service.advance(claim, before, "news")
    assert result.checkpoint.current is not None
    assert result.checkpoint.current.phase == "strategy"
    assert result.checkpoint.completed[-1].reference.kind == "news_absence"
    assert result.attempt.news_absence == before.attempt.news_absence
    assert not result.attempt.successful_report
    assert work.commit.call_count == 1


@pytest.mark.parametrize(
    ("prefix", "action", "next_phase"),
    [(1, "competition_collection", "news"), (3, "strategy", "translation")],
)
def test_authentication_pause_is_saved_without_post_fence_reads_or_error(
    prefix: int, action: PhaseAction, next_phase: str
) -> None:
    service, claim, work, _state, commands, after = case(prefix)
    paused = after.model_copy(update=dict(current=None))
    original_command: Callable[[ProductExecutionContext, str], bytes] = (
        work.product_jobs.execution_phase.side_effect
    )
    fenced = [False]

    def command(context: ProductExecutionContext, incoming: str) -> bytes:
        assert not fenced[0]
        if incoming == action:
            fenced[0] = True
            commands.append(incoming)
            # The SQL function clears the worker and increments its fence.
            work.strategy.read_automatic_plan_bytes.side_effect = AssertionError(
                "No protected read under the old fence"
            )
            work.daily_products.read.side_effect = AssertionError(
                "No fee read under the old fence"
            )
            return paused.model_dump_json().encode()
        return original_command(context, incoming)

    work.product_jobs.execution_phase.side_effect = command
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        result = service.advance(claim, service.read(claim), action)
    assert result.awaiting_authentication
    assert result.checkpoint.next_phase == next_phase
    assert work.commit.call_count == 1


@pytest.mark.parametrize("prefix", [1, 3])
def test_reauthenticated_entry_preserves_saved_prefix_and_original_deadline(
    prefix: int,
) -> None:
    service, claim, work, _state, commands, _after = case(prefix, paused=True)
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        before = service.read(claim)
        assert before.awaiting_authentication
        result = service.advance(claim, before, "enter")
    assert not result.awaiting_authentication
    assert result.checkpoint.completed == before.checkpoint.completed
    assert result.checkpoint.execution_deadline == before.checkpoint.execution_deadline
    assert commands == ["read", "read", "enter"]
    assert work.commit.call_count == 1


@pytest.mark.parametrize("fault", ["fee", "checkpoint", "owner", "quote"])
def test_changed_custody_cannot_be_skipped_or_replayed(fault: str) -> None:
    service, claim, work, state, commands, after = case(1)
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        before = service.read(claim)
        if fault == "fee":
            work.daily_products.read.return_value = before.attempt.dispatch(
                "news_research", before.execution.created_at
            )
        elif fault == "checkpoint":
            state[0] = after
        elif fault == "owner":
            work.owner_user_id = UUID(int=99)
        else:
            data = before.checkpoint.model_dump()
            data["quote_sha256"] = "e" * 64
            state[0] = ProductJobCheckpoint.model_validate(data)
        with pytest.raises(PersistenceConflictError):
            service.advance(claim, before, "competition_collection")
    assert set(commands) == {"read"}
    work.commit.assert_not_called()


def test_sql_refuses_unresolved_source_or_fee_without_advancing() -> None:
    service, claim, work, _state, commands, _after = case(1)
    original_command: Callable[[ProductExecutionContext, str], bytes] = (
        work.product_jobs.execution_phase.side_effect
    )

    def command(context: ProductExecutionContext, action: str) -> bytes:
        if action != "read":
            raise PersistenceConflictError()
        return original_command(context, action)

    work.product_jobs.execution_phase.side_effect = command
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        with pytest.raises(PersistenceConflictError):
            service.advance(claim, service.read(claim), "competition_collection")
    assert commands == ["read", "read"]
    work.commit.assert_not_called()


@pytest.mark.parametrize(
    ("prefix", "action"), [(0, "research"), (3, "strategy"), (4, "translation")]
)
def test_lost_commit_is_unknown_and_is_never_automatically_repeated(
    prefix: int, action: PhaseAction
) -> None:
    service, claim, work, _state, commands, _after = case(prefix)
    work.commit.side_effect = ConnectionError("Synthetic lost acknowledgement")
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        with pytest.raises(ResearchCostUncertain):
            service.advance(claim, service.read(claim), action)
    assert commands == ["read", "read", action]
    assert work.commit.call_count == 1


@pytest.mark.parametrize("changed", ["worker", "fence", "session"])
def test_wrong_claim_cannot_read_or_advance(changed: str) -> None:
    service, claim, work, _state, _commands, _after = case()
    if changed == "session":
        wrong = replace(
            claim,
            authorization=replace(claim.authorization, session=UUID(int=99)),
        )
    else:
        wrong = replace(
            claim,
            lease=claim.lease.model_copy(
                update=(
                    {"worker_id": UUID(int=claim.lease.worker_id.int + 1)}
                    if changed == "worker"
                    else {"fence": claim.lease.fence + 1}
                )
            ),
        )
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        with pytest.raises(SessionAuthorizationRequired):
            service.read(wrong)
    work.__enter__.assert_not_called()


@pytest.mark.parametrize(
    "action",
    [
        "read",
        "enter",
        "commercial_target",
        "commercial_comparisons",
        "research",
        "competition_collection",
        "news",
        "strategy",
        "translation",
    ],
)
def test_repository_uses_fixed_commands_without_caller_receipts(action: str) -> None:
    _service, claim, _work, state, _commands, _after = case()
    session = MagicMock()
    session.scalar.return_value = memoryview(state[0].model_dump_json().encode())
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        assert execution_phase(session, claim.context, action) == bytes(
            session.scalar.return_value
        )
    params = session.scalar.call_args.args[1]
    assert params == {
        "owner": claim.context.owner_user_id,
        "request": claim.context.attempt_id,
    }
    assert session.scalar.call_count == 1


@pytest.mark.parametrize("value", [None, b"", b"x" * 16385])
def test_repository_rejects_missing_or_unbounded_receipts(value: bytes | None) -> None:
    _service, claim, _work, _state, _commands, _after = case()
    session = MagicMock()
    session.scalar.return_value = value
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        with pytest.raises(PersistenceValidationError):
            execution_phase(session, claim.context, "read")


@pytest.mark.parametrize("fault", ["legacy_quote", "expired_authentication"])
def test_unsupported_or_expired_authority_stops_before_storage(fault: str) -> None:
    service, claim, work, _state, _commands, _after = case()
    scoped = claim
    if fault == "legacy_quote":
        previous, _ = prepared()
        claim = replace(claim, quote=previous.quote)
    else:
        service = OwnedProductPhase(
            lambda _owner: work,
            clock=lambda: claim.authorization.admission_deadline,
        )
    with product_job_execution_scope(
        scoped.lease, scoped.authorization, now=scoped.lease.claimed_at
    ):
        with pytest.raises((SessionAuthorizationRequired, PersistenceConflictError)):
            service.read(claim)
    work.__enter__.assert_not_called()


def test_arbitrary_phase_command_cannot_reach_sql() -> None:
    _service, claim, _work, _state, _commands, _after = case()
    session = MagicMock()
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        with pytest.raises(PersistenceValidationError):
            execution_phase(session, claim.context, "skip_news")
    session.scalar.assert_not_called()
