"""Unverified event wording, checked against the event's exact dated evidence.

Historical strategic Wording stays unchanged. A proposed event is not releasable
until source/subject/permission checks and independent semantic review complete.
"""

from __future__ import annotations

import re
from typing import Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.strategy_contract import Text, Wording

_ISO_DATE = re.compile(r"(?<![0-9-])[0-9]{4}-[0-9]{2}-[0-9]{2}(?![0-9-])")

_HALF_OFF = re.compile(r"(?<![\w.,+\-–−/<>=])50\s*[%％][ -]?(?:off|discount)\b", re.I)
_QUALIFIED = re.compile(
    r"\b(?:up to|over|under|at least|at most|more than|less than|not|about)\s*$", re.I
)
_HALF_PRICE = re.compile(
    r"(?<!最高)(?<!最多)(?<!至少)(?<!不到)(?<!低至)(?<!不是)"
    r"(?<![零一二三四五六七八九十百点點\d.约約近超非不])"
    r"(?:五折|半价|半價)(?!起|以上|以下)"
)
_DIGITAL_DISCOUNT = re.compile(r"(?<![\d.,])50\s*[%％]\s*(?:的)?折扣")


def _explicit_half_off(text: str) -> bool:
    matches = list(_HALF_OFF.finditer(text))
    return len(matches) == 1 and not _QUALIFIED.search(text[: matches[0].start()])


def _discount_anchor(text: str) -> str:
    # Normalize only the comparison copy. Preserve the other numbers in order.
    aliases = sum(text.count(term) for term in ("五折", "半价", "半價"))
    digital = len(_DIGITAL_DISCOUNT.findall(text))
    if aliases + digital == 1 and (digital or _HALF_PRICE.search(text)):
        return _HALF_PRICE.sub(" 50% ", text)
    raise ValueError("Event review changed the quoted half-price discount.")


class EventWording(Wording):
    """Parse bounded text first; isolate unusable numeric wording per event."""

    en: Text = Field(description="English event wording; preserve source quantities.")
    zh_cn: Text = Field(
        description=(
            "Simplified Chinese with the same quantities, units, subject and date "
            "meaning. Use identical ISO dates; natural date placement is allowed."
        )
    )
    zh_tw: Text = Field(
        description=(
            "Traditional Chinese with the same quantities, units, subject and date "
            "meaning. Use identical ISO dates; natural date placement is allowed."
        )
    )

    @model_validator(mode="before")
    @classmethod
    def existing_wording(cls, value: object) -> object:
        return value.model_dump() if isinstance(value, Wording) else value

    @model_validator(mode="after")
    def numeric_anchors(self) -> Self:
        # Raw model text is not a publication. The owning event supplies the
        # validated date kind, source quote and exact subject before acceptance.
        return self

    def mentions_half_price(self) -> bool:
        return bool(
            _HALF_OFF.search(self.en)
            and (_HALF_PRICE.search(self.zh_cn) or _HALF_PRICE.search(self.zh_tw))
        )

    def require_review_numbers(
        self, calendar_tokens: tuple[str, ...], quotes: tuple[str, ...]
    ) -> None:
        """Only a quoted discount licenses the Chinese half-price equivalence."""
        if not self.mentions_half_price():
            self.require_bound_numbers(calendar_tokens)
            return
        if not _explicit_half_off(self.en) or not any(map(_explicit_half_off, quotes)):
            raise ValueError("Review lacks a matching half-price discount.")
        comparison = self.model_copy(
            update={
                "zh_cn": _discount_anchor(self.zh_cn),
                "zh_tw": _discount_anchor(self.zh_tw),
            }
        )
        comparison.require_bound_numbers(calendar_tokens)

    def require_bound_numbers(self, calendar_tokens: tuple[str, ...]) -> None:
        values = self.model_dump()
        try:
            Wording.model_validate(values)
        except ValueError:
            pass
        else:
            return
        # One explicitly bound full date can move as an indivisible semantic
        # value. Several date kinds are ambiguous; never sort their numbers or
        # silently exchange occurrence, plan and update. Other quantities retain
        # the existing guard, with semantic meaning checked by the reviewer.
        if len(calendar_tokens) != 1:
            raise ValueError("Event wording has no unambiguous bound date.")
        stripped = {}
        for language, text in values.items():
            matches = list(_ISO_DATE.finditer(text))
            if len(matches) != 1 or matches[0][0] != calendar_tokens[0]:
                raise ValueError("Event wording changed its bound date.")
            match = matches[0]
            stripped[language] = text[: match.start()] + text[match.end() :]
        Wording.model_validate(stripped)
