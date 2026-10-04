"""Bounded provider-record titles; they never establish a cross-source identity."""

from __future__ import annotations

import unicodedata


def retained_title_aliases(titles: tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for raw in titles:
        if any(ord(char) < 32 for char in raw):
            continue
        title = " ".join(unicodedata.normalize("NFC", raw).split())
        if (
            not title
            or len(title) > 180
            or len(title.encode("utf-8")) > 720
            or title.casefold() in seen
        ):
            continue
        result.append(title)
        seen.add(title.casefold())
        if len(result) == 12:
            break
    return tuple(result)
