"""Immutable internal records for owner-bound automatic report persistence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from game_market_intel.research_reports.published_results import (
    AutomaticReportFamily,
    EligibleAutomaticReportOperation,
    RefinementKind,
)
from game_market_intel.storage.persistence_errors import PersistenceError


class AutomaticReportIntegrityError(PersistenceError):
    """Stored data failed bounded canonical/relational validation."""

    message = "Automatic report integrity validation failed."


class AutomaticReportCapacityFullError(PersistenceError):
    """A new report requires the owner to explicitly delete an active report."""

    message = (
        "Saved report capacity is full. Delete a saved report before creating one."
    )


class AutomaticReportOwnerUnavailableError(PersistenceError):
    """The trusted owner is unavailable for a report mutation."""

    message = "Automatic report owner is unavailable."


class AutomaticReportRegenerationUnavailableError(PersistenceError):
    """The stored version has no validated regeneration intent."""

    message = "Automatic report regeneration context is unavailable."


class AutomaticReportCommitUncertainError(PersistenceError):
    """Commit raised; rollback cannot prove that the commit did not happen."""

    message = "Automatic report commit outcome is uncertain."


class AutomaticReportPostCommitCloseError(PersistenceError):
    """Commit returned, but the transaction boundary did not close cleanly."""

    message = "Automatic report committed transaction did not close cleanly."


@dataclass(frozen=True, slots=True, repr=False)
class PreparedAutomaticReportPublication:
    """Deeply immutable intent; no owner, save time, root or parent snapshot."""

    report_id: str
    operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    generated_at: datetime
    refinement_kind: RefinementKind
    parent_report_id: str | None
    refinement_note: str | None
    scope_sha256: str
    projection_json: bytes
    regeneration_descriptor_json: bytes
    report_markdown_bytes: bytes
    report_json_bytes: bytes
    markdown_byte_count: int
    json_byte_count: int
    markdown_sha256: str
    json_sha256: str

    def __repr__(self) -> str:
        return "PreparedAutomaticReportPublication()"


@dataclass(frozen=True, slots=True, repr=False)
class OwnedAutomaticReportSummary:
    owner_user_id: UUID
    report_id: str
    operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    saved_at: datetime
    generated_at: datetime
    root_report_id: str
    parent_report_id: str | None
    generation_number: int
    research_object_id: str
    research_object_title: str

    def __repr__(self) -> str:
        return "OwnedAutomaticReportSummary()"


@dataclass(frozen=True, slots=True, repr=False)
class OwnedAutomaticReportDetail:
    report: OwnedAutomaticReportSummary
    metadata_version: Literal[1, 2]
    lineage_version: Literal[1, 2]
    refinement_kind: RefinementKind
    refinement_note: str | None
    scope_sha256: str
    projection_json: bytes
    parent_snapshot_json: bytes | None
    regeneration_descriptor_json: bytes | None
    report_markdown_bytes: bytes
    report_json_bytes: bytes
    markdown_sha256: str
    json_sha256: str

    def __repr__(self) -> str:
        return "OwnedAutomaticReportDetail()"


@dataclass(frozen=True, slots=True, repr=False)
class OwnedAutomaticReportPublicationResult:
    outcome: Literal["created", "replayed"]
    report: OwnedAutomaticReportSummary
    evicted_report_id: str | None
    committed: bool = False

    def __repr__(self) -> str:
        return "OwnedAutomaticReportPublicationResult()"


@dataclass(frozen=True, slots=True, repr=False)
class OwnedAutomaticReportDeletionResult:
    outcome: Literal["deleted", "no_op"]
    report_id: str
    committed: bool = False

    def __repr__(self) -> str:
        return "OwnedAutomaticReportDeletionResult()"


@dataclass(frozen=True, slots=True, repr=False)
class OwnedAutomaticReportReconciliationResult:
    """Current readback evidence only; never asserts original-call success."""

    outcome: Literal["present_exact", "present_conflict", "indeterminate"]

    def __repr__(self) -> str:
        return "OwnedAutomaticReportReconciliationResult()"


@dataclass(frozen=True, slots=True, repr=False)
class OwnedAutomaticReportRegenerationContext:
    report: OwnedAutomaticReportSummary
    operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    regeneration_descriptor_json: bytes
    scope_sha256: str
    lineage_version: Literal[1, 2] | None = None
    refinement_kind: RefinementKind | None = None
    json_sha256: str | None = None
    markdown_sha256: str | None = None

    def __repr__(self) -> str:
        return "OwnedAutomaticReportRegenerationContext()"
