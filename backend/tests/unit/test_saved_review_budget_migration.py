"""The single-report operation follows the existing shared and owner cap semantics."""

import pytest

from game_market_intel.storage.postgresql.saved_event_review_commands import ADMIT
from game_market_intel.storage.postgresql.saved_review_budget_upgrade import (
    shared_budget_admission,
)


def test_only_the_shared_cap_becomes_optional() -> None:
    amount = "spent_units+assessed_units+held_units+due<=limit_units"
    optional = f"(limit_units IS NULL OR {amount})"
    prefix, update = ADMIT.split("UPDATE gmi.research_cost_control SET ")
    shared, suffix = update.split(";", 1)
    assert optional in suffix.split("UPDATE gmi.saved_event_reviews")[0]
    assert shared.endswith(f"AND active_count<max_active AND {amount}")
    expected = prefix + "UPDATE gmi.research_cost_control SET "
    expected += shared.removesuffix(amount) + optional + ";" + suffix
    assert shared_budget_admission(ADMIT) == expected


@pytest.mark.parametrize("source", ["", ADMIT + ADMIT])
def test_missing_or_ambiguous_predecessor_is_rejected(source: str) -> None:
    with pytest.raises(ValueError, match="ambiguous"):
        shared_budget_admission(source)
