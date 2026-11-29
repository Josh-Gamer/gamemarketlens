"""Narrow owner-bound report repository and authenticated UoW extension."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable
from uuid import UUID

from game_market_intel.storage.report_history_collection_snapshot import (
    ReportQuerySnapshot,
)
from game_market_intel.storage.report_history_page import (
    OwnedReportCapacity,
    OwnedReportPage,
    ReportHistoryCursor,
)
from game_market_intel.storage.report_history_records import (
    OwnedAutomaticReportDeletionResult,
    OwnedAutomaticReportDetail,
    OwnedAutomaticReportPublicationResult,
    OwnedAutomaticReportSummary,
    PreparedAutomaticReportPublication,
)
from game_market_intel.storage.report_history_snapshot import (
    AutomaticReportReadSnapshot,
)
from game_market_intel.storage.unit_of_work import (
    AuthenticatedPersistenceUnitOfWork,
)


@runtime_checkable
class ReviewedEditionReader(Protocol):
    def read_reviewed_edition(self, report_id: str, language: str) -> bytes | None: ...


class AuthenticatedAutomaticReportRepository(Protocol):
    def stage_publication(
        self,
        prepared: PreparedAutomaticReportPublication,
        saved_at: datetime,
    ) -> OwnedAutomaticReportPublicationResult: ...

    def stage_user_delete(
        self,
        report_id: str,
        retired_at: datetime,
    ) -> OwnedAutomaticReportDeletionResult: ...

    def list_active(self) -> tuple[OwnedAutomaticReportSummary, ...]: ...

    def list_active_snapshot(
        self,
    ) -> ReportQuerySnapshot[tuple[OwnedAutomaticReportSummary, ...]]: ...

    def read_capacity_snapshot(self) -> ReportQuerySnapshot[OwnedReportCapacity]: ...

    def page_active_snapshot(
        self, after: ReportHistoryCursor | None = None
    ) -> ReportQuerySnapshot[OwnedReportPage]: ...

    def read_capacity(self) -> OwnedReportCapacity: ...

    def page_active(
        self, after: ReportHistoryCursor | None = None
    ) -> OwnedReportPage: ...

    def read_active(self, report_id: str) -> OwnedAutomaticReportDetail: ...

    def read_active_snapshot(
        self, report_id: str, *, shared_read: bool = False
    ) -> AutomaticReportReadSnapshot: ...

    def read_reconciliation_state(
        self,
        report_id: str,
    ) -> OwnedAutomaticReportDetail | None: ...


class AutomaticReportPersistenceUnitOfWork(
    AuthenticatedPersistenceUnitOfWork,
    Protocol,
):
    @property
    def automatic_reports(self) -> AuthenticatedAutomaticReportRepository: ...


class AutomaticReportUnitOfWorkFactory(Protocol):
    def __call__(
        self,
        owner_user_id: UUID,
    ) -> AutomaticReportPersistenceUnitOfWork: ...
