"""SC47 phase reads retain exact quote, account and worker fencing."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.services.owned_product_phase import OwnedProductPhase
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    from test_automatic_official_web_search import case
    from test_product_job_start import prepared
else:
    from tests.unit.test_automatic_official_web_search import case
    from tests.unit.test_product_job_start import prepared


@pytest.mark.parametrize("fault", ["none", "checkpoint", "owner", "fence"])
def test_web_quote_reads_same_owned_phase_without_relaxing_binding(fault: str) -> None:
    captured, quote, checkpoint, worker = case()
    prior, _ = prepared()
    now = captured.execution.created_at
    lease = ProductJobLease(
        owner_user_id=worker.product.owner_user_id,
        request_id=worker.product.attempt_id,
        request_sha256=worker.product.request_sha256,
        worker_id=worker.worker_id,
        fence=worker.fence,
        claimed_at=now,
        expires_at=now + timedelta(seconds=30),
    )
    claim = ProductJobClaim(lease, prior.stored, quote, worker.authorization)
    work = MagicMock()
    work.__enter__.return_value = work
    work.owner_user_id = worker.product.owner_user_id
    work.strategy.read_automatic_plan_bytes.return_value = (
        captured.execution.model_dump_json().encode()
    )
    work.daily_products.read.return_value = captured.attempt
    saved = checkpoint
    if fault == "checkpoint":
        saved = checkpoint.model_copy(update={"quote_sha256": "0" * 64})
    elif fault == "owner":
        work.owner_user_id = UUID(int=12345)
    elif fault == "fence":
        claim = replace(
            claim, lease=lease.model_copy(update={"fence": lease.fence + 1})
        )
    work.product_jobs.execution_phase.return_value = saved.model_dump_json().encode()
    service = OwnedProductPhase(lambda _owner: work, clock=lambda: now)
    with product_job_execution_scope(lease, worker.authorization, now=now):
        if fault == "none":
            result = service.read(claim)
            assert result.execution == captured.execution
            assert result.attempt == captured.attempt
            assert result.checkpoint == checkpoint
        else:
            with pytest.raises(
                (PersistenceConflictError, SessionAuthorizationRequired)
            ):
                service.read(claim)
    work.commit.assert_not_called()
    work.product_jobs.advance.assert_not_called()
