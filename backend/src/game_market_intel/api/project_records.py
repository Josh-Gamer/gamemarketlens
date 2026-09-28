"""Display-safe API mappings for local project and decision records."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from game_market_intel.services.projects import ProjectPersistenceService
from game_market_intel.storage import (
    CustomInputReviewMetadata,
    InputReference,
    ProjectManifest,
    RunRecord,
    SourceLabelCoverage,
    StorageValidationError,
)


class _DisplayModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ProjectSummaryView(_DisplayModel):
    project_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    run_count: int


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
