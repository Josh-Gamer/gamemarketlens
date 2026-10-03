"""Numeric and URL transport cannot relax the final source-bound validators."""

from __future__ import annotations

import pytest

from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportTranslation,
    TranslationSource,
)
from game_market_intel.research_reports.translation_anchors import protect_translation


def source(text: str, key: str = "fact-123456789abc") -> TranslationSource:
    return TranslationSource(key, text, (key,), True)


def validate(original: TranslationSource, text: str) -> None:
    JointReportPresentation(
        language="zh-CN",
        translations=(
            ReportTranslation(
                unit_id=original.unit_id, original_sha256=original.sha256, text=text
            ),
        ),
        untranslated_unit_ids=(),
        coverage="complete",
    ).validate_sources((original,))


def test_translated_words_keep_zeros_dates_scores_versions_and_exact_url() -> None:
    original = source(
        "Agent 007 joins 00 on 2026-05-27; rated 7/10, 7/10; version 1.2.3. "
        "See https://example.org/game/007?score=7&version=1.2.3"
    )
    protected = protect_translation(original)
    assert [value for _, value in protected.anchors] == [
        "007",
        "00",
        "2026-05-27",
        "7/10",
        "7/10",
        "1.2.3",
        "https://example.org/game/007?score=7&version=1.2.3",
    ]
    translated = (
        protected.original.replace("Agent ", "特工")
        .replace(" joins ", "加入")
        .replace(" on ", "，日期为")
        .replace("rated ", "评分")
        .replace("version ", "版本")
        .replace("See ", "参见 ")
    )
    restored = protected.restore(translated)
    assert restored == (
        "特工007加入00，日期为2026-05-27; 评分7/10, 7/10; 版本1.2.3. "
        "参见 https://example.org/game/007?score=7&version=1.2.3"
    )
    assert "[[GML_ANCHOR_" not in restored
    validate(original, restored)


@pytest.mark.parametrize(
    "text",
    [
        "No numeric content.",
        "Literal [[GML_ANCHOR_fact-123456789abc_0]] and 007",
        "A dangling [[GML_ANCHOR_ and 00",
        "https://example.org/[[GML_ANCHOR_fake_1]]?v=2",
    ],
)
def test_literal_transport_syntax_round_trips_in_one_pass(text: str) -> None:
    original = source(text)
    protected = protect_translation(original)
    assert protected.restore(protected.original) == text
    validate(original, text)


@pytest.mark.parametrize("fault", ["missing", "duplicate", "raw", "foreign", "broken"])
def test_missing_repeated_raw_or_foreign_tokens_are_rejected(fault: str) -> None:
    protected = protect_translation(source("Score 7/10 twice 7/10."))
    token, value = protected.anchors[0]
    replacement = {
        "missing": "",
        "duplicate": token + token,
        "raw": value,
        "foreign": protect_translation(
            source("Other 7/10", "fact-aaaaaaaaaaaa")
        ).anchors[0][0],
        "broken": token[:-1],
    }[fault]
    malformed = protected.original.replace(token, replacement)
    with pytest.raises(ValueError, match="protected source anchors"):
        protected.restore(malformed)


def test_extra_unmasked_digits_fail_before_restoration() -> None:
    protected = protect_translation(source("Score 7/10."))
    with pytest.raises(ValueError, match="digits outside protected anchors"):
        protected.restore(protected.original + " 999")


def test_extra_unmasked_link_still_fails_the_existing_validator() -> None:
    original = source("Score 7/10.")
    protected = protect_translation(original)
    restored = protected.restore(protected.original + " https://evil.example/new")
    with pytest.raises(ValueError, match="source link"):
        validate(original, restored)


@pytest.mark.parametrize("separator", ["", "-", "/", "."])
def test_joined_numeric_tokens_have_a_distinct_boundary_failure(
    separator: str,
) -> None:
    protected = protect_translation(source("Versions 2 and 3."))
    first, second = [token for token, _ in protected.anchors]
    with pytest.raises(ValueError, match="numeric anchor boundaries"):
        protected.restore(f"版本{first}{separator}{second}")


def test_linguistic_reordering_preserves_each_source_anchor() -> None:
    original = source("2020 is earlier than 2021.")
    protected = protect_translation(original)
    first, second = [token for token, _ in protected.anchors]
    restored = protected.restore(f"{second}晚于{first}。")
    assert restored == "2021晚于2020。"
    validate(original, restored)


def test_even_an_anchorless_unit_rejects_invented_transport_tokens() -> None:
    protected = protect_translation(source("Text."))
    with pytest.raises(ValueError, match="protected source anchors"):
        protected.restore("Text [[GML_ANCHOR_unknown]]")


@pytest.mark.parametrize(
    "amount",
    [
        "$70",
        "US$70",
        "R$ 70",
        "€69.99",
        "69,99 €",
        "£ 70",
        "¥70",
        "₹70",
        "₩70,000",
        "USD 70",
        "70 USD",
        "NT$70",
        "70\u00a0EUR",
        "CHF\u202f70.50",
        "$-70.00",
        "70 CAD",
    ],
)
def test_currency_and_amount_are_one_required_source_anchor(amount: str) -> None:
    original = source(f"Not worth {amount}; see https://example.org/?price=$70.")
    protected = protect_translation(original)
    assert [value for _, value in protected.anchors] == [
        amount,
        "https://example.org/?price=$70.",
    ]
    token = protected.anchors[0][0]
    url = protected.anchors[1][0]
    translated = protected.restore(f"价格{token}；参见 {url}")
    assert translated == f"价格{amount}；参见 https://example.org/?price=$70."
    validate(original, translated)
    with pytest.raises(ValueError, match="protected source anchors"):
        protected.restore(f"价格70；参见 {url}")


def test_old_saved_v1_translation_without_currency_still_validates() -> None:
    # New transport protection cannot make a previously accepted report unreadable.
    validate(source("Not worth $70."), "不值70。")
