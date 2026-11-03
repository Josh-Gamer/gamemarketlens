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
