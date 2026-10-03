"""Quantity protection prevents accepted digits from losing their magnitude."""

from __future__ import annotations

import pytest

from game_market_intel.research_reports.report_language import TranslationSource
from game_market_intel.research_reports.translation_anchors import (
    ProtectedTranslation,
    protect_translation,
)


def protected(text: str) -> ProtectedTranslation:
    return protect_translation(
        TranslationSource("fact-123456789abc", text, ("fact-123456789abc",), True)
    )


@pytest.mark.parametrize(
    "quantity",
    [
        "18 quintillion",
        "1.5 million",
        "2 hundred thousand",
        "3 BILLION",
        "4\u00a0trillion",
        "5万亿",
        "6萬億",
        "7兆",
        "USD 8 million",
        "$9 billion",
        "10 million EUR",
    ],
)
def test_quantity_and_currency_round_trip_without_rescaling(quantity: str) -> None:
    masked = protected(f"More than {quantity} units.")
    assert [value for _, value in masked.anchors] == [quantity]
    token = masked.anchors[0][0]
    assert masked.restore(f"超过{token}个。") == f"超过{quantity}个。"
    with pytest.raises(ValueError, match="protected source anchors"):
        masked.restore("超过18个。")


def test_quintillion_cannot_disappear_while_18_survives() -> None:
    masked = protected("There are over 18 quintillion planets.")
    assert len(masked.anchors) == 1
    assert "quintillion" not in masked.original
    assert masked.restore(masked.original) == "There are over 18 quintillion planets."
    with pytest.raises(ValueError, match="protected source anchors"):
        masked.restore("其中有超过18个行星。")


def test_numeric_word_cannot_become_unprotected_digits() -> None:
    masked = protected("A two-dimensional adventure.")
    with pytest.raises(ValueError, match="digits outside protected anchors"):
        masked.restore("一款2D冒险游戏。")
    assert masked.restore("一款二维冒险游戏。") == "一款二维冒险游戏。"


def test_scale_word_must_end_at_a_word_boundary() -> None:
    masked = protected("18 millionaires; 20 billionth attempts.")
    assert [value for _, value in masked.anchors] == ["18", "20"]


def test_url_precedes_quantity_matching() -> None:
    text = "See https://example.org/18million?price=$9 for 18 million worlds."
    masked = protected(text)
    assert [value for _, value in masked.anchors] == [
        "https://example.org/18million?price=$9",
        "18 million",
    ]
    assert masked.restore(masked.original) == text
