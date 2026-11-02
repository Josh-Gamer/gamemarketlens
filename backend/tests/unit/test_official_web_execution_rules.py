"""Inactive web execution successors retain exact legacy protection chains."""

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest

from game_market_intel.storage.postgresql import automatic_research_commands as request
from game_market_intel.storage.postgresql import automatic_research_install as install
from game_market_intel.storage.postgresql import commercial_product_definitions as prior
from game_market_intel.storage.postgresql import competition_product_deadline as daily
from game_market_intel.storage.postgresql import news_execution_rules as news
from game_market_intel.storage.postgresql import official_web_execution_rules as web
from game_market_intel.storage.postgresql import product_job_phase_coverage as coverage
from game_market_intel.storage.postgresql import product_job_phase_start as phase_start
from game_market_intel.storage.postgresql import product_job_start as job_start
from game_market_intel.storage.postgresql import (
    product_job_strategy_handoff as strategy,
)
from game_market_intel.storage.postgresql import (
    semantic_validation_policy_rules as semantic,
)
from game_market_intel.storage.postgresql import strategy_timing_policy_rules as timing

if TYPE_CHECKING:
    from test_commercial_policy_admission import OLD_BIND
else:
    from tests.unit.test_commercial_policy_admission import OLD_BIND

BIND = prior.TRANSFORMS[request.BIND_SIGNATURE](OLD_BIND)
STATE = prior.TRANSFORMS[request.STATE_SIGNATURE](
    news.state(semantic.state(timing.state(request.STATE)))
)
DEADLINE = prior.TRANSFORMS[daily.DEADLINE_SIGNATURE](
    news.budget_branch(timing.budget_branch(install.deadline_body(daily.DEADLINE)))
)
GUARD = prior.TRANSFORMS[daily.GUARD_SIGNATURE](
    news.budget_branch(timing.budget_branch(install.budget_guard_body(daily.GUARD)))
)
START = prior.TRANSFORMS[job_start.SIGNATURE](phase_start.start(job_start.START))
COVERAGE = prior.TRANSFORMS[coverage.SIGNATURE](strategy.coverage(coverage.COVERAGE))
PREDECESSORS = (
    (request.BIND_SIGNATURE, web.bind, BIND),
    (request.STATE_SIGNATURE, web.state, STATE),
    (daily.DEADLINE_SIGNATURE, web.budget_branch, DEADLINE),
    (daily.GUARD_SIGNATURE, web.budget_guard, GUARD),
    (job_start.SIGNATURE, web.start, START),
    (coverage.SIGNATURE, web.coverage, COVERAGE),
)


@pytest.mark.parametrize("signature,transform,previous", PREDECESSORS)
def test_successor_refuses_wrong_or_already_extended_definition(
    signature: str, transform: Callable[[str], str], previous: str
) -> None:
    updated = transform(previous)
    assert signature and updated != previous
    with pytest.raises(ValueError):
        transform(updated)
    with pytest.raises(ValueError):
        transform("SELECT true")


def test_new_binding_keeps_request_session_fence_and_replay_guards() -> None:
    value = web.bind(BIND)
    for guard in (
        "Automatic research replay differs.",
        "Automatic research authority differs.",
        "j.worker_id=NULLIF(current_setting('app.product_job_worker',true),'')::uuid",
        "j.fence=NULLIF(current_setting('app.product_job_fence',true),'')::bigint",
        "j.cancellation_requested_at IS NULL",
        "j.session_id=session_value AND j.credential_digest=credential",
        "j.lease_expires_at>clock_timestamp()",
        "Automatic research remaining time unavailable.",
        "Automatic source expires before completion.",
    ):
        assert guard in value


def test_start_serializes_explicit_unresolved_source_charges() -> None:
    value = web.start(START)
    assert "'source_charges'" in value
    assert "'receipt',NULL,'cancelled_at',NULL" in value
    for guard in (
        "Product start requires its current execution lease.",
        "Product start clock or unused reservation unavailable.",
        "gmi.bind_automatic_research_plan",
        "gmi.initialize_product_job_checkpoint",
        "gmi.daily_product_deadline",
    ):
        assert guard in value
    # This is a definition check only. Native whole-start/checkpoint acceptance
    # remains open until the successor checkpoint and recovery chain is complete.


def test_updates_recheck_source_custody_without_rebinding_old_plans() -> None:
    value = web.budget_guard(GUARD)
    before_insert = value.split("IF budget='null'::jsonb THEN RETURN NEW;", 1)[0]
    assert "Product execution budget is immutable." in before_insert
    assert "gmi.validate_official_web_product_sources(NEW.state)" in before_insert
    assert "gmi.validate_automatic_product_state(NEW.state)" not in before_insert
