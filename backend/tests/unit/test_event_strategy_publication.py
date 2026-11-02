"""Version dispatch and invariant protection for private publication successors."""

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest

from game_market_intel.storage.postgresql import (
    commercial_strategy_publication as commercial,
)
from game_market_intel.storage.postgresql import event_strategy_publication as sql
from game_market_intel.storage.postgresql import strategy_capacity_rules as capacity

if TYPE_CHECKING:
    from test_commercial_strategy_publication import PREDECESSORS as COMMERCIAL
else:
    from tests.unit.test_commercial_strategy_publication import (
        PREDECESSORS as COMMERCIAL,
    )


def predecessors() -> tuple[tuple[Callable[[str], str], str], ...]:
    competition, original, command, reference = (
        change(previous) for change, previous in COMMERCIAL
    )
    return (
        (sql.sources, commercial.SOURCES),
        (sql.competition, capacity.competition(competition)),
        (sql.original, original),
        (sql.command, capacity.command(command)),
        (sql.reference, reference),
    )


@pytest.mark.parametrize("transform,previous", predecessors())
def test_exact_compatible_successor(
    transform: Callable[[str], str], previous: str
) -> None:
    updated = transform(previous)
    assert updated != previous
    assert "automatic-research-plan-v7" in updated or "automatic-product-v6" in updated
    with pytest.raises(ValueError):
        transform(updated)
    with pytest.raises(ValueError):
        transform("SELECT true")


def test_read_and_publication_keep_independent_sources_and_accounting() -> None:
    source, competition, original, command, reference = (
        change(previous) for change, previous in predecessors()
    )
    assert "gmi.read_saved_gamalytic_phases" in source
    assert "completed_at')::timestamptz>news_at" in source
    assert "context#>>'{binding,original,report_id}'" in source
    assert "IS DISTINCT FROM item.bundle_digest" in original
    assert "gmi.password_business_guard" in competition
    assert "gmi.require_product_job_model_phase" in competition
    for protected in (
        "gmi.automatic_strategy_allowed",
        "gmi.require_product_job_model_phase",
        "gmi.product_job_news_reference",
        "gmi.strategy_commercial_sources",
        "IS DISTINCT FROM news_value",
        "IS DISTINCT FROM commercial_value",
        "Expanded strategy requires saved commercial custody.",
    ):
        assert protected in command
    for protected in (
        "model.synthesis_spent ELSE model.review_spent",
        "model.slot_released IS DISTINCT FROM true",
        "gmi.product_job_news_reference",
        "gmi.product_job_collection_reference",
        "original.bundle_digest IS DISTINCT FROM",
        "saved.sha256 IS DISTINCT FROM encode(sha256(saved.content),'hex')",
    ):
        assert protected in reference
    assert "saved_strategic_research_v6" in command
    assert "strategy_evidence_v8" in reference
    assert "ELSE 'saved_strategic_research_v4'" in reference
    assert "THEN 'saved_strategic_research_v5'" in reference
