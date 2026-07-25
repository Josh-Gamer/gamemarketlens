"""Internal project persistence service over local JSON storage."""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import ValidationError

from game_market_intel.ingestion.loaders import (
    CustomInputError,
    normalize_custom_context,
    normalize_custom_platforms,
)
from game_market_intel.models import ProviderMode
from game_market_intel.services.decision_continuity import (
    DecisionContinuityBundle,
    DecisionContinuityCaptureRequest,
    build_decision_continuity_bundle,
)
from game_market_intel.storage import (
    DEFAULT_PUBLIC_JSON_SCHEMA_VERSION,
    CustomInputReviewMetadata,
    DecisionContinuityNotFoundError,
    DecisionRecord,
    InputReference,
    LocalJsonStorage,
    ProjectContext,
    ProjectManifest,
    ResultSnapshot,
    RunRecord,
    SafeAnalysisTrace,
    StorageNotFoundError,
    StorageValidationError,
    StorageVersionError,
    StorageWriteError,
)

NOT_SUPPLIED_PROJECT_CONTEXT = "Not supplied by project persistence service"
_COMPLETED_CAPTURE_NAMESPACE = uuid.uuid5(
    uuid.NAMESPACE_URL,
    "https://github.com/Josh-Gamer/game-market-intelligence-agent/react-completed-run",
)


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


@dataclass(frozen=True)
class CompletedProjectRequest:
    """Capture one completed React Custom result with optional continuity."""

    capture_id: str
    title: str
    context: ProjectContextRequest
    competitor_display_label: str
    feedback_display_label: str
    feedback_kind: Literal["feedback_txt", "feedback_csv"]
    input_review_metadata: CustomInputReviewMetadata
    provider_mode: ProviderMode
    public_json_schema_version: str
    safe_analysis_trace: SafeAnalysisTrace
    decision_continuity_capture: DecisionContinuityCaptureRequest | None = None


@dataclass(frozen=True)
class CompletedProjectResult:
    """Outcome of an atomic completed-project capture."""

    project: ProjectManifest
    run: RunRecord
    created: bool
    idempotent_replay: bool
    decision_continuity_captured: bool


class ProjectCaptureConflictError(StorageValidationError):
    """Raised when a capture ID is replayed with different metadata."""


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

    def create_completed_project(
        self,
        request: CompletedProjectRequest,
    ) -> CompletedProjectResult:
        """Atomically create one metadata pair or four-record continuity bundle."""

        capture_uuid = self._capture_uuid(request.capture_id)
        project_id = self._capture_storage_id("project", capture_uuid)
        run_id = self._capture_storage_id("run", capture_uuid)
        timestamp = request.safe_analysis_trace.generated_at
        competitor_label = self._safe_capture_label(
            request.competitor_display_label,
            label="competitor input label",
        )
        feedback_label = self._safe_capture_label(
            request.feedback_display_label,
            label="feedback input label",
        )
        completed_context = self._completed_project_context(request.context)
        try:
            manifest = ProjectManifest(
                project_id=project_id,
                title=self._safe_capture_text(request.title, label="project title"),
                created_at=timestamp,
                updated_at=timestamp,
                context=completed_context,
                input_references=(
                    self._input_reference(
                        ProjectInputReferenceRequest(
                            reference_id="competitors",
                            kind="competitor_csv",
                            display_label=competitor_label,
                            storage_internal_reference=(
                                "react-upload-labels/competitors"
                            ),
                        )
                    ),
                    self._input_reference(
                        ProjectInputReferenceRequest(
                            reference_id="feedback",
                            kind=request.feedback_kind,
                            display_label=feedback_label,
                            storage_internal_reference=(
                                "react-upload-labels/player-feedback"
                            ),
                        )
                    ),
                ),
                runs=(run_id,),
            )
            run_record = RunRecord(
                run_id=run_id,
                project_id=project_id,
                created_at=timestamp,
                input_reference_ids=("competitors", "feedback"),
                provider_mode=request.provider_mode,
                public_json_schema_version=request.public_json_schema_version,
                safe_analysis_trace=request.safe_analysis_trace,
                input_review_metadata=request.input_review_metadata,
            )
        except (TypeError, ValueError, ValidationError) as exc:
            raise StorageValidationError(
                "Completed project metadata is invalid; check the capture ID, "
                "context, display labels, review facts, and safe run metadata."
            ) from exc

        try:
            existing = self._storage.read_project(project_id)
        except StorageNotFoundError:
            continuity_capture = request.decision_continuity_capture
            continuity_bundle = (
                self._build_continuity_bundle(
                    request,
                    project_context=manifest.context,
                    project_id=project_id,
                    run_id=run_id,
                    captured_at=datetime.now(UTC),
                    capture=continuity_capture,
                )
                if continuity_capture is not None
                else None
            )
            try:
                if continuity_bundle is None:
                    created_project, created_run = (
                        self._storage.create_project_with_run(manifest, run_record)
                    )
                else:
                    (
                        created_project,
                        created_run,
                        _created_snapshot,
                        _created_decision,
                    ) = self._storage.create_project_with_continuity(
                        manifest,
                        run_record,
                        continuity_bundle.snapshot,
                        continuity_bundle.decision,
                    )
            except (StorageValidationError, StorageWriteError) as exc:
                try:
                    return self._reconcile_completed_publication(
                        manifest,
                        run_record,
                        continuity_bundle,
                        exc,
                    )
                except ProjectCaptureConflictError:
                    raise
                except (
                    StorageValidationError,
                    StorageVersionError,
                    StorageWriteError,
                ):
                    self._storage.rollback_created_project(manifest, run_record)
                    raise
            return CompletedProjectResult(
                project=created_project,
                run=created_run,
                created=True,
                idempotent_replay=False,
                decision_continuity_captured=continuity_bundle is not None,
            )
        if existing != manifest:
            raise ProjectCaptureConflictError(
                "The completed-result capture ID already belongs to different metadata."
            )
        continuity_capture = request.decision_continuity_capture
        if continuity_capture is None:
            continuity_bundle = None
        else:
            try:
                existing_snapshot, _existing_decision = (
                    self._storage.read_decision_context(project_id, run_id)
                )
            except DecisionContinuityNotFoundError as exc:
                raise ProjectCaptureConflictError(
                    "The completed-result capture ID already belongs to different "
                    "metadata."
                ) from exc
            continuity_bundle = self._build_continuity_bundle(
                request,
                project_context=manifest.context,
                project_id=project_id,
                run_id=run_id,
                captured_at=existing_snapshot.captured_at,
                capture=continuity_capture,
            )
        return self._matching_completed_capture(
            manifest,
            run_record,
            continuity_bundle,
        )

    def _build_continuity_bundle(
        self,
        request: CompletedProjectRequest,
        *,
        project_context: ProjectContext,
        project_id: str,
        run_id: str,
        captured_at: datetime,
        capture: DecisionContinuityCaptureRequest,
    ) -> DecisionContinuityBundle:
        return build_decision_continuity_bundle(
            project_id=project_id,
            run_id=run_id,
            captured_at=captured_at,
            title=request.title,
            context_target_market=project_context.target_market,
            context_platforms=project_context.platforms,
            context_genre=project_context.genre,
            context_audience=project_context.audience,
            context_business_question=project_context.business_question,
            input_review_metadata=request.input_review_metadata,
            provider_mode=request.provider_mode,
            public_json_schema_version=request.public_json_schema_version,
            safe_analysis_trace=request.safe_analysis_trace,
            capture=capture,
        )

    def read_run(self, project_id: str, run_id: str) -> RunRecord:
        """Read a storage-internal run record."""

        return self._storage.read_run(project_id, run_id)

    def list_runs(self, project_id: str) -> tuple[RunRecord, ...]:
        """List storage-internal run records for one project."""

        manifest = self._storage.read_project(project_id)
        return tuple(
            self._storage.read_run(project_id, run_id) for run_id in manifest.runs
        )

    def decision_continuity_available(self, project_id: str, run_id: str) -> bool:
        """Return a non-sensitive availability signal for one run."""

        return self._storage.has_decision_continuity(project_id, run_id)

    def read_decision_context(
        self,
        project_id: str,
        run_id: str,
    ) -> tuple[ResultSnapshot, DecisionRecord]:
        """Read and validate one complete private decision-continuity bundle."""

        return self._storage.read_decision_context(project_id, run_id)

    def delete_run(self, project_id: str, run_id: str) -> ProjectManifest:
        """Delete a storage-internal run record and its private sidecars."""

        return self._storage.delete_run(project_id, run_id)

    def rollback_completed_project(self, result: CompletedProjectResult) -> None:
        """Remove only the exact new bundle whose success response was rejected."""

        if not result.created:
            raise StorageValidationError(
                "Only a newly created completed-project bundle may be rolled back."
            )
        self._storage.rollback_created_project(result.project, result.run)

    def _reconcile_completed_publication(
        self,
        manifest: ProjectManifest,
        run_record: RunRecord,
        continuity_bundle: DecisionContinuityBundle | None,
        publication_error: StorageValidationError | StorageWriteError,
    ) -> CompletedProjectResult:
        """Reconcile only one exact complete pair or four-record bundle."""

        try:
            existing_manifest = self._storage.read_project(manifest.project_id)
            existing_run = self._storage.read_run(
                manifest.project_id,
                run_record.run_id,
            )
        except (
            StorageNotFoundError,
            StorageValidationError,
            StorageVersionError,
        ):
            raise publication_error from None
        if existing_manifest != manifest or existing_run != run_record:
            raise ProjectCaptureConflictError(
                "The completed-result capture ID already belongs to different metadata."
            )
        continuity_captured = self._match_continuity_bundle(
            manifest.project_id,
            run_record.run_id,
            continuity_bundle,
        )
        return CompletedProjectResult(
            project=existing_manifest,
            run=existing_run,
            created=False,
            idempotent_replay=True,
            decision_continuity_captured=continuity_captured,
        )

    def _matching_completed_capture(
        self,
        manifest: ProjectManifest,
        run_record: RunRecord,
        continuity_bundle: DecisionContinuityBundle | None,
    ) -> CompletedProjectResult:
        existing_manifest = self._storage.read_project(manifest.project_id)
        if existing_manifest != manifest:
            raise ProjectCaptureConflictError(
                "The completed-result capture ID already belongs to different metadata."
            )
        try:
            existing_run = self._storage.read_run(
                manifest.project_id, run_record.run_id
            )
        except StorageNotFoundError as exc:
            raise StorageValidationError(
                "The completed project record is incomplete; remove it before retrying."
            ) from exc
        if existing_run != run_record:
            raise ProjectCaptureConflictError(
                "The completed-result capture ID already belongs to different metadata."
            )
        continuity_captured = self._match_continuity_bundle(
            manifest.project_id,
            run_record.run_id,
            continuity_bundle,
        )
        return CompletedProjectResult(
            project=existing_manifest,
            run=existing_run,
            created=False,
            idempotent_replay=True,
            decision_continuity_captured=continuity_captured,
        )

    def _match_continuity_bundle(
        self,
        project_id: str,
        run_id: str,
        continuity_bundle: DecisionContinuityBundle | None,
    ) -> bool:
        if continuity_bundle is None:
            if self._storage.has_decision_continuity(project_id, run_id):
                raise ProjectCaptureConflictError(
                    "The completed-result capture ID already belongs to different "
                    "metadata."
                )
            return False
        try:
            existing_snapshot, existing_decision = self._storage.read_decision_context(
                project_id, run_id
            )
        except DecisionContinuityNotFoundError as exc:
            raise ProjectCaptureConflictError(
                "The completed-result capture ID already belongs to different metadata."
            ) from exc
        if (
            existing_snapshot != continuity_bundle.snapshot
            or existing_decision != continuity_bundle.decision
        ):
            raise ProjectCaptureConflictError(
                "The completed-result capture ID already belongs to different metadata."
            )
        return True

    def _capture_uuid(self, capture_id: str) -> uuid.UUID:
        self._reject_bytes(capture_id)
        try:
            parsed = uuid.UUID(capture_id)
        except (AttributeError, TypeError, ValueError) as exc:
            raise StorageValidationError(
                "Completed-result capture ID must be a canonical UUID."
            ) from exc
        if str(parsed) != capture_id:
            raise StorageValidationError(
                "Completed-result capture ID must be a canonical UUID."
            )
        return parsed

    def _capture_storage_id(self, prefix: str, capture_id: uuid.UUID) -> str:
        derived = uuid.uuid5(
            _COMPLETED_CAPTURE_NAMESPACE,
            f"{prefix}:{capture_id}",
        )
        return f"{prefix}-{derived.hex}"

    def _completed_project_context(
        self,
        context: ProjectContextRequest,
    ) -> ProjectContext:
        """Canonicalize completed Custom context before projection or publication."""

        safe_context = self._safe_capture_context(context)
        try:
            return ProjectContext(
                target_market=normalize_custom_context(
                    safe_context.target_market,
                    "Target market",
                    "target_market",
                ),
                platforms=normalize_custom_platforms(safe_context.platforms),
                genre=normalize_custom_context(
                    safe_context.genre,
                    "Genre",
                    "genre",
                ),
                audience=normalize_custom_context(
                    safe_context.audience,
                    "Audience",
                    "audience",
                ),
                business_question=normalize_custom_context(
                    safe_context.business_question,
                    "Business question",
                    "business_question",
                ),
            )
        except (CustomInputError, TypeError, ValueError, ValidationError) as exc:
            raise StorageValidationError(
                "Completed project context is invalid; review the Custom input "
                "context and retry."
            ) from exc

    def _safe_capture_context(
        self,
        context: ProjectContextRequest,
    ) -> ProjectContextRequest:
        def optional(value: str | None, label: str) -> str | None:
            if value is None or not value.strip():
                return None
            return self._safe_capture_text(value, label=label)

        platforms = tuple(
            self._safe_capture_text(value, label="platform")
            for value in (context.platforms or ())
            if value.strip()
        )
        return ProjectContextRequest(
            target_market=optional(context.target_market, "target market"),
            platforms=platforms,
            genre=optional(context.genre, "genre"),
            audience=optional(context.audience, "audience"),
            business_question=optional(
                context.business_question,
                "business question",
            ),
        )

    def _safe_capture_label(self, value: str, *, label: str) -> str:
        normalized = self._safe_capture_text(value, label=label)
        if "/" in normalized or "\\" in normalized:
            raise StorageValidationError(
                f"Completed {label} must be a display-safe leaf name."
            )
        return normalized

    def _safe_capture_text(self, value: str, *, label: str) -> str:
        self._reject_bytes(value)
        normalized = " ".join(value.split())
        lowered = normalized.lower()
        if (
            not normalized
            or "\\" in normalized
            or "://" in normalized
            or normalized.startswith(("/", "~"))
            or (len(normalized) >= 2 and normalized[1] == ":")
            or "\x00" in normalized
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
            raise StorageValidationError(
                f"Completed {label} contains unsafe private metadata."
            )
        return normalized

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
