"""Exact recovery successors; runtime locking/expiry still require native proof."""

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest

from game_market_intel.storage.postgresql import automatic_recovery_claims as claims
from game_market_intel.storage.postgresql import competition_product_deadline as timing
from game_market_intel.storage.postgresql import daily_product_expiry_schema as expiry
from game_market_intel.storage.postgresql import news_model_reconciliation as news
from game_market_intel.storage.postgresql import official_web_unsent_recovery as web
from game_market_intel.storage.postgresql import official_web_wait_recovery as wait
from game_market_intel.storage.postgresql import product_job_recovery as queue
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

if TYPE_CHECKING:
    from test_official_web_resume import PREDECESSORS as RESUME
else:
    from tests.unit.test_official_web_resume import PREDECESSORS as RESUME


def installed_next_source() -> str:
    # Reuse the actual SC27 statement pieces and the subsequent SC32/39/43
    # exact constructors. This is source compatibility, not an installed catalog.
    value = replace_once(
        claims.NEXT,
        "    SELECT CASE WHEN EXISTS",
        "    SELECT min(due) FROM (\n    SELECT CASE WHEN EXISTS",
    )
    value = replace_once(
        value,
        "    ELSE NULL END\n",
        "    ELSE NULL END AS due\n    UNION ALL\n"
        + expiry.NEXT_DEADLINES
        + ") product_deadlines\n",
    )
    return news.pending(queue.wakeup_body(timing.next_deadlines_body(value)))


PREDECESSORS = (
    (wait.resumable, RESUME[1][1](RESUME[1][2])),
    (
        wait.settlement,
        web.expiry(news.expiry(queue.settlement_body(timing.reap_body(expiry.REAP)))),
    ),
    (wait.wakeup, installed_next_source()),
)


@pytest.mark.parametrize(
    "transform,previous", PREDECESSORS, ids=["eligibility", "fee-reaper", "wakeup"]
)
def test_wait_recovery_requires_one_exact_successor(
    transform: Callable[[str], str], previous: str
) -> None:
    after = transform(previous)
    assert after != previous
    with pytest.raises(ValueError):
        transform(after)
    with pytest.raises(ValueError):
        transform("SELECT false")


@pytest.mark.parametrize(
    "transform,previous", PREDECESSORS, ids=["eligibility", "fee-reaper", "wakeup"]
)
def test_wait_recovery_preserves_existing_refusals(
    transform: Callable[[str], str], previous: str
) -> None:
    after = transform(previous)
    for line in previous.splitlines():
        if "RAISE EXCEPTION" in line:
            assert line.strip() in after
    assert after.count("SECURITY DEFINER") == previous.count("SECURITY DEFINER")
    assert "GRANT" not in after and "ALTER TABLE" not in after


def test_only_sealed_live_wait_is_excluded_from_premature_reaping() -> None:
    previous = PREDECESSORS[1][1]
    after = wait.settlement(previous)
    for preserved in (
        "gmi.daily_product_deadline(a.state)<=clock_timestamp()",
        "gmi.daily_product_operations_fenced(attempt.owner_user_id,attempt.attempt_id)",
        "gmi.validate_official_web_product_sources(attempt.state)",
        "source_charge->'receipt'='null'::jsonb AND "
        "source_charge->'cancelled_at'='null'::jsonb",
    ):
        assert preserved in previous and preserved in after
    assert after.count("AND NOT gmi.official_web_accounting_wait_active(j)") == 1
    for scope in (
        "j.cancellation_requested_at IS NULL",
        "j.execution_deadline>statement_timestamp()",
        "w.closed_at IS NULL AND w.deadline_at>statement_timestamp()",
        "w.scope->>'request_sha256'=j.request_sha256",
    ):
        assert scope in wait.ACTIVE


def test_open_or_unsuccessful_wait_is_not_a_new_product_claim() -> None:
    after = wait.resumable(PREDECESSORS[0][1])
    assert after.index(
        "w.closed_at IS NULL OR w.close_reason IS DISTINCT FROM 'ready'"
    ) < after.index("RETURN false")
    for scope in (
        "j.cancellation_requested_at IS NOT NULL",
        "j.execution_deadline<=stamp",
        "gmi.daily_product_operations_fenced(j.owner_user_id,j.request_id)",
        "gmi.private_research_member(m.owner_user_id,m.trial_id)",
    ):
        assert scope in after
