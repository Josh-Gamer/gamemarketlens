"""Measure structural decisions in the two frozen ballot regex grammars."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Pattern:
    branches: int
    depth: int
    bits: int


# The rationale is one character-class test. Its text is not a selection.
_REASON = r"[^\s\u001c-\u001f]"
_LITERAL = re.compile(r"[A-Za-z0-9_;:,/-]+")
_REPEAT = re.compile(r"\{([0-8])(?:,([0-8]))?\}")


def measure(pattern: str) -> Pattern:
    """Count arms and choice depth, bounding structural paths by 2**bits.

    Concatenation multiplies path counts, alternation adds them. A bounded
    variable repeat chooses a length then makes that many bit choices.
    Count arms in the written expression once, including implicit skips.
    Distinct paths may overlap or be excluded by separate business rules.
    Never compile a supplied expression or enumerate its matching strings.
    """
    if pattern == _REASON:
        return Pattern(0, 0, 0)
    text = pattern.removeprefix("^").removesuffix("$")
    cursor = branches = 0

    def expression(level: int) -> tuple[int, int]:
        nonlocal cursor, branches
        if level > 32:
            raise ValueError("Unexpected pattern depth.")
        choices = paths = 1
        total = depth = 0
        while cursor < len(text) and text[cursor] != ")":
            if text[cursor] == "|":
                choices += 1
                total += paths
                paths = 1
                cursor += 1
                continue
            if text.startswith("(?:", cursor):
                cursor += 3
                count, nested = expression(level + 1)
                if not text.startswith(")", cursor):
                    raise ValueError("Incomplete pattern group.")
                cursor += 1
                if text.startswith("?", cursor):
                    cursor += 1
                    branches += 2
                    nested += 1
                    count += 1
            elif text.startswith("[01]", cursor):
                cursor += 4
                low = high = 1
                repeat = _REPEAT.match(text, cursor)
                if repeat:
                    low = int(repeat[1])
                    high = int(repeat[2]) if repeat[2] else low
                    if high < low or not high:
                        raise ValueError("Unexpected bit range.")
                    cursor = repeat.end()
                count = (1 << (high + 1)) - (1 << low)
                nested = 1 + int(low != high)
                branches += 2 + (high - low + 1 if low != high else 0)
            else:
                literal = _LITERAL.match(text, cursor)
                if not literal:
                    raise ValueError("Unknown ballot pattern.")
                cursor = literal.end()
                if text[cursor - 1] == "0":
                    repeat = _REPEAT.match(text, cursor)
                    if repeat and not repeat[2] and int(repeat[1]):
                        cursor = repeat.end()
                continue
            depth = max(depth, nested)
            paths *= count
        if choices > 1:
            branches += choices
            depth += 1
        return total + paths, depth

    bound, depth = expression(0)
    if cursor != len(text):
        raise ValueError("Unexpected trailing group.")
    return Pattern(branches, depth, (bound - 1).bit_length())
