"""Equivalent Unicode rejection with bounded scanning of long reader wording."""

from __future__ import annotations

import pytest

from game_market_intel.research_reports.strategy_numeric_facts import (
    _UNBOUND_CHARACTER,
    LANGUAGES,
    NumericTemplate,
)


def test_every_unicode_codepoint_preserves_the_original_rejection_set() -> None:
    # Includes supplementary decimal digits, controls, bidi markers and lone
    # surrogates. This independent predicate is the pre-optimization contract.
    for point in range(0x110000):
        char = chr(point)
        forbidden = (
            char.isdecimal()
            or point < 32
            or 127 <= point <= 159
            or 0x202A <= point <= 0x202E
            or 0x2066 <= point <= 0x2069
        )
        assert bool(_UNBOUND_CHARACTER.search(char)) == forbidden, hex(point)


@pytest.mark.parametrize(
    "bad", ["5", "９", "\U0001d7ce", "\u202e", "\x00", "[[N:broken]]"]
)
def test_long_wording_rejects_a_late_unbound_value_in_each_language(bad: str) -> None:
    text = "Evidence " * 175 + bad + " end"
    for language in LANGUAGES:
        wording = NumericTemplate(en=text, zh_cn=text, zh_tw=text)
        with pytest.raises(ValueError, match="unbound values or syntax"):
            wording.references(language)


def test_marker_digits_remain_bound_and_nondecimal_text_is_unchanged() -> None:
    reference = "n-" + "1" * 24
    text = "長文" * 700 + " ² Ⅵ [[N:" + reference + "]]"
    wording = NumericTemplate(en=text, zh_cn=text, zh_tw=text)
    assert all(wording.references(language) == (reference,) for language in LANGUAGES)
