"""Detached authorized bytes; full validation runs after the read transaction."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from datetime import datetime
from threading import get_ident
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
        scope = _validation.get()
        reusable = scope is not None and scope.thread == get_ident()
        if reusable:
            assert scope is not None
            if (
                scope.snapshot is not None
                and scope.detail is not None
                and self.unchanged(scope.snapshot)
            ):
                return scope.detail
            # A changed or failed validation cannot leave an older witness usable.
            scope.snapshot, scope.detail = None, None
        detail = validate_active_report(self._row, self._artifacts, self._owner)
        if reusable:
            assert scope is not None
            scope.snapshot, scope.detail = self, detail
        return detail

    def unchanged(self, other: StoredAutomaticReportSnapshot) -> bool:
        """Compare all captured fields and their types, not only artifact hashes."""
        return (
            type(other) is StoredAutomaticReportSnapshot
            and self._identity == other._identity
            and self._owner == other._owner
        )


class _ValidationScope:
    def __init__(self) -> None:
        self.thread: int | None = get_ident()
        self.snapshot: StoredAutomaticReportSnapshot | None = None
        self.detail: OwnedAutomaticReportDetail | None = None


_validation: ContextVar[_ValidationScope | None] = ContextVar(
    "request_original_validation", default=None
)


@contextmanager
def validated_originals() -> Iterator[None]:
    """Reuse at most one exact original on one request worker, never authority."""
    scope = _ValidationScope()
    token = _validation.set(scope)
    try:
        yield
    finally:
        # Invalidate even a copied context before releasing this scope.
        scope.thread, scope.snapshot, scope.detail = None, None, None
        _validation.reset(token)
