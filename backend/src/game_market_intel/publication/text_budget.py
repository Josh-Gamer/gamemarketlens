"""Bound selected-language output separately from retained multilingual text."""

from __future__ import annotations

from pydantic import BaseModel

from game_market_intel.research_reports.strategy_contract import Language, Wording
from game_market_intel.research_reports.strategy_semantic_presentation import (
    ReaderWording,
)


def text_characters(value: object, language: Language | None = None) -> int:
    """Count shared text fully; select only validated multilingual wording types."""
    if language is not None and isinstance(value, (Wording, ReaderWording)):
        return len(value.read(language))
    if isinstance(value, str):
        return len(value)
    if isinstance(value, BaseModel):
        fields = (*type(value).model_fields, *type(value).model_computed_fields)
        return sum(text_characters(getattr(value, key), language) for key in fields)
    if isinstance(value, dict):
        return sum(text_characters(item, language) for item in value.values())
    if isinstance(value, (tuple, list)):
        return sum(text_characters(item, language) for item in value)
    return 0
