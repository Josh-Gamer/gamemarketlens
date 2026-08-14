"""Display-safe API mappings for local project and decision records."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, cast

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from game_market_intel.ingestion.loaders import (
    CustomInputError,
    CustomInputField,
    normalize_custom_context,
    normalize_custom_platforms,
    normalize_custom_title,
)
from game_market_intel.models import AnalysisExport, ProviderMode, ProviderName
from game_market_intel.services.decision_continuity import (
    DecisionContinuityCaptureRequest,
    DecisionTriageItemRequest,
)
from game_market_intel.services.projects import (
    CompletedProjectRequest,
    CompletedProjectResult,
    ProjectContextRequest,
    ProjectPersistenceService,
)
from game_market_intel.storage import (
    CustomInputReviewMetadata,
    InputReference,
    ProjectManifest,
    RunRecord,
    SafeAnalysisTrace,
    SourceLabelCoverage,
    StorageValidationError,
    utf16_code_unit_length,
)

_PROVIDER_MODE_BY_TRACE_PROVIDER: dict[ProviderName, ProviderMode] = {
    "mock": "offline",
    "openai": "online",
}
_CUSTOM_CONTEXT_LABELS = {
    "target_market": "Target market",
    "genre": "Genre",
    "audience": "Audience",
    "business_question": "Business question",
}


class _DisplayModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _RequestModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )


def _safe_request_text(value: str, *, label: str, leaf: bool = False) -> str:
    normalized = " ".join(value.split())
    lowered = normalized.lower()
    if (
        not normalized
        or "\\" in normalized
        or "://" in normalized
        or normalized.startswith(("/", "~"))
        or (len(normalized) >= 2 and normalized[1] == ":")
        or "\x00" in normalized
        or (leaf and "/" in normalized)
        or lowered.startswith("sk-")
        or any(
            marker in lowered
            for marker in (
                ".env",
                "api_key",
                "credential",
                "secret",
                "token",
            )
        )
    ):
        raise ValueError(f"{label} must contain display-safe metadata only")
    return normalized


class ProjectCreateContextRequest(_RequestModel):
    target_market: str | None = None
    platforms: tuple[str, ...] = ()
    genre: str | None = None
    audience: str | None = None
    business_question: str | None = None

    @field_validator(
        "target_market",
        "genre",
        "audience",
        "business_question",
    )
    @classmethod
    def _validate_optional_text(
        cls,
        value: str | None,
        info: ValidationInfo,
    ) -> str | None:
        if value is None or not value.strip():
            return None
        field_name = info.field_name
        if field_name is None:
            raise ValueError("Project context field is invalid")
        field = cast(CustomInputField, field_name)
        try:
            normalized = normalize_custom_context(
                value,
                _CUSTOM_CONTEXT_LABELS[field_name],
                field,
            )
        except CustomInputError as exc:
            raise ValueError(exc.api_message) from exc
        return _safe_request_text(normalized, label="Project context")

    @field_validator("platforms")
    @classmethod
    def _validate_platforms(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if not values or not any(value.strip() for value in values):
            return ()
        try:
            normalized = normalize_custom_platforms(values)
        except CustomInputError as exc:
            raise ValueError(exc.api_message) from exc
        return tuple(
            _safe_request_text(value, label="Platform") for value in normalized
        )


class ProjectCreateRunMetadataRequest(_RequestModel):
    provider_mode: ProviderMode
    public_json_schema_version: Literal["3c.3"]
    safe_analysis_trace: SafeAnalysisTrace

    @model_validator(mode="after")
    def _validate_trace_text(self) -> ProjectCreateRunMetadataRequest:
        trace = self.safe_analysis_trace
        for value in (
            trace.provider,
            trace.model,
            trace.prompt_version,
            trace.feedback_analyzer_version,
            trace.opportunity_risk_analyzer_version,
            trace.recommendation_candidate_analyzer_version,
            trace.executive_snapshot_analyzer_version,
        ):
            _safe_request_text(value, label="Safe analysis trace")
        if self.provider_mode != _PROVIDER_MODE_BY_TRACE_PROVIDER[trace.provider]:
            raise ValueError(
                "Provider mode must match the safe analysis trace provider"
            )
        return self


class ProjectDecisionTriageItemRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        str_strip_whitespace=False,
    )

    item_key: str = Field(
        pattern=r"^(opportunity|risk|recommendation):(0|[1-9][0-9]*)$"
    )
    disposition: Literal[
        "not_assessed",
        "advance",
        "hold",
        "no_current_follow_up",
    ]
    note: str = ""

    @field_validator("note")
    @classmethod
    def _validate_note(cls, value: str) -> str:
        if any(0xD800 <= ord(character) <= 0xDFFF for character in value):
            raise ValueError("Analyst note contains an invalid Unicode surrogate")
        if utf16_code_unit_length(value) > 500:
            raise ValueError("Analyst note exceeds 500 UTF-16 code units")
        return value


class ProjectDecisionContinuityCaptureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    json_export: AnalysisExport
    triage_items: tuple[ProjectDecisionTriageItemRequest, ...] = Field(min_length=1)


class ProjectCreateRequest(_RequestModel):
    capture_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    context: ProjectCreateContextRequest
    competitor_display_label: str = Field(min_length=1)
    feedback_display_label: str = Field(min_length=1)
    feedback_kind: Literal["feedback_txt", "feedback_csv"]
    input_review_metadata: CustomInputReviewMetadata
    run_metadata: ProjectCreateRunMetadataRequest
    decision_continuity_capture: ProjectDecisionContinuityCaptureRequest | None = None

    @field_validator("title")
    @classmethod
    def _validate_title(cls, value: str) -> str:
        try:
            normalized = normalize_custom_title(value)
        except CustomInputError as exc:
            raise ValueError(exc.api_message) from exc
        return _safe_request_text(normalized, label="Project title")

    @field_validator("competitor_display_label", "feedback_display_label")
    @classmethod
    def _validate_display_label(cls, value: str) -> str:
        return _safe_request_text(value, label="Input display label", leaf=True)

    @model_validator(mode="after")
    def _validate_input_kinds(self) -> ProjectCreateRequest:
        expected_feedback_kind = (
            "feedback_txt"
            if self.input_review_metadata.feedback_input_kind == "TXT"
            else "feedback_csv"
        )
        if self.feedback_kind != expected_feedback_kind:
            raise ValueError("Feedback kind must match the reviewed input kind")
        return self


class ProjectSummaryView(_DisplayModel):
    project_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    run_count: int


class ProjectCreateDataView(_DisplayModel):
    operation: Literal["project_create"] = "project_create"
    project: ProjectSummaryView
    created: bool
    idempotent_replay: bool
    retention: Literal["metadata_only", "decision_context_plaintext_json"]


class ProjectContextView(_DisplayModel):
    target_market: str
    platforms: tuple[str, ...]
    genre: str
    audience: str
    business_question: str


class ProjectInputView(_DisplayModel):
    reference_id: str
    kind: Literal["competitor_csv", "feedback_txt", "feedback_csv"]
    display_label: str
    last_known_safe_metadata: dict[str, str]


class SourceLabelCoverageView(_DisplayModel):
    present_count: int
    total_count: int


class InputReviewMetadataView(_DisplayModel):
    competitor_input_kind: Literal["CSV"]
    feedback_input_kind: Literal["TXT", "CSV"]
    competitor_record_count: int
    feedback_record_count: int
    required_competitor_columns_present: tuple[str, ...]
    required_competitor_columns_missing: tuple[str, ...]
    competitor_source_type_status: str
    competitor_source_label_coverage: SourceLabelCoverageView
    feedback_source_metadata_columns_present: tuple[str, ...]
    feedback_source_metadata_status: str
    feedback_source_label_coverage: SourceLabelCoverageView
    supplied_project_context_fields: tuple[str, ...]
    missing_project_context_fields: tuple[str, ...]


class ProjectRunView(_DisplayModel):
    run_id: str
    created_at: datetime
    provider_mode: str
    public_json_schema_version: str
    provider: str
    model: str
    prompt_version: str
    input_review_metadata: InputReviewMetadataView | None
    decision_continuity_available: bool


class ProjectDetailView(_DisplayModel):
    project_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    context: ProjectContextView
    inputs: tuple[ProjectInputView, ...]
    runs: tuple[ProjectRunView, ...]


def _reject_private_display_text(value: str, *, label: str) -> str:
    normalized = value.strip()
    lowered = normalized.lower()
    if (
        not normalized
        or "\\" in normalized
        or "://" in normalized
        or normalized.startswith(("/", "~"))
        or (len(normalized) >= 2 and normalized[1] == ":")
        or "\x00" in normalized
    ):
        raise StorageValidationError(
            f"Stored {label} is not safe for project-record display."
        )
    if label == "input metadata" and any(
        marker in lowered
        for marker in (".env", "api_key", "credential", "secret", "token", "sk-")
    ):
        raise StorageValidationError(
            "Stored input metadata is not safe for project-record display."
        )
    return normalized


def _safe_metadata(reference: InputReference) -> dict[str, str]:
    safe: dict[str, str] = {}
    for key, value in sorted(reference.last_known_safe_metadata.items()):
        safe[_reject_private_display_text(key, label="input metadata")] = (
            _reject_private_display_text(value, label="input metadata")
        )
    return safe


def _summary(manifest: ProjectManifest) -> ProjectSummaryView:
    return ProjectSummaryView(
        project_id=manifest.project_id,
        title=manifest.title,
        created_at=manifest.created_at,
        updated_at=manifest.updated_at,
        run_count=len(manifest.runs),
    )


def _input(reference: InputReference) -> ProjectInputView:
    return ProjectInputView(
        reference_id=reference.reference_id,
        kind=reference.kind,
        display_label=_reject_private_display_text(
            reference.display_label,
            label="input display label",
        ),
        last_known_safe_metadata=_safe_metadata(reference),
    )


def _coverage(value: SourceLabelCoverage) -> SourceLabelCoverageView:
    return SourceLabelCoverageView(
        present_count=value.present_count,
        total_count=value.total_count,
    )


def _input_review(
    value: CustomInputReviewMetadata | None,
) -> InputReviewMetadataView | None:
    if value is None:
        return None
    return InputReviewMetadataView(
        competitor_input_kind=value.competitor_input_kind,
        feedback_input_kind=value.feedback_input_kind,
        competitor_record_count=value.competitor_record_count,
        feedback_record_count=value.feedback_record_count,
        required_competitor_columns_present=(value.required_competitor_columns_present),
        required_competitor_columns_missing=(value.required_competitor_columns_missing),
        competitor_source_type_status=value.competitor_source_type_status,
        competitor_source_label_coverage=_coverage(
            value.competitor_source_label_coverage
        ),
        feedback_source_metadata_columns_present=(
            value.feedback_source_metadata_columns_present
        ),
        feedback_source_metadata_status=value.feedback_source_metadata_status,
        feedback_source_label_coverage=_coverage(value.feedback_source_label_coverage),
        supplied_project_context_fields=value.supplied_project_context_fields,
        missing_project_context_fields=value.missing_project_context_fields,
    )


def _run(
    run: RunRecord,
    *,
    decision_continuity_available: bool,
) -> ProjectRunView:
    return ProjectRunView(
        run_id=run.run_id,
        created_at=run.created_at,
        provider_mode=run.provider_mode,
        public_json_schema_version=run.public_json_schema_version,
        provider=run.safe_analysis_trace.provider,
        model=run.safe_analysis_trace.model,
        prompt_version=run.safe_analysis_trace.prompt_version,
        input_review_metadata=_input_review(run.input_review_metadata),
        decision_continuity_available=decision_continuity_available,
    )


def create_project_result(
    service: ProjectPersistenceService,
    request: ProjectCreateRequest,
) -> CompletedProjectResult:
    continuity_request = request.decision_continuity_capture
    continuity_capture = (
        DecisionContinuityCaptureRequest(
            json_export=continuity_request.json_export,
            triage_items=tuple(
                DecisionTriageItemRequest(
                    item_key=item.item_key,
                    disposition=item.disposition,
                    note=item.note,
                )
                for item in continuity_request.triage_items
            ),
        )
        if continuity_request is not None
        else None
    )
    return service.create_completed_project(
        CompletedProjectRequest(
            capture_id=request.capture_id,
            title=request.title,
            context=ProjectContextRequest(
                target_market=request.context.target_market,
                platforms=request.context.platforms,
                genre=request.context.genre,
                audience=request.context.audience,
                business_question=request.context.business_question,
            ),
            competitor_display_label=request.competitor_display_label,
            feedback_display_label=request.feedback_display_label,
            feedback_kind=request.feedback_kind,
            input_review_metadata=request.input_review_metadata,
            provider_mode=request.run_metadata.provider_mode,
            public_json_schema_version=(
                request.run_metadata.public_json_schema_version
            ),
            safe_analysis_trace=request.run_metadata.safe_analysis_trace,
            decision_continuity_capture=continuity_capture,
        )
    )


def create_project_data(result: CompletedProjectResult) -> dict[str, Any]:
    data = ProjectCreateDataView(
        project=_summary(result.project),
        created=result.created,
        idempotent_replay=result.idempotent_replay,
        retention=(
            "decision_context_plaintext_json"
            if result.decision_continuity_captured
            else "metadata_only"
        ),
    )
    return data.model_dump(mode="json")


def list_projects_data(service: ProjectPersistenceService) -> dict[str, Any]:
    projects = tuple(_summary(project) for project in service.list_projects())
    return {
        "operation": "project_list",
        "projects": [project.model_dump(mode="json") for project in projects],
    }


def show_project_data(
    service: ProjectPersistenceService,
    project_id: str,
) -> dict[str, Any]:
    manifest = service.read_project(project_id)
    runs = service.list_runs(project_id)
    project = ProjectDetailView(
        project_id=manifest.project_id,
        title=manifest.title,
        created_at=manifest.created_at,
        updated_at=manifest.updated_at,
        context=ProjectContextView(
            target_market=manifest.context.target_market,
            platforms=manifest.context.platforms,
            genre=manifest.context.genre,
            audience=manifest.context.audience,
            business_question=manifest.context.business_question,
        ),
        inputs=tuple(_input(reference) for reference in manifest.input_references),
        runs=tuple(
            _run(
                run,
                decision_continuity_available=(
                    service.decision_continuity_available(
                        manifest.project_id,
                        run.run_id,
                    )
                ),
            )
            for run in runs
        ),
    )
    return {
        "operation": "project_show",
        "project": project.model_dump(mode="json"),
    }


def decision_context_data(
    service: ProjectPersistenceService,
    project_id: str,
    run_id: str,
) -> dict[str, Any]:
    manifest = service.read_project(project_id)
    run = service.read_run(project_id, run_id)
    snapshot, decision = service.read_decision_context(project_id, run_id)
    return {
        "operation": "project_run_decision_context",
        "project": {
            "project_id": manifest.project_id,
            "title": manifest.title,
        },
        "run": _run(
            run,
            decision_continuity_available=True,
        ).model_dump(mode="json"),
        "snapshot": snapshot.model_dump(mode="json"),
        "decision": decision.model_dump(mode="json"),
        "retention": {
            "storage_format": "plaintext_json",
            "application_layer_encryption": False,
            "sensitive_contents": (
                "analyst_notes",
                "generated_analysis_text",
                "source_urls",
                "referenced_normalized_evidence",
            ),
            "retained_until": "explicit_project_or_internal_run_deletion",
            "automatic_ttl": False,
            "backup_or_cloud_sync_outside_application_control": True,
            "secure_erase_guaranteed": False,
            "raw_upload_files_stored": False,
            "full_report_exports_stored": False,
        },
    }


def delete_project_data(
    service: ProjectPersistenceService,
    project_id: str,
) -> dict[str, Any]:
    service.delete_project(project_id)
    return {
        "operation": "project_delete",
        "project_id": project_id,
        "deleted": True,
        "deleted_scope": "storage_owned_project_run_and_decision_context_records",
    }
