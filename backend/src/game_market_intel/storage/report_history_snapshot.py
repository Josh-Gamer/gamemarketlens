"""Detached authorized bytes; full validation runs after the read transaction."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from game_market_intel.research_reports.report_history_validation import (
    validate_active_report,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportIntegrityError,
    OwnedAutomaticReportDetail,
)


class AutomaticReportReadSnapshot(Protocol):
    def validate(self) -> OwnedAutomaticReportDetail: ...


def _typed(value: object) -> object:
    """Compare database values exactly, including JSON bool/int/float types."""
    if type(value) is dict:
        return (dict, tuple(sorted((key, _typed(item)) for key, item in value.items())))
    if type(value) is list or type(value) is tuple:
        return (type(value), tuple(_typed(item) for item in value))
    if type(value) is datetime:
        return (datetime, value.isoformat(), value.fold)
    if type(value) in (type(None), str, bytes, bool, int, float, UUID):
        return (type(value), value)
    raise AutomaticReportIntegrityError()


class StoredAutomaticReportSnapshot:
    """Request-local data only: no Session, deferred SQL, global cache or authority."""

    __slots__ = ("_row", "_artifacts", "_owner", "_identity")

    def __init__(
        self, row: dict[str, Any], artifacts: tuple[dict[str, Any], ...], owner: UUID
    ) -> None:
        self._row, self._artifacts = deepcopy((row, artifacts))
        self._owner = owner
        self._identity = _typed((self._row, self._artifacts))

    def __repr__(self) -> str:
        return "StoredAutomaticReportSnapshot()"

    def validate(self) -> OwnedAutomaticReportDetail:
        return validate_active_report(self._row, self._artifacts, self._owner)

    def unchanged(self, other: StoredAutomaticReportSnapshot) -> bool:
        return (
            type(other) is StoredAutomaticReportSnapshot
            and self._identity == other._identity
            and self._owner == other._owner
        )
