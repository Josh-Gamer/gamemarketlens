"""Freeze ordinary startup inputs while retaining the existing lazy IGDB owner."""

from collections.abc import Iterable, Iterator, Mapping
from types import MappingProxyType

from game_market_intel.research_reports.controlled_modes import (
    CONTROLLED_MODES,
    require_current_research_inputs,
)

_IMAGE_KEYS = frozenset({"GMI_BFF_IGDB_CLIENT_ID", "GMI_BFF_IGDB_CLIENT_SECRET"})


class BffInputSnapshot(Mapping[str, str]):
    def __init__(
        self,
        source: Mapping[str, str],
        fields: Iterable[str],
        *,
        default_research_mode: str | None = None,
    ) -> None:
        mode = source.get("GMI_BFF_RESEARCH_MODE", default_research_mode)
        require_current_research_inputs(source, mode)
        lazy = mode in CONTROLLED_MODES
        values: dict[str, str] = {}
        deferred: set[str] = set()
        for key in fields:
            if (lazy and key in _IMAGE_KEYS) or key in {
                "GMI_BFF_GAMALYTIC_API_KEY",
                "GMI_BFF_TAVILY_API_KEY",
            }:
                if key in source:
                    deferred.add(key)
            elif key in source:
                # Preserve explicit invalid values for the strict loader. Only
                # absence may take a default (not e.g. a null signup flag).
                values[key] = source[key]
        if mode is not None:
            values["GMI_BFF_RESEARCH_MODE"] = mode
        self._values = MappingProxyType(values)
        self._deferred = frozenset(deferred)
        self._source = source

    def __getitem__(self, key: str) -> str:
        return self._source[key] if key in self._deferred else self._values[key]

    def __contains__(self, key: object) -> bool:
        return key in self._values or key in self._deferred

    def __iter__(self) -> Iterator[str]:
        return iter((*self._values, *sorted(self._deferred)))

    def __len__(self) -> int:
        return len(self._values) + len(self._deferred)

    def __repr__(self) -> str:
        return "BffInputSnapshot()"
