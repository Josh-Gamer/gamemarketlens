"""One original with shared language editions and bounded candidate work."""

from game_market_intel.research_reports.quality_pair import factorio_manifest as study
from game_market_intel.research_reports.quality_pair import openttd_manifest as previous
from game_market_intel.research_reports.quality_pair.saved_game_credit import credit


def test_factorio_manifest_pins_shared_work_and_conditional_spend() -> None:
    shared = [n for n in study.NODES if n.arm == "shared"]
    assert [(n.ordinal, n.language) for n in shared] == [
        (38, None),
        (40, "en"),
        (41, "zh-CN"),
        (42, "zh-TW"),
    ]
    assert len({n.operation for n in study.NODES + previous.NODES}) == 21
    assert len({study.DRAFT, *study.TRANSLATIONS}) == 4
    assert sum(n.reserve for n in study.NODES if n.gate is None) == 2_191_236_000
    assert [(n.ordinal, n.gate) for n in study.NODES if n.gate] == [(44, 43), (45, 44)]
    assert (
        sum(n.reserve for n in study.NODES) == study.MAXIMUM_NANO_USD == 2_675_276_000
    )


def test_only_bound_player_wording_gets_a_translation_credit() -> None:
    item = dict(
        unit_id="claim-example",
        support=["fact-a"],
        contrary=[],
        classification="quotation",
    )
    evidence = {"fact-a": {"stream": "steam_reviews", "language": "schinese"}}
    source = "希望改进聊天"
    assert (
        credit(
            item, evidence, "en", dict(original=source, reading="I hope chat improves.")
        )
        == "One Steam player's comment · translated from Simplified Chinese"
    )
    assert (
        credit(item, evidence, "en", dict(original=source, reading=source))
        == "One Steam player's comment"
    )
    assert (
        credit(item, evidence, "zh-CN", dict(original=source, reading=source))
        == "一位 Steam 玩家的评论 · 原文"
    )
    assert (
        credit(
            item,
            evidence,
            "en",
            dict(original="I play co-op.", reading="I play co-op."),
        )
        == "One Steam player's comment"
    )
    assert credit({**item, "contrary": ["other"]}, evidence, "en", {}) is None
