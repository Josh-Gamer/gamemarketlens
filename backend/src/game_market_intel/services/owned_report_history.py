"""Internal owned-report use cases; no current FastAPI/FS composition."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from uuid import UUID

from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
    publication_matches,
    require_report_id,
    require_utc,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.reviewed_reading import ReviewedReading
from game_market_intel.storage.persistence_errors import (
    PersistenceError,
    PersistenceNotFoundError,
    PersistenceOperationError,
    PersistenceValidationError,
)
from game_market_intel.storage.report_history_collection_snapshot import (
    ReportQuerySnapshot,
)
from game_market_intel.storage.report_history_page import (
    OwnedReportCapacity,
    OwnedReportPage,
    ReportHistoryCursor,
)
from game_market_intel.storage.report_history_ports import (
    AuthenticatedAutomaticReportRepository,
    AutomaticReportUnitOfWorkFactory,
    ReviewedEditionReader,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportCapacityFullError,
    AutomaticReportCommitUncertainError,
    AutomaticReportIntegrityError,
    AutomaticReportPostCommitCloseError,
    AutomaticReportRegenerationUnavailableError,
    OwnedAutomaticReportDeletionResult,
    OwnedAutomaticReportDetail,
    OwnedAutomaticReportPublicationResult,
    OwnedAutomaticReportReconciliationResult,
    OwnedAutomaticReportRegenerationContext,
    OwnedAutomaticReportSummary,
)


class OwnedAutomaticReportHistoryService:
    """Return results only after explicit terminal action and clean UoW exit."""

    def __init__(
        self,
        uow_factory: AutomaticReportUnitOfWorkFactory,
        *,
        clock: Callable[[], datetime],
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    def __repr__(self) -> str:
        return "OwnedAutomaticReportHistoryService()"

    def _execute[T](
        self,
        owner_user_id: UUID,
        operation: Callable[[AuthenticatedAutomaticReportRepository], T],
        *,
        write: bool,
    ) -> T:
        if not isinstance(owner_user_id, UUID):
            raise PersistenceValidationError()
        commit_attempted = False
        commit_returned = False
        try:
            selected = self._uow_factory(owner_user_id)
            if selected.owner_user_id != owner_user_id:
                raise PersistenceValidationError()
            with selected as uow:
                try:
                    if uow is not selected or uow.owner_user_id != owner_user_id:
                        raise PersistenceValidationError()
                    result = operation(uow.automatic_reports)
                except Exception:
                    uow.rollback()
                    raise
                if write:
                    commit_attempted = True
                    uow.commit()
                    commit_returned = True
                else:
                    uow.rollback()
        except Exception as error:
            if commit_returned:
                raise AutomaticReportPostCommitCloseError() from None
            if commit_attempted:
                raise AutomaticReportCommitUncertainError() from None
            if isinstance(error, PersistenceError):
                raise error from None
            raise PersistenceOperationError() from None
        return result

    def _query[T](
        self,
        owner: UUID,
        capture: Callable[
            [AuthenticatedAutomaticReportRepository], ReportQuerySnapshot[T]
        ],
    ) -> T:
        snapshot = self._execute(owner, capture, write=False)
        if not callable(getattr(snapshot, "validate", None)):
            raise AutomaticReportIntegrityError()
        # No original validation begins until authenticated capture, rollback
        # and close have all succeeded. This snapshot grants no future IO.
        try:
            return snapshot.validate()
        except PersistenceError:
            raise
        except Exception:
            raise PersistenceOperationError() from None

    def _now(self) -> datetime:
        try:
            now = self._clock()
            require_utc(now)
            return now
        except Exception:
            raise PersistenceValidationError() from None

    def publish(
        self,
        owner_user_id: UUID,
        existing_save_request: AutomaticReportHistorySaveRequest,
    ) -> OwnedAutomaticReportPublicationResult:
        prepared = prepare_automatic_report_publication(existing_save_request)
        saved_at = self._now()
        provisional = self._execute(
            owner_user_id,
            lambda repository: repository.stage_publication(prepared, saved_at),
            write=True,
        )
        return replace(provisional, committed=True)

    def reviewed_reading(
        self, owner: UUID, report_id: str, language: ReportLanguage, original: bytes
    ) -> ReviewedReading:
        require_report_id(report_id)

        def capture(repository: AuthenticatedAutomaticReportRepository) -> bytes:
            if not isinstance(repository, ReviewedEditionReader):
                raise PersistenceNotFoundError()
            stored = repository.read_reviewed_edition(report_id, language)
            if stored is None:
                raise PersistenceNotFoundError()
            return stored

        raw = self._execute(owner, capture, write=False)
        reading = ReviewedReading.model_validate_json(raw, strict=True)
        reading.check_original(original, language, now=self._now())
        return reading

    def list(self, owner_user_id: UUID) -> tuple[OwnedAutomaticReportSummary, ...]:
        return self._query(
            owner_user_id, lambda repository: repository.list_active_snapshot()
        )

    def page(
        self, owner_user_id: UUID, after: ReportHistoryCursor | None = None
    ) -> OwnedReportPage:
        if after is not None and type(after) is not ReportHistoryCursor:
            raise PersistenceValidationError()
        page = self._query(
            owner_user_id, lambda repository: repository.page_active_snapshot(after)
        )
        if (
            type(page) is not OwnedReportPage
            or page.capacity.policy.owner_user_id != owner_user_id
        ):
            raise AutomaticReportIntegrityError()
        return page

    def capacity(self, owner_user_id: UUID) -> OwnedReportCapacity:
        capacity = self._query(
            owner_user_id, lambda repository: repository.read_capacity_snapshot()
        )
        if (
            type(capacity) is not OwnedReportCapacity
            or capacity.policy.owner_user_id != owner_user_id
        ):
            raise AutomaticReportIntegrityError()
        return capacity

    def require_capacity(self, owner_user_id: UUID) -> None:
        """Short owner-scoped read; publication independently locks and rechecks."""
        if not self.capacity(owner_user_id).can_create:
            raise AutomaticReportCapacityFullError()

    def read(self, owner_user_id: UUID, report_id: str) -> OwnedAutomaticReportDetail:
        # Reading an existing report never requires a free slot.
        require_report_id(report_id)
        snapshot = self._execute(
            owner_user_id,
            lambda repository: repository.read_active_snapshot(
                report_id, shared_read=True
            ),
            write=False,
        )
        # Authenticated byte capture and clean rollback/close precede expensive
        # canonical validation. A failed read/close never releases a snapshot.
        try:
            return snapshot.validate()
        except PersistenceError:
            raise
        except Exception:
            raise PersistenceOperationError() from None

    def delete(
        self,
        owner_user_id: UUID,
        report_id: str,
    ) -> OwnedAutomaticReportDeletionResult:
        require_report_id(report_id)
        retired_at = self._now()
        provisional = self._execute(
            owner_user_id,
            lambda repository: repository.stage_user_delete(report_id, retired_at),
            write=True,
        )
        return replace(provisional, committed=True)

    def read_regeneration_context(
        self,
        owner_user_id: UUID,
        report_id: str,
    ) -> OwnedAutomaticReportRegenerationContext:
        detail = self.read(owner_user_id, report_id)
        if detail.metadata_version != 2 or detail.regeneration_descriptor_json is None:
            raise AutomaticReportRegenerationUnavailableError()
        return OwnedAutomaticReportRegenerationContext(
            report=detail.report,
            operation=detail.report.operation,
            report_family=detail.report.report_family,
            regeneration_descriptor_json=detail.regeneration_descriptor_json,
            scope_sha256=detail.scope_sha256,
            lineage_version=detail.lineage_version,
            refinement_kind=detail.refinement_kind,
            json_sha256=detail.json_sha256,
            markdown_sha256=detail.markdown_sha256,
        )

    def reconcile_publication(
        self,
        owner_user_id: UUID,
        existing_save_request: AutomaticReportHistorySaveRequest,
    ) -> OwnedAutomaticReportReconciliationResult:
        prepared = prepare_automatic_report_publication(existing_save_request)
        detail = self._execute(
            owner_user_id,
            lambda repository: repository.read_reconciliation_state(prepared.report_id),
            write=False,
        )
        if detail is None:
            return OwnedAutomaticReportReconciliationResult("indeterminate")
        return OwnedAutomaticReportReconciliationResult(
            "present_exact"
            if publication_matches(prepared, detail)
            else "present_conflict",
        )
