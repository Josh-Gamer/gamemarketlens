"""Exact SC48 successors; native parity is a separate required acceptance."""

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest

from game_market_intel.storage.postgresql import (
    event_product_definitions as definitions,
)
from game_market_intel.storage.postgresql import official_web_plan_rules as plans
from game_market_intel.storage.postgresql import official_web_plan_values as values
from game_market_intel.storage.postgresql import official_web_wait_plan_rules as wait

if TYPE_CHECKING:
    from test_official_web_checkpoint import PREDECESSORS as CHECKPOINT
    from test_official_web_execution_rules import PREDECESSORS as EXECUTION
    from test_official_web_policy_admission import PREDECESSORS as POLICY
else:
    from tests.unit.test_official_web_checkpoint import PREDECESSORS as CHECKPOINT
    from tests.unit.test_official_web_execution_rules import PREDECESSORS as EXECUTION
    from tests.unit.test_official_web_policy_admission import PREDECESSORS as POLICY

PREDECESSORS = (
    (wait.reservations, values.RESERVATIONS),
    (wait.inventory, plans.INVENTORY),
    (wait.finite_plan, POLICY[2][0](POLICY[2][1])),
    (wait.quote, POLICY[3][0](POLICY[3][1])),
    (wait.seconds, POLICY[4][0](POLICY[4][1])),
    (wait.bind, EXECUTION[0][1](EXECUTION[0][2])),
    (wait.state, EXECUTION[1][1](EXECUTION[1][2])),
    (wait.start, EXECUTION[4][1](EXECUTION[4][2])),
    (
        wait.product_command,
        dict(definitions.FUNCTIONS)[
            "official_web_product_command_internal(uuid,integer,bytea,bytea,integer,text,bytea)"
        ],
    ),
    (wait.checkpoint, CHECKPOINT[0][1](CHECKPOINT[0][2])),
)


@pytest.mark.parametrize("transform,previous", PREDECESSORS)
def test_wait_successor_requires_exact_predecessor_once(
    transform: Callable[[str], str], previous: str
) -> None:
    result = transform(previous)
    assert result != previous
    with pytest.raises(ValueError):
        transform(result)
    with pytest.raises(ValueError):
        transform("SELECT true")


@pytest.mark.parametrize("transform,previous", PREDECESSORS)
def test_wait_successor_preserves_existing_refusals(
    transform: Callable[[str], str], previous: str
) -> None:
    result = transform(previous)
    original_refusals = [
        line.strip() for line in previous.splitlines() if "RAISE EXCEPTION" in line
    ]
    assert original_refusals
    assert all(line in result for line in original_refusals)
    assert result.count("SECURITY DEFINER") == previous.count("SECURITY DEFINER")
    assert "GRANT" not in result and "ALTER TABLE" not in result


def test_old_allowlist_rejects_opt_in_and_successor_keeps_fixed_mode() -> None:
    original = (
        "p_web-ARRAY['provider_permission','page_permission',"
        "'search_quote','extract_quote']"
    )
    assert original in values.RESERVATIONS
    assert (
        "IS DISTINCT FROM to_jsonb('official-web-accounting-wait-v1'::text)"
        in wait.SECONDS
    )
    assert "IF p_mode IS NULL THEN RETURN 0" in wait.SECONDS
    assert "RETURN 1800" in wait.SECONDS
    assert all("SECURITY INVOKER" in body for _, body in wait.FUNCTIONS)
