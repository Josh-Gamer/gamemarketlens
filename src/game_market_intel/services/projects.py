"""Internal project persistence service over local JSON storage."""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import ValidationError

from game_market_intel.models import ProviderMode
from game_market_intel.storage import (
    DEFAULT_PUBLIC_JSON_SCHEMA_VERSION,
    CustomInputReviewMetadata,
    InputReference,
    LocalJsonStorage,
    ProjectContext,
    ProjectManifest,
    RunRecord,
    SafeAnalysisTrace,
    StorageValidationError,
)

NOT_SUPPLIED_PROJECT_CONTEXT = "Not supplied by project persistence service"


@dataclass(frozen=True)
class ProjectContextRequest:
    """Optional user-supplied project context for storage-internal manifests."""

    target_market: str | None = None
    platforms: Sequence[str] | None = None
    genre: str | None = None
    audience: str | None = None
    business_question: str | None = None


@dataclass(frozen=True)
class ProjectInputReferenceRequest:
    """Reference-only metadata for a manually supplied input."""

    reference_id: str
    kind: Literal["competitor_csv", "feedback_txt", "feedback_csv"]
    display_label: str
    storage_internal_reference: str
    last_known_safe_metadata: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ProjectRunRequest:
    """Storage-internal run metadata for a completed analysis invocation."""

    input_reference_ids: Sequence[str]
    provider_mode: ProviderMode
    safe_analysis_trace: SafeAnalysisTrace
    input_review_metadata: CustomInputReviewMetadata | None = None
    run_id: str | None = None
    created_at: datetime | None = None
    public_json_schema_version: str = DEFAULT_PUBLIC_JSON_SCHEMA_VERSION


class ProjectPersistenceService:
    """Application-level facade for storage-internal project records."""

    def __init__(self, storage_root: Path) -> None:
        self._storage = LocalJsonStorage(storage_root)

    def create_project(
        self,
        *,
        title: str,
        context: ProjectContextRequest | None = None,
        input_references: Sequence[ProjectInputReferenceRequest] = (),
        project_id: str | None = None,
        created_at: datetime | None = None,
    ) -> ProjectManifest:
        """Create a reference-only project manifest under the service boundary."""

        timestamp = created_at or datetime.now(UTC)
        try:
            manifest = ProjectManifest(
                project_id=project_id or self._new_storage_id("project"),
                title=title,
                created_at=timestamp,
                updated_at=timestamp,
                context=self._project_context(context),
                input_references=tuple(
                    self._input_reference(reference) for reference in input_references
                ),
            )
        except (TypeError, ValueError, ValidationError) as exc:
            raise StorageValidationError(
                "Project request is invalid; check title, context, input "
                "reference IDs, and storage-relative input references."
            ) from exc
        return self._storage.create_project(manifest)

    def read_project(self, project_id: str) -> ProjectManifest:
        """Read a storage-internal project manifest."""

        return self._storage.read_project(project_id)

    def list_projects(self) -> tuple[ProjectManifest, ...]:
        """List storage-internal project manifests."""

        return self._storage.list_projects()

    def delete_project(self, project_id: str) -> None:
        """Delete a storage-internal project and its storage-owned run records."""

        self._storage.delete_project(project_id)

    def add_run(self, project_id: str, request: ProjectRunRequest) -> RunRecord:
        """Add a storage-internal run record to an existing project."""

        timestamp = request.created_at or datetime.now(UTC)
        try:
            run_record = RunRecord(
                run_id=request.run_id or self._new_storage_id("run"),
                project_id=project_id,
                created_at=timestamp,
                input_reference_ids=tuple(request.input_reference_ids),
                provider_mode=request.provider_mode,
                public_json_schema_version=request.public_json_schema_version,
                safe_analysis_trace=request.safe_analysis_trace,
                input_review_metadata=request.input_review_metadata,
            )
        except (TypeError, ValueError, ValidationError) as exc:
            raise StorageValidationError(
                "Run request is invalid; check run ID, input reference IDs, "
                "provider mode, schema version, and safe analysis trace metadata."
            ) from exc
        return self._storage.add_run(project_id, run_record)

    def read_run(self, project_id: str, run_id: str) -> RunRecord:
        """Read a storage-internal run record."""

        return self._storage.read_run(project_id, run_id)

    def list_runs(self, project_id: str) -> tuple[RunRecord, ...]:
        """List storage-internal run records for one project."""

        manifest = self._storage.read_project(project_id)
        return tuple(
            self._storage.read_run(project_id, run_id) for run_id in manifest.runs
        )

    def delete_run(self, project_id: str, run_id: str) -> ProjectManifest:
        """Delete a storage-internal run record from one project."""

        return self._storage.delete_run(project_id, run_id)

    def _project_context(self, request: ProjectContextRequest | None) -> ProjectContext:
        request = request or ProjectContextRequest()
        platforms = tuple(
            self._safe_text(platform) for platform in (request.platforms or ())
        ) or (NOT_SUPPLIED_PROJECT_CONTEXT,)
        return ProjectContext(
            target_market=self._safe_text(request.target_market),
            platforms=platforms,
            genre=self._safe_text(request.genre),
            audience=self._safe_text(request.audience),
            business_question=self._safe_text(request.business_question),
        )

    def _input_reference(self, request: ProjectInputReferenceRequest) -> InputReference:
        self._reject_bytes(
            request.display_label,
            request.storage_internal_reference,
            *request.last_known_safe_metadata.keys(),
            *request.last_known_safe_metadata.values(),
        )
        return InputReference(
            reference_id=request.reference_id,
            kind=request.kind,
            display_label=request.display_label,
            storage_internal_reference=request.storage_internal_reference,
            last_known_safe_metadata=dict(request.last_known_safe_metadata),
        )

    def _safe_text(self, value: str | None) -> str:
        if value is None:
            return NOT_SUPPLIED_PROJECT_CONTEXT
        self._reject_bytes(value)
        normalized = " ".join(value.split())
        return normalized or NOT_SUPPLIED_PROJECT_CONTEXT

    def _reject_bytes(self, *values: object) -> None:
        if any(isinstance(value, bytes | bytearray | memoryview) for value in values):
            raise StorageValidationError(
                "Project persistence metadata must use safe text labels and "
                "storage-relative references, not raw input bytes."
            )

    def _new_storage_id(self, prefix: str) -> str:
        return f"{prefix}-{uuid.uuid4().hex}"
