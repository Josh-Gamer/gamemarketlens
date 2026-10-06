"""Finite same-AppID catalog labels; never a standalone identity matcher."""

from __future__ import annotations

import unicodedata

from game_market_intel.sources.source_title_aliases import retained_title_aliases


def same_app_catalog_title(actual: str, expected: str) -> bool:
    """Require exact base words and a finite source-native marketing qualifier.

    Callers must separately prove the fresh lookup UUID, reverse Steam AppID,
    standalone game type and lookup/detail title agreement. This does not strip
    edition words from evidence or authorize a different AppID, DLC or bundle.
    """
    if not all(retained_title_aliases((title,)) for title in (actual, expected)):
        return False

    def key(title: str) -> str:
        value = unicodedata.normalize("NFC", title).casefold()
        return " ".join(
            value.replace("™", "").replace("®", "").replace(":", " ").split()
        )

    base, catalog = key(expected), key(actual)
    return bool(base) and catalog in {
        base,
        f"{base} - goty edition",
        f"{base} - game of the year edition",
    }
