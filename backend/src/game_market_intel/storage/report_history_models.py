"""Strict storage-internal contracts for immutable automatic-report history."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, model_validator

from game_market_intel.models import ContractModel
from game_market_intel.research_reports.models import ReportId
from game_market_intel.research_reports.published_results import (
    AutomaticReportFamily,
    AutomaticReportProviderSummary,
    AutomaticReportResearchObjectSummary,
    AutomaticReportSafeOperationMetadata,
    AutomaticReportSectionStatusSummary,
    AutomaticReportSourceSummary,
    EligibleAutomaticReportOperation,
    RefinementKind,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
    regeneration_scope_sha256,
)

CURRENT_REPORT_HISTORY_INDEX_VERSION: Literal[1] = 1
CURRENT_REPORT_HISTORY_MANIFEST_VERSION: Literal[1] = 1
REPORT_HISTORY_METADATA_V1: Literal[1] = 1
CURRENT_REPORT_HISTORY_METADATA_VERSION: Literal[2] = 2
CURRENT_REPORT_HISTORY_TRANSACTION_VERSION: Literal[1] = 1
REPORT_HISTORY_LINEAGE_V1: Literal[1] = 1
CURRENT_REPORT_HISTORY_LINEAGE_VERSION: Literal[2] = 2
REPORT_HISTORY_RETENTION_LIMIT: Literal[5] = 5

Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
TransactionId = Annotated[str, Field(pattern=r"^txn-[0-9a-f]{32}$")]
RelativeHistoryPath = Annotated[
    str,
    Field(min_length=1, max_length=300, pattern=r"^[A-Za-z0-9._/-]+$"),
]


class _HistoryModel(ContractModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, str_strip_whitespace=False
    )


def _require_utc(value: datetime, field_name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")
    if value.utcoffset() != UTC.utcoffset(value):
        raise ValueError(f"{field_name} must use UTC")


class AutomaticReportHistoryParentSnapshot(_HistoryModel):
    report_id: ReportId
    root_report_id: ReportId
    generation_number: int = Field(ge=0, le=1_000_000)
    operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    saved_at: datetime
    generated_at: datetime
    research_object_id: str = Field(pattern=r"^game-[0-9a-f]{12}$")
    research_object_title: str = Field(min_length=1, max_length=200)
    scope_sha256: Sha256

    @model_validator(mode="after")
    def validate_timestamps(self) -> AutomaticReportHistoryParentSnapshot:
        _require_utc(self.saved_at, "saved_at")
        _require_utc(self.generated_at, "generated_at")
        return self


class _AutomaticReportHistoryLineageBase(_HistoryModel):
    parent_report_id: ReportId | None
    root_report_id: ReportId
    generation_number: int = Field(ge=0, le=1_000_000)
    refinement_kind: RefinementKind
    refinement_note: str | None = Field(default=None, min_length=1, max_length=500)
    parent_snapshot: AutomaticReportHistoryParentSnapshot | None
    scope_sha256: Sha256

    @model_validator(mode="after")
    def validate_shape(self) -> _AutomaticReportHistoryLineageBase:
        if self.refinement_kind == "initial":
            if (
                self.parent_report_id is not None
                or self.parent_snapshot is not None
                or self.generation_number != 0
            ):
                raise ValueError("initial lineage cannot contain parent state")
        else:
            if self.parent_report_id is None or self.parent_snapshot is None:
                raise ValueError("rerun lineage requires a parent snapshot")
            if self.parent_report_id != self.parent_snapshot.report_id:
                raise ValueError("parent snapshot report ID is inconsistent")
            if self.root_report_id != self.parent_snapshot.root_report_id:
                raise ValueError("parent snapshot root is inconsistent")
            if self.generation_number != self.parent_snapshot.generation_number + 1:
                raise ValueError("rerun generation is not parent generation plus one")
            if self.scope_sha256 != self.parent_snapshot.scope_sha256:
                raise ValueError("rerun scope does not match the parent")
        return self


class AutomaticReportHistoryLineageV1(_AutomaticReportHistoryLineageBase):
    lineage_version: Literal[1] = REPORT_HISTORY_LINEAGE_V1


class AutomaticReportHistoryLineageV2(_AutomaticReportHistoryLineageBase):
    lineage_version: Literal[2] = CURRENT_REPORT_HISTORY_LINEAGE_VERSION


type AutomaticReportHistoryLineageRecord = Annotated[
    AutomaticReportHistoryLineageV1 | AutomaticReportHistoryLineageV2,
    Field(discriminator="lineage_version"),
]

# Compatibility name for checked-in v1 fixtures and callers that intentionally
# construct an old bundle. Production saves use the explicit v2 class.
AutomaticReportHistoryLineage = AutomaticReportHistoryLineageV1


class AutomaticReportHistoryRetentionMetadata(_HistoryModel):
    policy: Literal["global_latest_five"] = "global_latest_five"
    retention_limit: Literal[5] = REPORT_HISTORY_RETENTION_LIMIT
    automatic_ttl: Literal[False] = False
    application_layer_encryption: Literal[False] = False
    secure_erase_guaranteed: Literal[False] = False
    deletion_mode: Literal["best_effort_filesystem_delete"] = (
        "best_effort_filesystem_delete"
    )


class _AutomaticReportHistoryResultMetadataBase(_HistoryModel):
    report_id: ReportId
    operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    saved_at: datetime
    generated_at: datetime
    public_schema_version: Literal["automatic_research_report_v1"]
    report_contract_version: Literal["general_game_report_v1"]
    outer_schema_version: Literal["selected_igdb_wikidata_research_report_v1"] | None
    research_object: AutomaticReportResearchObjectSummary
    sources: tuple[AutomaticReportSourceSummary, ...] = Field(
        min_length=1, max_length=12
    )
    section_statuses: AutomaticReportSectionStatusSummary
    provider: AutomaticReportProviderSummary
    operation_metadata: AutomaticReportSafeOperationMetadata
    retention: AutomaticReportHistoryRetentionMetadata

    def _validate_common_relationships(
        self, lineage: AutomaticReportHistoryLineageRecord
    ) -> None:
        _require_utc(self.saved_at, "saved_at")
        _require_utc(self.generated_at, "generated_at")
        if self.operation_metadata.report_family != self.report_family:
            raise ValueError("operation metadata report family is inconsistent")
        if (
            lineage.refinement_kind == "initial"
            and lineage.root_report_id != self.report_id
        ):
            raise ValueError("initial lineage root must equal the report ID")
        if self.report_id == lineage.parent_report_id:
            raise ValueError("a report cannot be its own direct parent")


class AutomaticReportHistoryResultMetadataV1(_AutomaticReportHistoryResultMetadataBase):
    metadata_version: Literal[1] = REPORT_HISTORY_METADATA_V1
    lineage: AutomaticReportHistoryLineageV1

    @model_validator(mode="after")
    def validate_relationships(self) -> AutomaticReportHistoryResultMetadataV1:
        self._validate_common_relationships(self.lineage)
        return self


class AutomaticReportHistoryResultMetadataV2(_AutomaticReportHistoryResultMetadataBase):
    metadata_version: Literal[2] = CURRENT_REPORT_HISTORY_METADATA_VERSION
    regeneration_descriptor: AutomaticReportRegenerationDescriptor
    lineage: AutomaticReportHistoryLineageV2

    @model_validator(mode="after")
    def validate_relationships(self) -> AutomaticReportHistoryResultMetadataV2:
        self._validate_common_relationships(self.lineage)
        if (
            self.regeneration_descriptor.operation != self.operation
            or self.regeneration_descriptor.report_family != self.report_family
        ):
            raise ValueError("regeneration descriptor report identity is inconsistent")
        if (
            regeneration_scope_sha256(self.regeneration_descriptor)
            != self.lineage.scope_sha256
        ):
            raise ValueError("regeneration descriptor scope digest is inconsistent")
        return self


type AutomaticReportHistoryResultMetadataRecord = Annotated[
    AutomaticReportHistoryResultMetadataV1 | AutomaticReportHistoryResultMetadataV2,
    Field(discriminator="metadata_version"),
]

# Compatibility name for explicit v1 fixture construction.
AutomaticReportHistoryResultMetadata = AutomaticReportHistoryResultMetadataV1


class AutomaticReportHistoryArtifactDescriptor(_HistoryModel):
    filename: Literal["result-metadata.json", "report.md", "report.json"]
    media_type: Literal["application/json", "text/markdown; charset=utf-8"]
    sha256: Sha256
    byte_count: int = Field(ge=1, le=1_048_576)


class AutomaticReportHistoryManifest(_HistoryModel):
    manifest_version: Literal[1] = CURRENT_REPORT_HISTORY_MANIFEST_VERSION
    report_id: ReportId
    operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    saved_at: datetime
    generated_at: datetime
    root_report_id: ReportId
    parent_report_id: ReportId | None
    generation_number: int = Field(ge=0, le=1_000_000)
    artifacts: tuple[
        AutomaticReportHistoryArtifactDescriptor,
        AutomaticReportHistoryArtifactDescriptor,
        AutomaticReportHistoryArtifactDescriptor,
    ]
    bundle_content_sha256: Sha256

    @model_validator(mode="after")
    def validate_manifest(self) -> AutomaticReportHistoryManifest:
        _require_utc(self.saved_at, "saved_at")
        _require_utc(self.generated_at, "generated_at")
        if tuple(item.filename for item in self.artifacts) != (
            "result-metadata.json",
            "report.md",
            "report.json",
        ):
            raise ValueError("manifest artifact order is invalid")
        expected_media = (
            "application/json",
            "text/markdown; charset=utf-8",
            "application/json",
        )
        if tuple(item.media_type for item in self.artifacts) != expected_media:
            raise ValueError("manifest media types are invalid")
        return self


class AutomaticReportHistoryIndexEntry(_HistoryModel):
    report_id: ReportId
    operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    saved_at: datetime
    generated_at: datetime
    manifest_sha256: Sha256
    manifest_byte_count: int = Field(ge=1, le=65_536)
    root_report_id: ReportId
    parent_report_id: ReportId | None
    generation_number: int = Field(ge=0, le=1_000_000)

    @model_validator(mode="after")
    def validate_timestamps(self) -> AutomaticReportHistoryIndexEntry:
        _require_utc(self.saved_at, "saved_at")
        _require_utc(self.generated_at, "generated_at")
        return self


class AutomaticReportHistoryIndex(_HistoryModel):
    index_version: Literal[1] = CURRENT_REPORT_HISTORY_INDEX_VERSION
    retention_limit: Literal[5] = REPORT_HISTORY_RETENTION_LIMIT
    active_records: tuple[AutomaticReportHistoryIndexEntry, ...] = Field(
        default=(), max_length=5
    )

    @model_validator(mode="after")
    def validate_records(self) -> AutomaticReportHistoryIndex:
        ids = tuple(item.report_id for item in self.active_records)
        if len(ids) != len(set(ids)):
            raise ValueError("active report IDs must be unique")
        report_id_ordered = sorted(self.active_records, key=lambda item: item.report_id)
        expected = tuple(
            sorted(
                report_id_ordered,
                key=lambda item: item.saved_at,
                reverse=True,
            )
        )
        if self.active_records != expected:
            raise ValueError("active records are not in canonical order")
        return self


class AutomaticReportHistoryTransactionManifest(_HistoryModel):
    transaction_version: Literal[1] = CURRENT_REPORT_HISTORY_TRANSACTION_VERSION
    transaction_id: TransactionId
    kind: Literal["save", "delete"]
    pre_index_sha256: Sha256 | None
    candidate_index_sha256: Sha256
    target_report_id: ReportId
    new_bundle_manifest_sha256: Sha256 | None
    evicted_or_deleted_report_id: ReportId | None
    evicted_or_deleted_manifest_sha256: Sha256 | None
    candidate_index_relative_path: RelativeHistoryPath
    index_temp_relative_path: RelativeHistoryPath
    staging_bundle_relative_path: RelativeHistoryPath | None
    new_bundle_relative_path: RelativeHistoryPath | None
    cleanup_relative_path: RelativeHistoryPath | None
    tombstone_relative_path: RelativeHistoryPath | None

    @model_validator(mode="after")
    def validate_transaction(self) -> AutomaticReportHistoryTransactionManifest:
        relative_paths = (
            self.candidate_index_relative_path,
            self.index_temp_relative_path,
            self.staging_bundle_relative_path,
            self.new_bundle_relative_path,
            self.cleanup_relative_path,
            self.tombstone_relative_path,
        )
        if any(
            value is not None
            and (
                "\\" in value
                or ":" in value
                or value.startswith("/")
                or any(part in {"", ".", ".."} for part in value.split("/"))
            )
            for value in relative_paths
        ):
            raise ValueError("transaction paths must be safe relative paths")
        cleanup_pair = (
            self.evicted_or_deleted_report_id,
            self.evicted_or_deleted_manifest_sha256,
        )
        if (cleanup_pair[0] is None) != (cleanup_pair[1] is None):
            raise ValueError("cleanup identity is incomplete")
        if self.kind == "save":
            if (
                self.new_bundle_manifest_sha256 is None
                or self.staging_bundle_relative_path is None
                or self.new_bundle_relative_path is None
            ):
                raise ValueError("save transaction bundle identity is incomplete")
        elif any(
            value is not None
            for value in (
                self.new_bundle_manifest_sha256,
                self.staging_bundle_relative_path,
                self.new_bundle_relative_path,
            )
        ):
            raise ValueError("delete transaction cannot contain a new bundle")
        if cleanup_pair[0] is None:
            if self.cleanup_relative_path is not None or self.tombstone_relative_path:
                raise ValueError("transaction has paths without a cleanup target")
        elif self.cleanup_relative_path is None or self.tombstone_relative_path is None:
            raise ValueError("cleanup target paths are incomplete")
        return self
