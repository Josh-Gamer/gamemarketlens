"""Exact continuation successors; behavioral state decisions use native PostgreSQL."""

from collections.abc import Callable

import pytest

from game_market_intel.storage.postgresql import (
    commercial_product_definitions as commercial,
)
from game_market_intel.storage.postgresql import news_product_definitions as news
from game_market_intel.storage.postgresql import official_web_resume as web
from game_market_intel.storage.postgresql import product_job_commercial_resume as calls
from game_market_intel.storage.postgresql import product_job_resume as base

PREDECESSORS = (
    (calls.READY_SIGNATURE, web.commercial_ready, calls.READY),
    (
        base.ELIGIBLE_SIGNATURE,
        web.eligible,
        commercial.TRANSFORMS[base.ELIGIBLE_SIGNATURE](
            news.TRANSFORMS[base.ELIGIBLE_SIGNATURE](base.ELIGIBLE)
        ),
    ),
    (
        base.SIGNATURE,
        web.resume,
        commercial.TRANSFORMS[base.SIGNATURE](
            news.TRANSFORMS[base.SIGNATURE](base.RESUME)
        ),
    ),
)


@pytest.mark.parametrize(("signature", "transform", "previous"), PREDECESSORS)
def test_exact_predecessor_rejects_reapplication(
    signature: str, transform: Callable[[str], str], previous: str
) -> None:
    result = transform(previous)
    assert signature.split("(")[0] in result
    assert result != previous
    with pytest.raises(ValueError):
        transform(result)


def test_resume_keeps_session_fence_and_no_retry_guards() -> None:
    _, transform, previous = PREDECESSORS[2]
    result = transform(previous)
    for guard in (
        "gmi.password_business_guard(p_owner)",
        "job.worker_id IS DISTINCT FROM p_worker",
        "job.fence IS DISTINCT FROM p_fence",
        "NOT gmi.product_job_resumable(job)",
        "app.password_credential_digest",
        "app.password_deadline",
        "gmi.enter_product_job_next_phase(p_owner,p_request)",
    ):
        assert guard in previous and guard in result
    assert result.count("automatic-product-v6") == 1


def test_eligibility_preserves_owner_context_and_all_prior_checks() -> None:
    _, transform, previous = PREDECESSORS[1]
    result = transform(previous)
    # Readiness runs inside the existing scoped owner context, with its normal
    # restoration on both success and error; no early return may leak that owner.
    assignment = result.index(
        "commercial_ready:=gmi.product_job_commercial_calls_ready"
    )
    web_check = result.index("gmi.product_job_official_web_calls_ready(a)")
    restoration = result.index(
        "set_config('app.current_user_id',owner_context,true)", web_check
    )
    rejection = result.index(
        "IF commercial_ready IS DISTINCT FROM true THEN RETURN false"
    )
    assert assignment < web_check < restoration < rejection
    assert result.count("RETURN") == previous.count("RETURN")
    for guard in (
        "gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content)",
        "gmi.daily_product_operations_fenced(j.owner_user_id,j.request_id)",
        "j.cancellation_requested_at IS NOT NULL",
        "j.execution_deadline<=stamp",
        "gmi.private_research_member(m.owner_user_id,m.trial_id)",
        "gmi.product_job_commercial_reference(j,checkpoint_value->'current',sealed_at)",
    ):
        assert guard in previous and guard in result
    assert result.count("automatic-research-plan-v7") == 5
