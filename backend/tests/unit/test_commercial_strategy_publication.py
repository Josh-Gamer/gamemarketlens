"""Exact successor anchors reject unrelated bodies; old versions stay present."""

from collections.abc import Callable

import pytest

from game_market_intel.storage.postgresql import automatic_model_install as automatic
from game_market_intel.storage.postgresql import automatic_original_schema as original
from game_market_intel.storage.postgresql import commercial_strategy_publication as sql
from game_market_intel.storage.postgresql import (
    competition_model_commands as competition,
)
from game_market_intel.storage.postgresql import news_strategy_publication as news
from game_market_intel.storage.postgresql import product_job_phase_model as phase
from game_market_intel.storage.postgresql import (
    semantic_validation_collection_rules as semantic,
)
from game_market_intel.storage.postgresql import strategy_commands as strategy
from game_market_intel.storage.postgresql import strategy_saved_reference as reference
from game_market_intel.storage.postgresql import (
    strategy_timing_collection_rules as timing,
)

# Construct the affected predecessor layers from their real definitions, not a
# permissive replacement stub. Full catalog admission is a separate SQL proof.
PREDECESSORS = (
    (
        sql.competition,
        news.competition(
            phase.competition(
                semantic.model_guard(
                    timing.model_guard(automatic.guard_body(competition.GUARD))
                )
            )
        ),
    ),
    (sql.original, news.original(original.GUARD)),
    (
        sql.command,
        news.command(
            semantic.strategy_command(
                automatic.command_body(competition.command_body(strategy.COMMAND))
            )
        ),
    ),
    (sql.reference, reference.REFERENCE),
)


@pytest.mark.parametrize("transform,previous", PREDECESSORS)
def test_only_exact_predecessor_is_extended(
    transform: Callable[[str], str], previous: str
) -> None:
    updated = transform(previous)
    assert updated != previous
    assert "saved_strategic_research_v4" in updated
    assert "saved_strategic_research_v5" in updated
    # Installing a successor twice or applying it to an unrelated revision must
    # fail before a caller executes any generated SQL.
    with pytest.raises(ValueError):
        transform(updated)
    with pytest.raises(ValueError):
        transform("SELECT true")


def test_guard_extensions_keep_independent_fee_and_phase_authority() -> None:
    transformed = [change(value) for change, value in PREDECESSORS]
    assert "gmi.require_product_job_model_phase" in transformed[0]
    assert "gmi.password_business_guard" in transformed[0]
    assert "IS DISTINCT FROM item.bundle_digest" in transformed[1]
    assert "gmi.automatic_strategy_allowed" in transformed[2]
    assert "gmi.require_product_job_model_phase" in transformed[2]
    assert "model.synthesis_spent ELSE model.review_spent" in transformed[3]
    assert "model.slot_released IS DISTINCT FROM true" in transformed[3]
