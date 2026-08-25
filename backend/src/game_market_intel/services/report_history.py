"""Backend service boundary for immutable automatic-report history."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from pydantic import ConfigDict, Field, ValidationError

from game_market_intel.models import ContractModel
from game_market_intel.research_reports.models import ReportId, ResearchObjectId
from game_market_intel.research_reports.published_results import (
    AutomaticReportFamily,
    AutomaticReportHistorySaveRequest,
    EligibleAutomaticReportOperation,
    PublishedAutomaticReportValidationError,
    normalize_published_automatic_report,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
)
from game_market_intel.storage.errors import (
    AutomaticReportHistoryRegenerationUnavailableError,
    AutomaticReportHistoryValidationError,
)
from game_market_intel.storage.report_history_local_json import (
    AutomaticReportHistoryStorage,
    StoredAutomaticReportSummary,
)
from game_market_intel.storage.report_history_models import (
    AutomaticReportHistoryManifest,
    AutomaticReportHistoryResultMetadataRecord,
    AutomaticReportHistoryResultMetadataV2,
)


class _ServiceModel(ContractModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, str_strip_whitespace=False
    )


class AutomaticReportHistorySummary(_ServiceModel):
    report_id: ReportId
    operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    saved_at: datetime
    generated_at: datetime
    root_report_id: ReportId
    parent_report_id: ReportId | None
    generation_number: int = Field(ge=0, le=1_000_000)
    research_object_id: ResearchObjectId
    research_object_title: str = Field(min_length=1, max_length=200)


class AutomaticReportHistorySaveResult(_ServiceModel):
    created: bool
    idempotent_replay: bool
    committed: bool
    cleanup_pending: bool
    report: AutomaticReportHistorySummary
    evicted_report_id: ReportId | None


class AutomaticReportHistoryListResult(_ServiceModel):
    reports: tuple[AutomaticReportHistorySummary, ...] = Field(max_length=5)
    cleanup_pending: bool


class AutomaticReportHistoryDetail(_ServiceModel):
    report: AutomaticReportHistorySummary
    report_markdown_bytes: bytes = Field(min_length=1, max_length=1_048_576)
    report_json_bytes: bytes = Field(min_length=1, max_length=1_048_576)
    result_metadata: AutomaticReportHistoryResultMetadataRecord
    manifest: AutomaticReportHistoryManifest
    cleanup_pending: bool

    @property
    def report_markdown(self) -> str:
        return self.report_markdown_bytes.decode("utf-8", "strict")

    @property
    def report_json(self) -> str:
        return self.report_json_bytes.decode("utf-8", "strict")


class AutomaticReportRegenerationContext(_ServiceModel):
    report: AutomaticReportHistorySummary
    operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    regeneration_descriptor: AutomaticReportRegenerationDescriptor
    scope_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class AutomaticReportHistoryDeleteResult(_ServiceModel):
    committed: bool
    cleanup_pending: bool
    deleted_report_id: ReportId


class AutomaticReportHistoryReconciliationResult(_ServiceModel):
    recovered_precommit_count: int = Field(ge=0)
    completed_postcommit_count: int = Field(ge=0)
    cleanup_pending: bool


class AutomaticReportHistoryService:
    """Normalize successful public results and delegate immutable local storage."""

    def __init__(
        self,
        storage_root: Path,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._storage = AutomaticReportHistoryStorage(storage_root, clock=clock)

    def save(
        self, request: AutomaticReportHistorySaveRequest
    ) -> AutomaticReportHistorySaveResult:
        try:
            candidate = normalize_published_automatic_report(request)
        except (PublishedAutomaticReportValidationError, ValidationError) as exc:
            raise AutomaticReportHistoryValidationError(
                "The successful automatic report is not eligible for history."
            ) from exc
        result = self._storage.save(candidate)
        return AutomaticReportHistorySaveResult(
            created=result.created,
            idempotent_replay=result.idempotent_replay,
            committed=result.committed,
            cleanup_pending=result.cleanup_pending,
            report=_summary(result.record),
            evicted_report_id=result.evicted_report_id,
        )

    def list(self) -> AutomaticReportHistoryListResult:
        result = self._storage.list()
        return AutomaticReportHistoryListResult(
            reports=tuple(_summary(record) for record in result.records),
            cleanup_pending=result.cleanup_pending,
        )

    def read(self, report_id: str) -> AutomaticReportHistoryDetail:
        detail = self._storage.read(report_id)
        return AutomaticReportHistoryDetail(
            report=_summary(
                StoredAutomaticReportSummary(
                    detail.entry,
                    detail.bundle.metadata,
                )
            ),
            report_markdown_bytes=detail.bundle.report_markdown_bytes,
            report_json_bytes=detail.bundle.report_json_bytes,
            result_metadata=detail.bundle.metadata,
            manifest=detail.bundle.manifest,
            cleanup_pending=detail.cleanup_pending,
        )

    def read_regeneration_descriptor(
        self, report_id: str
    ) -> AutomaticReportRegenerationDescriptor:
        return self._storage.read_regeneration_descriptor(report_id)

    def read_regeneration_context(
        self, report_id: str
    ) -> AutomaticReportRegenerationContext:
        detail = self.read(report_id)
        metadata = detail.result_metadata
        if detail.cleanup_pending or not isinstance(
            metadata, AutomaticReportHistoryResultMetadataV2
        ):
            raise AutomaticReportHistoryRegenerationUnavailableError(
                "Same-scope regeneration is unavailable for this history record."
            )
        return AutomaticReportRegenerationContext(
            report=detail.report,
            operation=metadata.operation,
            report_family=metadata.report_family,
            regeneration_descriptor=metadata.regeneration_descriptor,
            scope_sha256=metadata.lineage.scope_sha256,
        )

    def delete(self, report_id: str) -> AutomaticReportHistoryDeleteResult:
        result = self._storage.delete(report_id)
        return AutomaticReportHistoryDeleteResult(
            committed=result.committed,
            cleanup_pending=result.cleanup_pending,
            deleted_report_id=result.deleted_report_id,
        )

    def reconcile(self) -> AutomaticReportHistoryReconciliationResult:
        result = self._storage.reconcile()
        return AutomaticReportHistoryReconciliationResult(
            recovered_precommit_count=result.recovered_precommit_count,
            completed_postcommit_count=result.completed_postcommit_count,
            cleanup_pending=result.cleanup_pending,
        )


def _summary(record: StoredAutomaticReportSummary) -> AutomaticReportHistorySummary:
    metadata = record.metadata
    return AutomaticReportHistorySummary(
        report_id=metadata.report_id,
        operation=metadata.operation,
        report_family=metadata.report_family,
        saved_at=metadata.saved_at,
        generated_at=metadata.generated_at,
        root_report_id=metadata.lineage.root_report_id,
        parent_report_id=metadata.lineage.parent_report_id,
        generation_number=metadata.lineage.generation_number,
        research_object_id=metadata.research_object.research_object_id,
        research_object_title=metadata.research_object.title,
    )
