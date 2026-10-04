"""Protect exact source anchors during one translation; never repair model facts."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from game_market_intel.research_reports.report_language import (
    NUMERIC_ANCHOR_PATTERN,
    SOURCE_LINK_PATTERN,
    TranslationSource,
)

_PREFIX = "[[GML_ANCHOR_"
_TOKEN = re.compile(r"\[\[GML_ANCHOR_[^\]\n]*\]\]")
# Keep the source currency attached to its amount, without inferring which dollar
# or converting it. This transport rule affects new attempts, not saved v1 reads.
_CURRENCY = (
    r"(?:(?:US|CA|AU|NZ|HK|SG|NT|R|C|A)?[$£€¥₩₹₽₺₪฿₫₴₱₦₡₲₵₸]"
    r"|(?<![A-Za-z])(?:USD|EUR|GBP|JPY|CNY|RMB|TWD|HKD|KRW|INR|CAD|AUD|NZD"
    r"|SGD|BRL|MXN|CHF|SEK|NOK|DKK|PLN|TRY|RUB|ZAR)(?![A-Za-z]))"
)
_SPACE = r"[ \u00a0\u202f]*"
_AMOUNT = rf"[+−-]?{NUMERIC_ANCHOR_PATTERN}"
# A bare digit counter cannot detect "18 quintillion" becoming "18". Keep
# explicit magnitudes verbatim; never infer a scale or expand it into digits.
_SCALE_WORD = (
    r"(?i:hundred|thousand|million|billion|trillion|quadrillion|quintillion"
    r"|sextillion|septillion)"
)
_MAGNITUDE = (
    rf"(?:{_SCALE_WORD}(?: +{_SCALE_WORD})*(?![A-Za-z])|万亿|萬億|[十百千万亿萬億兆京])"
)
_QUANTITY = rf"{_AMOUNT}(?:{_SPACE}{_MAGNITUDE})?"
_MONEY = rf"(?:{_CURRENCY}{_SPACE}{_QUANTITY}|{_QUANTITY}{_SPACE}{_CURRENCY})"
# Whole URLs precede currency amounts and quantities. Literal marker prefixes
# are escaped too, so source text resembling transport syntax round-trips once.
_SOURCE = re.compile(f"{SOURCE_LINK_PATTERN}|{_MONEY}|{_QUANTITY}|{re.escape(_PREFIX)}")


class TranslationUnitFailure(ValueError):
    """Only a bound unit reference and counts; never source or translated text."""

    def __init__(self, unit_id: str, unit_index: int, counts: dict[str, int]) -> None:
        super().__init__("Translation unit validation failed.")
        self.unit_id, self.unit_index, self.counts = unit_id, unit_index, counts


@dataclass(frozen=True, slots=True)
class ProtectedTranslation:
    # Source values stay in the operation, outside diagnostic metadata.
    original: str
    anchors: tuple[tuple[str, str], ...]

    def diagnostic_counts(self, translated: str) -> dict[str, int]:
        """Count token failures without returning tokens, values or reply text."""
        expected = Counter(token for token, _ in self.anchors)
        observed = Counter(_TOKEN.findall(translated))
        outside = _TOKEN.sub("", translated)
        return {
            "anchors_expected": expected.total(),
            "anchors_missing": (expected - observed).total(),
            "anchors_extra": (observed - expected).total(),
            "unprotected_digits": len(re.findall(r"[0-9]", outside)),
            "malformed_prefixes": outside.count(_PREFIX),
        }

    def restore(self, translated: str) -> str:
        """Require each exact token once before restoring its saved source value."""
        values = dict(self.anchors)
        if Counter(_TOKEN.findall(translated)) != Counter(values.keys()) or (
            _PREFIX in _TOKEN.sub("", translated)
        ):
            raise ValueError("Translation changed protected source anchors.")
        if re.search(r"[0-9]", _TOKEN.sub("", translated)):
            raise ValueError("Translation added digits outside protected anchors.")
        # One substitution pass: restored source text is never interpreted again.
        restored = _TOKEN.sub(lambda match: values[match.group()], translated)
        original = _TOKEN.sub(lambda match: values[match.group()], self.original)
        if Counter(re.findall(NUMERIC_ANCHOR_PATTERN, restored)) != Counter(
            re.findall(NUMERIC_ANCHOR_PATTERN, original)
        ):
            raise ValueError("Translation changed numeric anchor boundaries.")
        return restored


def protect_translation(source: TranslationSource) -> ProtectedTranslation:
    """Mask anchors only in already-permitted source text, retaining its context."""
    anchors: list[tuple[str, str]] = []

    def replace(match: re.Match[str]) -> str:
        token = f"{_PREFIX}{source.unit_id}_{len(anchors)}]]"
        anchors.append((token, match.group()))
        return token

    masked = _SOURCE.sub(replace, source.original)
    return ProtectedTranslation(masked, tuple(anchors))
