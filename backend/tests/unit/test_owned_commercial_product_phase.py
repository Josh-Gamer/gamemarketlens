"""Commercial worker boundaries only; the SQL custody proof remains separate."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_phase import (
    OwnedProductPhase,
    PhaseAction,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    from test_automatic_news_planning import attempt
    from test_commercial_product_phases import checkpoint, planned
    from test_owned_product_phase import case as legacy_case
    from test_product_job_checkpoint import root_saved
else:
    from tests.unit.test_automatic_news_planning import attempt
    from tests.unit.test_commercial_product_phases import checkpoint, planned
    from tests.unit.test_owned_product_phase import case as legacy_case
    from tests.unit.test_product_job_checkpoint import root_saved


def case(
    prefix: int, *, pause: bool = False
) -> tuple[
    OwnedProductPhase,
    ProductJobClaim,
    MagicMock,
    list[ProductJobCheckpoint],
    list[str],
]:
    _, prior, work, _, _, _ = legacy_case()
    plan = planned()
    claim = replace(
        prior,
        lease=prior.lease.model_copy(
            update=dict(
                owner_user_id=plan.owner_user_id,
                request_id=plan.attempt_id,
                request_sha256=plan.request_sha256,
            )
        ),
        authorization=replace(prior.authorization, owner=plan.owner_user_id),
        quote=ProductJobQuote.automatic(plan),
    )
    journal = attempt(plan)
    if prefix:
        journal = root_saved(journal)
    work.owner_user_id = plan.owner_user_id
    work.strategy.read_automatic_plan_bytes.return_value = (
        plan.model_dump_json().encode()
    )
    work.daily_products.read.return_value = journal
    state = [checkpoint(plan, prefix=prefix)]
    after = checkpoint(plan, prefix=prefix + 1, entered=not pause)
    commands: list[str] = []

    def command(context: ProductExecutionContext, action: str) -> bytes:
        assert context == claim.context
        commands.append(action)
        if action != "read":
            state[0] = after
            if pause:
                # SQL has released this worker; no protected post-fence reread.
                work.strategy.read_automatic_plan_bytes.side_effect = AssertionError()
                work.daily_products.read.side_effect = AssertionError()
        return state[0].model_dump_json().encode()

    work.product_jobs.execution_phase.side_effect = command
    return (
        OwnedProductPhase(lambda _: work, clock=lambda: plan.created_at),
        claim,
        work,
        state,
        commands,
    )


@pytest.mark.parametrize(
    ("prefix", "action", "next_phase"),
    [(0, "commercial_target", "research"), (3, "commercial_comparisons", "news")],
)
@pytest.mark.parametrize("pause", [False, True])
def test_sealed_commercial_boundary_keeps_product_and_fee_identity(
    prefix: int, action: PhaseAction, next_phase: str, pause: bool
) -> None:
    service, claim, work, state, commands = case(prefix, pause=pause)
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        before = service.read(claim)
        result = service.advance(claim, before, action)
    assert result.checkpoint == state[0]
    assert result.checkpoint.next_phase == next_phase
    assert result.awaiting_authentication is pause
    assert result.checkpoint.completed[:-1] == before.checkpoint.completed
    assert result.checkpoint.execution_deadline == before.checkpoint.execution_deadline
    assert result.execution == before.execution and result.attempt == before.attempt
    assert result.attempt.successful_report is False and result.attempt.result is None
    assert (result.attempt.original is None) is (prefix == 0)
    assert commands == ["read", "read", action]
    assert work.commit.call_count == 1
    if pause:
        result.require_authentication_pause(claim, before.execution)
        with pytest.raises(PersistenceConflictError):
            replace(result, released_worker=None).require_authentication_pause(
                claim, before.execution
            )
    else:
        assert result.released_worker is None


@pytest.mark.parametrize("prefix", [0, 3])
@pytest.mark.parametrize("fault", ["fee", "checkpoint", "quote", "owner", "phase"])
def test_changed_custody_does_not_advance_commercial_work(
    prefix: int, fault: str
) -> None:
    service, claim, work, state, commands = case(prefix)
    action: PhaseAction = (
        "commercial_target" if prefix == 0 else "commercial_comparisons"
    )
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        before = service.read(claim)
        if fault == "fee":
            work.daily_products.read.return_value = before.attempt.dispatch(
                "extraction" if prefix == 0 else "news_research",
                before.execution.created_at,
            )
        elif fault == "checkpoint":
            state[0] = checkpoint(before.execution, prefix=prefix + 1)
        elif fault == "quote":
            _, old, _, _, _, _ = legacy_case()
            claim = replace(claim, quote=old.quote)
        elif fault == "owner":
            work.owner_user_id = claim.context.attempt_id
        else:
            action = "commercial_comparisons" if prefix == 0 else "commercial_target"
        with pytest.raises((PersistenceConflictError, ValueError)):
            service.advance(claim, before, action)
    assert set(commands) == {"read"}
    work.commit.assert_not_called()


@pytest.mark.parametrize("prefix", [0, 3])
def test_commit_loss_remains_unknown_and_never_repeats_commercial_work(
    prefix: int,
) -> None:
    service, claim, work, _, commands = case(prefix)
    action: PhaseAction = (
        "commercial_target" if prefix == 0 else "commercial_comparisons"
    )
    work.commit.side_effect = ConnectionError("Synthetic lost acknowledgement")
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        before = service.read(claim)
        with pytest.raises(ResearchCostUncertain):
            service.advance(claim, before, action)
        recovered = service.read(claim)
        with pytest.raises(PersistenceConflictError):
            service.advance(claim, recovered, action)
    assert commands == ["read", "read", action, "read"]
    assert recovered.attempt == before.attempt
    assert work.commit.call_count == 1


@pytest.mark.parametrize("prefix", [0, 3])
@pytest.mark.parametrize("fault", ["worker", "fence", "session"])
def test_commercial_quote_still_requires_the_exact_worker_authority(
    prefix: int, fault: str
) -> None:
    service, claim, work, _, _ = case(prefix)
    if fault == "session":
        wrong = replace(
            claim,
            authorization=replace(
                claim.authorization, session=claim.context.attempt_id
            ),
        )
    else:
        wrong = replace(
            claim,
            lease=claim.lease.model_copy(
                update=(
                    {"worker_id": claim.context.attempt_id}
                    if fault == "worker"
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


def test_commercial_quote_cannot_read_a_legacy_execution_plan() -> None:
    service, claim, work, _, _ = case(0)
    _, _, old_work, _, _, _ = legacy_case()
    work.strategy.read_automatic_plan_bytes.return_value = (
        old_work.strategy.read_automatic_plan_bytes.return_value
    )
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        with pytest.raises(PersistenceConflictError):
            service.read(claim)
    work.commit.assert_not_called()
