"""Independent retained commercial reading with current-owner release recapture."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.commercial_read_snapshot import (
    CommercialReportPresentation,
    StoredCommercialReportSnapshot,
)
from game_market_intel.storage.postgresql.commercial_report import (
    PostgresqlCommercialReportRepository,
)
from game_market_intel.storage.report_history_ports import (
    AuthenticatedAutomaticReportRepository,
)


class CommercialReadUnitOfWork(Protocol):
    @property
    def automatic_reports(self) -> AuthenticatedAutomaticReportRepository: ...
    @property
    def commercial_reports(self) -> PostgresqlCommercialReportRepository: ...
    def __enter__(self) -> CommercialReadUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def rollback(self) -> None: ...


@dataclass(frozen=True, slots=True, repr=False)
class CommercialView:
    original: bytes
    saved: CommercialReportPresentation | None


class OwnedCommercialService:
    def __init__(
        self,
        factory: Callable[[UUID], CommercialReadUnitOfWork],
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._factory, self._clock = factory, clock

    def _capture(
        self, owner: UUID, report: str
    ) -> tuple[bytes, StoredCommercialReportSnapshot | None]:
        with self._factory(owner) as uow:
            original = uow.automatic_reports.read_active_snapshot(
                report, shared_read=True
            )
            stored = uow.commercial_reports.read_report(report)
            uow.rollback()
        canonical = original.validate().report_json_bytes
        if stored is not None and (stored.owner != owner or stored.report_id != report):
            raise ResearchCostUnavailable()
        return canonical, stored

    def read(
        self,
        owner: UUID,
        report: str,
        *,
        channel: Literal["web", "pdf"],
        check: Callable[[], None],
    ) -> CommercialView:
        check()
        canonical, stored = self._capture(owner, report)
        first = (
            None
            if stored is None
            else stored.present(
                canonical, channel=channel, now=self._clock(), check=check
            )
        )
        # Parsing and projection happen outside transactions. Before release,
        # recapture current report ownership, retained bytes and source custody;
        # do not confuse unrelated evolving fee state with altered read content.
        check()
        current, refreshed = self._capture(owner, report)
        final = (
            None
            if refreshed is None
            else refreshed.present(
                current, channel=channel, now=self._clock(), check=check
            )
        )
        if current != canonical or final != first:
            raise ResearchCostUnavailable()
        check()
        return CommercialView(current, final)
