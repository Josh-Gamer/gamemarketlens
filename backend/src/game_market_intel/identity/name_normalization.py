"""Normalize search spacing without conflating English words or numeric tokens."""

from __future__ import annotations

import unicodedata

from game_market_intel.identity.models import MAX_NAME_BYTES, MAX_NAME_SCALARS


def _han(value: str) -> bool:
    return "CJK UNIFIED IDEOGRAPH" in unicodedata.name(value, "")


def discovery_search_name(value: str) -> str:
    """Use a provider query form; retain the user's original request separately."""
    normalized = unicodedata.normalize("NFKC", value)
    # Compatibility expansion must not invalidate an otherwise bounded input.
    if len(normalized) > MAX_NAME_SCALARS or len(normalized.encode()) > MAX_NAME_BYTES:
        normalized = value
    text = " ".join(normalized.split())
    result: list[str] = []
    for index, char in enumerate(text):
        if char == " " and 0 < index < len(text) - 1:
            left, right = text[index - 1], text[index + 1]
            if (_han(left) and (_han(right) or right.isdecimal())) or (
                left.isdecimal() and _han(right)
            ):
                continue
        result.append(char)
    return "".join(result)
