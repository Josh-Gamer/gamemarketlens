"""Typed IGDB player ceilings; never parse narrative digits or infer support."""

from __future__ import annotations

from decimal import Decimal

from game_market_intel.research_reports.play_semantics import PlaySemanticMaterial
from game_market_intel.research_reports.strategy_numeric_facts import (
    NumericFact,
    NumericMeaning,
)
from game_market_intel.research_reports.strategy_play_context import PlayNumericContext


def play_numeric_facts(
    material: PlaySemanticMaterial, title: str
) -> tuple[NumericFact, ...]:
    if not material.permitted("model"):
        return ()
    facts = []
    for chunk in material.chunks:
        original = chunk.evidence
        for row in chunk.rows:
            values: tuple[tuple[NumericMeaning, int | None], ...] = (
                ("offline_coop_player_ceiling", row.features.offlinecoopmax),
                ("offline_total_player_ceiling", row.features.offlinemax),
                ("online_coop_player_ceiling", row.features.onlinecoopmax),
                ("online_total_player_ceiling", row.features.onlinemax),
            )
            for meaning, value in values:
                # Zero remains in the exact evidence as an unknown ceiling.
                if value is None or value == 0:
                    continue
                facts.append(
                    NumericFact(
                        subject_id=material.subject_id,
                        subject_title=title,
                        evidence_id=original.evidence_id,
                        evidence_sha256=original.content_sha256,
                        meaning=meaning,
                        value=Decimal(value),
                        unit="players",
                        observed_at=original.observed_at,
                        scope=f"IGDB / {row.locator}",
                        qualification="igdb_platform_player_ceiling",
                        play_context=PlayNumericContext(
                            source_index=row.source_index, platform=row.platform
                        ),
                    )
                )
    return tuple(facts)
