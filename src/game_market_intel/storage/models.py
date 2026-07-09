"""Storage-internal records for local filesystem JSON persistence."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from game_market_intel.models import ProviderMode, ProviderName

CURRENT_MANIFEST_VERSION: Literal[1] = 1
CURRENT_RUN_VERSION: Literal[1] = 1
DEFAULT_PUBLIC_JSON_SCHEMA_VERSION = "3c.3"

StorageId = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")]


class StorageModel(BaseModel):
    """Strict base for storage-internal JSON records."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


def _require_timezone(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamp must include timezone information")
    return value


def _normalize_storage_reference(value: str) -> str:
    normalized = value.strip().replace("\\", "/")
    if not normalized:
        raise ValueError("storage reference is required")
    if normalized.startswith(("/", "~")):
        raise ValueError("storage reference must be relative to storage root")
    if len(normalized) >= 2 and normalized[1] == ":":
        raise ValueError("storage reference must not include a drive prefix")
    parts = normalized.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError("storage reference contains an unsafe path segment")
    return normalized


class ProjectContext(StorageModel):
    target_market: str = Field(min_length=1)
    platforms: tuple[str, ...] = Field(min_length=1)
    genre: str = Field(min_length=1)
    audience: str = Field(min_length=1)
    business_question: str = Field(min_length=1)


class InputReference(StorageModel):
    reference_id: StorageId
    kind: Literal["competitor_csv", "feedback_txt", "feedback_csv"]
    display_label: str = Field(min_length=1)
    storage_internal_reference: str = Field(min_length=1)
    last_known_safe_metadata: dict[str, str] = Field(default_factory=dict)

    @field_validator("storage_internal_reference")
    @classmethod
    def _validate_storage_internal_reference(cls, value: str) -> str:
        return _normalize_storage_reference(value)


class SafeAnalysisTrace(StorageModel):
    generated_at: datetime
    provider: ProviderName
    model: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    feedback_analyzer_version: str = Field(min_length=1)
    opportunity_risk_analyzer_version: str = Field(min_length=1)
    recommendation_candidate_analyzer_version: str = Field(min_length=1)
    executive_snapshot_analyzer_version: str = Field(min_length=1)

    @field_validator("generated_at")
    @classmethod
    def _validate_generated_at(cls, value: datetime) -> datetime:
        return _require_timezone(value)


class SourceLabelCoverage(StorageModel):
    present_count: int = Field(ge=0)
    total_count: int = Field(ge=0)

    @model_validator(mode="after")
    def _validate_present_count(self) -> Self:
        if self.present_count > self.total_count:
            raise ValueError("present_count must not exceed total_count")
        return self


def _validate_safe_metadata_labels(values: tuple[str, ...]) -> tuple[str, ...]:
    for value in values:
        if not value:
            raise ValueError("metadata labels must be non-empty")
        if any(marker in value for marker in ("/", "\\", "://")):
            raise ValueError("metadata labels must not include paths or URLs")
        if len(value) >= 2 and value[1] == ":":
            raise ValueError("metadata labels must not include drive prefixes")
    return values


class CustomInputReviewMetadata(StorageModel):
    """Display-safe custom input review facts stored with completed run metadata."""

    competitor_input_kind: Literal["CSV"]
    feedback_input_kind: Literal["TXT", "CSV"]
    competitor_record_count: int = Field(ge=0)
    feedback_record_count: int = Field(ge=0)
    required_competitor_columns_present: tuple[str, ...] = ()
    required_competitor_columns_missing: tuple[str, ...] = ()
    competitor_source_type_status: Literal[
        "values_present",
        "column_recognized_no_values",
        "not_supplied",
    ]
    competitor_source_label_coverage: SourceLabelCoverage
    feedback_source_metadata_columns_present: tuple[str, ...] = ()
    feedback_source_metadata_status: Literal[
        "values_present",
        "columns_recognized_no_values",
        "not_supplied",
        "not_applicable_for_txt",
    ]
    feedback_source_label_coverage: SourceLabelCoverage
    supplied_project_context_fields: tuple[str, ...] = ()
    missing_project_context_fields: tuple[str, ...] = ()

    @field_validator(
        "required_competitor_columns_present",
        "required_competitor_columns_missing",
        "feedback_source_metadata_columns_present",
        "supplied_project_context_fields",
        "missing_project_context_fields",
        mode="before",
    )
    @classmethod
    def _reject_byte_labels(cls, values: object) -> object:
        if isinstance(values, bytes | bytearray | memoryview):
            raise ValueError("metadata labels must not contain raw bytes")
        if isinstance(values, list | tuple | set) and any(
            isinstance(value, bytes | bytearray | memoryview) for value in values
        ):
            raise ValueError("metadata labels must not contain raw bytes")
        return values

    @field_validator(
        "required_competitor_columns_present",
        "required_competitor_columns_missing",
        "feedback_source_metadata_columns_present",
        "supplied_project_context_fields",
        "missing_project_context_fields",
    )
    @classmethod
    def _validate_safe_labels(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _validate_safe_metadata_labels(values)


class RunRecord(StorageModel):
    run_version: Literal[1] = CURRENT_RUN_VERSION
    run_id: StorageId
    project_id: StorageId
    created_at: datetime
    input_reference_ids: tuple[StorageId, ...] = Field(min_length=1)
    provider_mode: ProviderMode
    public_json_schema_version: str = Field(
        default=DEFAULT_PUBLIC_JSON_SCHEMA_VERSION,
        min_length=1,
    )
    safe_analysis_trace: SafeAnalysisTrace
    input_review_metadata: CustomInputReviewMetadata | None = None

    @field_validator("created_at")
    @classmethod
    def _validate_created_at(cls, value: datetime) -> datetime:
        return _require_timezone(value)

    @model_validator(mode="after")
    def _validate_unique_input_references(self) -> Self:
        if len(set(self.input_reference_ids)) != len(self.input_reference_ids):
            raise ValueError("input_reference_ids must be unique")
        return self


class ProjectManifest(StorageModel):
    manifest_version: Literal[1] = CURRENT_MANIFEST_VERSION
    project_id: StorageId
    title: str = Field(min_length=1)
    created_at: datetime
    updated_at: datetime
    context: ProjectContext
    input_references: tuple[InputReference, ...] = ()
    runs: tuple[StorageId, ...] = ()

    @field_validator("created_at", "updated_at")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return _require_timezone(value)

    @model_validator(mode="after")
    def _validate_unique_references_and_runs(self) -> Self:
        reference_ids = [reference.reference_id for reference in self.input_references]
        if len(set(reference_ids)) != len(reference_ids):
            raise ValueError("input reference IDs must be unique")
        if len(set(self.runs)) != len(self.runs):
            raise ValueError("run IDs must be unique")
        return self
