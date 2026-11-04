"""Exact shared-lane composition; this is not native PostgreSQL acceptance."""

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest

from game_market_intel.storage.postgresql import official_web_wait_source as waiting

if TYPE_CHECKING:
    from test_official_web_source_schedule import PREDECESSORS
else:
    from tests.unit.test_official_web_source_schedule import PREDECESSORS


@pytest.mark.parametrize(
    "index,transform", [(0, waiting.source), (1, waiting.parent), (2, waiting.command)]
)
def test_only_expected_source_definition_can_be_extended(
    index: int, transform: Callable[[str], str]
) -> None:
    _, old_transform, oldest = PREDECESSORS[index]
    current = old_transform(oldest)
    result = transform(current)
    with pytest.raises(ValueError):
        transform(result)
    with pytest.raises(ValueError):
        transform("SELECT true")
    if index == 2:
        for retained in (
            "gmi.require_product_job_source(",
            "gmi.password_business_guard",
            "source_queue_duplicate",
            "source_queue_full",
            "source_owner_queue_full",
            "state='running')>=2",
            "state='waiting')>=12",
            "interval '90 seconds'",
            "item.credential_digest IS DISTINCT FROM",
            "p_step='gamalytic-detail'",
        ):
            assert retained in current and retained in result
        assert "p_step='official-web-logs' THEN 10" in result
        assert (
            "AND p_step IN('official-web-search','official-web-extract') THEN 30"
            in result
        )
        assert result.index("Web lookup source claim unavailable.") < result.index(
            "source_schedule_control WHERE singleton=1 FOR UPDATE"
        )
    elif index == 1:
        assert "l.lease_expires_at,w.deadline_at,j.execution_deadline" in result
        assert "l.finished_at IS NULL AND w.closed_at IS NULL" in result
    else:
        assert "gmi.check_official_web_accounting_lookup" in result


def test_no_new_provider_lane_budget_or_old_worker_impersonation() -> None:
    assert "source_one_provider" not in waiting.DDL
    assert "official-web-logs" in waiting.DDL
    for text in (waiting.COMMAND, waiting.DDL):
        for forbidden in (
            "app.product_job_worker",
            "app.product_job_fence",
            "GRANT ",
            "CREATE TABLE",
        ):
            assert forbidden not in text
    assert (
        "gmi.source_turn_command(p_owner,p_lookup,p_lookup,'tavily','report'"
        in waiting.COMMAND
    )
    assert (
        "gmi.source_dispatch_guard(p_owner,p_lookup,'tavily','report','official-web-logs',false)"
        in waiting.COMMAND
    )
    assert (
        waiting.COMMAND.count(
            "set_config(names[index_value],previous[index_value],true)"
        )
        == 2
    )
    assert "EXCEPTION WHEN OTHERS THEN" in waiting.COMMAND
    assert (
        "SELECT * INTO turn FROM gmi.source_turns WHERE request_id=p_lookup"
        in waiting.COMMAND
    )
