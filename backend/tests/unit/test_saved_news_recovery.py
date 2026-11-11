"""Exact SQL correction; native recovery acceptance is a separate gate."""

import pytest

from game_market_intel.storage.postgresql import (
    commercial_product_definitions as commercial,
)
from game_market_intel.storage.postgresql import news_product_definitions as news
from game_market_intel.storage.postgresql import official_web_resume as web
from game_market_intel.storage.postgresql import official_web_wait_recovery as wait
from game_market_intel.storage.postgresql import product_job_resume as base
from game_market_intel.storage.postgresql import saved_news_recovery as repair


def predecessor() -> str:
    return wait.resumable(
        web.eligible(
            commercial.TRANSFORMS[base.ELIGIBLE_SIGNATURE](
                news.TRANSFORMS[base.ELIGIBLE_SIGNATURE](base.ELIGIBLE)
            )
        )
    )


def test_historical_news_read_stays_inside_restored_owner_scope() -> None:
    before = predecessor()
    after = repair.eligible(before)
    owner = after.index("set_config('app.current_user_id',j.owner_user_id::text,true)")
    call = after.index("news_reference:=gmi.product_job_news_reference(j,stamp)")
    handler = after.index("EXCEPTION WHEN OTHERS THEN", owner)
    compare = after.index("checkpoint_value#>'{completed,-1,reference}'=news_reference")
    assert owner < call < handler < compare
    restore = "set_config('app.current_user_id',owner_context,true)"
    assert after.count(restore) == before.count(restore) == 2
    assert after.index(restore, handler) < after.index("RAISE;", handler)
    assert after.index(restore, after.index("RAISE;", handler)) < compare
    old_handler = before.index("EXCEPTION WHEN OTHERS THEN")
    assert before.index("gmi.product_job_news_reference(j,stamp)") > before.index(
        restore, before.index("RAISE;", old_handler)
    )
    for guard in (
        "gmi.daily_product_operations_fenced(j.owner_user_id,j.request_id)",
        "j.cancellation_requested_at IS NOT NULL",
        "j.execution_deadline<=stamp",
        "gmi.private_research_member(m.owner_user_id,m.trial_id)",
        "gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content)",
        "gmi.product_job_strategy_reference(j,stamp)",
        "gmi.product_job_official_web_calls_ready(a)",
    ):
        assert before.count(guard) == after.count(guard) > 0
    assert after.count("RETURN") == before.count("RETURN")


def test_reapplication_and_changed_checkpoint_fragment_are_rejected() -> None:
    before = predecessor()
    with pytest.raises(ValueError):
        repair.eligible(repair.eligible(before))
    changed = before.replace("checkpoint_value:=", "checkpoint_value :=")
    with pytest.raises(ValueError):
        repair.eligible(changed)
