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
_MONEY = rf"(?:{_CURRENCY}{_SPACE}{_AMOUNT}|{_AMOUNT}{_SPACE}{_CURRENCY})"
# Whole URLs precede currency amounts and numbers. Literal marker prefixes are
# escaped too, so source text resembling transport syntax round-trips once.
_SOURCE = re.compile(
    f"{SOURCE_LINK_PATTERN}|{_MONEY}|{NUMERIC_ANCHOR_PATTERN}|{re.escape(_PREFIX)}"
)


@dataclass(frozen=True, slots=True)
class ProtectedTranslation:
    original: str
    anchors: tuple[tuple[str, str], ...]

    def restore(self, translated: str) -> str:
        """Require each exact token once before restoring its saved source value."""
        values = dict(self.anchors)
        if Counter(_TOKEN.findall(translated)) != Counter(values.keys()) or (
            _PREFIX in _TOKEN.sub("", translated)
        ):
            raise ValueError("Translation changed protected source anchors.")
        # One substitution pass: restored source text is never interpreted again.
        return _TOKEN.sub(lambda match: values[match.group()], translated)


def protect_translation(source: TranslationSource) -> ProtectedTranslation:
    """Mask anchors only in already-permitted source text, retaining its context."""
    anchors: list[tuple[str, str]] = []

    def replace(match: re.Match[str]) -> str:
        token = f"{_PREFIX}{source.unit_id}_{len(anchors)}]]"
        anchors.append((token, match.group()))
        return token

    masked = _SOURCE.sub(replace, source.original)
    return ProtectedTranslation(masked, tuple(anchors))
