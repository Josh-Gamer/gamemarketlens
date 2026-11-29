"""The new pilot has distinct immutable inputs, operation IDs, and a fixed spend."""

from game_market_intel.research_reports.quality_pair import factorio_manifest
from game_market_intel.research_reports.quality_pair import (
    hollow_knight_manifest as study,
)


def test_hollow_knight_uses_one_original_and_eleven_distinct_operations() -> None:
    assert study.ORIGINAL != factorio_manifest.ORIGINAL
    assert len({study.DRAFT, *study.TRANSLATIONS}) == 4
    assert {study.DRAFT, *study.TRANSLATIONS}.isdisjoint(
        {factorio_manifest.DRAFT, *factorio_manifest.TRANSLATIONS}
    )
    assert len({n.operation for n in study.NODES + factorio_manifest.NODES}) == 22
    assert [(n.ordinal, n.language) for n in study.NODES if n.arm == "shared"] == [
        (49, None),
        (51, "en"),
        (52, "zh-CN"),
        (53, "zh-TW"),
    ]
    assert [(n.ordinal, n.gate) for n in study.NODES if n.gate] == [(55, 54), (56, 55)]
    assert sum(n.reserve for n in study.NODES if not n.gate) == 2_191_236_000
    assert (
        sum(n.reserve for n in study.NODES) == study.MAXIMUM_NANO_USD == 2_675_276_000
    )
