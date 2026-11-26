"""Official-site source scheduling matches the claim before checking its lease."""

import pytest

from game_market_intel.storage.postgresql import (
    event_model_fees,
    news_model_cost,
    request_site_schedule,
    site_claim_upgrade,
)


@pytest.mark.parametrize(
    "original", [news_model_cost.RESERVE, event_model_fees.RESERVE]
)
def test_fee_reservation_checks_the_original_input_once(original: str) -> None:
    before, after = original.split(
        "gmi.require_product_job_operation(p_owner,'news',p_operation,true)"
    )
    changed = site_claim_upgrade.bind_reservation(original)
    assert changed.startswith(before)
    assert changed.endswith(after)
    assert "linked.owner_user_id IS DISTINCT FROM p_owner" in before
    assert "kind='news' AND operation_id=p_operation" in before
    assert "gmi.lock_daily_product_execution(p_owner)" in before
    assert (
        "gmi.require_product_job_model_phase(p_owner,linked.attempt_id,'news')"
        in changed
    )
    assert "gmi.require_news_model_input(p_owner,linked.attempt_id,300)" in after
    assert "IF value IS DISTINCT FROM expected" in after
    assert "News fee operation already exists." in after
    if original == event_model_fees.RESERVE:
        assert (
            "gmi.read_event_model_input_internal(p_owner,linked.attempt_id,300)"
            in after
        )


def test_only_the_bound_job_reaches_the_raising_guard() -> None:
    # The following ordinary web claim must keep its own guard.
    following = (
        "    IF EXISTS(SELECT 1 FROM gmi.official_web_collection_records "
        "WHERE operation_id=p_operation)"
    )
    original = request_site_schedule.source(following)
    changed = site_claim_upgrade.bind_claim(original)
    claim, outer = changed.split(") SELECT 1 FROM claimed ", 1)

    assert "WITH claimed AS MATERIALIZED (SELECT j AS job" in claim
    for condition in (
        "j.owner_user_id=k.owner_user_id AND j.request_id=k.attempt_id",
        "e.owner_user_id=k.owner_user_id AND e.attempt_id=k.attempt_id",
        "k.owner_user_id=p_owner AND k.binding->>'operation_id'=p_operation::text",
        "k.worker_id=j.worker_id AND k.fence=j.fence",
        "k.binding->>'plan_sha256'=e.sha256 AND e.request_sha256=j.request_sha256",
        "k.state IN ('robots_claimed','page_claimed')",
        "c.enabled AND c.revision=e.policy_revision",
        "u.policy=e.plan->'policy'",
    ):
        assert condition in claim
    assert "require_product_job_source_phase(" not in claim
    assert outer.startswith(
        "WHERE gmi.require_product_job_source_phase(claimed.job,'research') IS TRUE)"
    )
    assert outer.endswith(following)
    with pytest.raises(ValueError, match="predecessor is ambiguous"):
        site_claim_upgrade.bind_claim(changed)
