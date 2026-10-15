"""The SC26 claim retains its lease guard while local maintenance is restored."""

import pytest

from game_market_intel.storage.postgresql.administration_recovery_claims import (
    AUTOMATIC_CLAIM_WITH_MANUAL,
)
from game_market_intel.storage.postgresql.product_expiry_recovery_upgrade import (
    restore_maintenance,
)


def test_restoration_precedes_optional_lookup_without_replacing_manual_guard() -> None:
    previous = AUTOMATIC_CLAIM_WITH_MANUAL
    restored = restore_maintenance(previous)
    call = "    PERFORM gmi.reap_daily_products(NULL);\n"
    assert restored.count(call) == 1
    assert restored.replace(call, "") == previous
    assert restored.index(call) < restored.index(
        "IF NOT EXISTS(SELECT 1 FROM gmi.model_recovery_control"
    )
    with pytest.raises(ValueError, match="predecessor"):
        restore_maintenance(restored)


@pytest.mark.parametrize(
    "previous",
    ["", "IF NOT EXISTS(SELECT 1 FROM other", AUTOMATIC_CLAIM_WITH_MANUAL * 2],
)
def test_unrecognized_claim_predecessor_is_rejected(previous: str) -> None:
    with pytest.raises(ValueError):
        restore_maintenance(previous)
