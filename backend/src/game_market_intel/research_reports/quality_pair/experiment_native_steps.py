"""Stable source positions for a reviewed pair without fresh IGDB calls.

Slots 1 through 41 remain exclusive to the original protocol. Reusing one
of them would confuse old unknown-work and projection evidence with a new
request. A direct ITAD mapping omits only lookup, in a distinct turn.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

type Route = tuple[Annotated[int, Field(strict=True)], ...]
ROOT = (42, 43, 44, 45, 46)
LOOKUP = (47, 48, 49)
MAPPED = (50, 51)
HISTORY = 52
WIDTH = len(ROOT)
REFERENCES = 3
LAST = HISTORY + WIDTH * REFERENCES


def route(*, completed: bool, mapped: bool, references: int) -> Route:
    if (
        type(references) is not int
        or not 1 <= references <= REFERENCES
        or type(completed) is not bool
        or type(mapped) is not bool
        or (completed and mapped)
    ):
        raise ValueError("Invalid native source request.")
    root = () if completed else ROOT + (MAPPED if mapped else LOOKUP)
    return (*root, *range(HISTORY, HISTORY + 1 + references * WIDTH))


def alternatives(completed: bool, maximum: int) -> tuple[Route, ...]:
    return tuple(
        route(completed=completed, mapped=mapped, references=count)
        for count in range(1, min(maximum, REFERENCES) + 1)
        for mapped in ((False,) if completed else (False, True))
    )
