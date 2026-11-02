"""Untouched pre-root resumption delegates to SQL; old plans stay closed."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceUnavailableError,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import inputs
    from test_product_job_start import repository, service, start_receipt
else:
    from tests.unit.test_automatic_gamalytic_target import inputs
    from tests.unit.test_product_job_start import repository, service, start_receipt


@pytest.mark.parametrize("failure", [None, "custody", "commit", "plan"])
def test_owned_pre_root_continuation_needs_current_sql_and_commit(
    failure: str | None,
) -> None:
    owner, work, prior, _ = service()
    selected = inputs()
    plan = selected.execution
    claim = replace(
        prior,
        lease=prior.lease.model_copy(
            update=dict(
                owner_user_id=plan.owner_user_id,
                request_id=plan.attempt_id,
                request_sha256=plan.request_sha256,
            )
        ),
        quote=selected.quote,
        stored=selected.stored,
        authorization=replace(prior.authorization, owner=plan.owner_user_id),
    )
    receipt = start_receipt(claim, plan).model_copy(update=dict(replayed=True))
    work.owner_user_id = plan.owner_user_id
    work.daily_products.read.return_value = receipt.attempt
    work.product_jobs.resume.return_value = receipt
    work.strategy.read_automatic_plan_bytes.return_value = canonical(plan)
    if failure == "custody":
        work.product_jobs.resume.side_effect = PersistenceConflictError()
    elif failure == "commit":
        work.commit.side_effect = PersistenceUnavailableError()
    elif failure == "plan":
        work.strategy.read_automatic_plan_bytes.return_value = None
    if failure is None:
        result = owner.start_report(claim)
        assert isinstance(result, ProductStart)
        assert result.resumed and not result.replayed
        assert result.automatic_plan == plan and result.attempt == receipt.attempt
        assert result.attempt.original is None
        assert all(s.state == "planned" for s in result.attempt.stages)
        assert result.context == claim.context
        work.commit.assert_called_once_with()
    else:
        with pytest.raises((PersistenceConflictError, PersistenceUnavailableError)):
            owner.start_report(claim)
    work.product_jobs.resume.assert_called_once_with(claim)
    work.product_jobs.start.assert_not_called()
    work.daily_products.prepare_automatic.assert_not_called()
    work.daily_products.reserve_automatic.assert_not_called()


@pytest.mark.parametrize("change", [None, "legacy_quote", "dispatched", "foreign"])
def test_repository_only_accepts_exact_untouched_commercial_resume(
    monkeypatch: pytest.MonkeyPatch,
    change: str | None,
) -> None:
    repo, session = repository(monkeypatch)
    _, _, prior, _ = service()
    selected = inputs()
    claim = replace(
        prior,
        lease=prior.lease.model_copy(
            update=dict(
                owner_user_id=selected.execution.owner_user_id,
                request_id=selected.execution.attempt_id,
                request_sha256=selected.execution.request_sha256,
            )
        ),
        stored=selected.stored,
        quote=selected.quote,
    )
    receipt = start_receipt(claim, selected.execution).model_copy(
        update=dict(replayed=True)
    )
    if change == "legacy_quote":
        claim = replace(claim, quote=prior.quote)
        assert (
            claim.quote.version != ProductJobQuote.automatic(selected.execution).version
        )
    elif change == "dispatched":
        receipt = receipt.model_copy(
            update=dict(
                attempt=receipt.attempt.dispatch(
                    "extraction", selected.execution.created_at
                )
            )
        )
    elif change == "foreign":
        receipt = receipt.model_copy(
            update=dict(
                attempt=receipt.attempt.model_copy(update=dict(request_sha256="f" * 64))
            )
        )
    session.scalar.return_value = receipt.model_dump(mode="json")
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        if change is None:
            assert repo.resume(claim) == receipt
        else:
            with pytest.raises(PersistenceConflictError):
                repo.resume(claim)
    session.commit.assert_not_called()
