"""Local filesystem storage for bounded project and decision records."""

from __future__ import annotations

import json
import os
import re
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path, PureWindowsPath
from typing import Any

from pydantic import ValidationError

from game_market_intel.storage.continuity_models import (
    CURRENT_DECISION_VERSION,
    CURRENT_SNAPSHOT_VERSION,
    DecisionRecord,
    ResultSnapshot,
    decision_id_for_snapshot,
    snapshot_id_for_run,
    validate_snapshot_decision_relationship,
)
from game_market_intel.storage.errors import (
    DecisionContinuityNotFoundError,
    StorageNotFoundError,
    StorageValidationError,
    StorageVersionError,
    StorageWriteError,
)
from game_market_intel.storage.models import (
    CURRENT_MANIFEST_VERSION,
    CURRENT_RUN_VERSION,
    ProjectManifest,
    RunRecord,
)

_STORAGE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
_WINDOWS_EXTENDED_PATH_PREFIX = "\\\\?\\"
_WINDOWS_EXTENDED_UNC_PREFIX = "\\\\?\\UNC\\"
_WINDOWS_UNSUPPORTED_PATH_PREFIXES = ("\\\\.\\", "\\??\\", "\\Device\\")


def _windows_path_for_containment(path: PureWindowsPath) -> PureWindowsPath:
    """Normalize only equivalent Windows namespace forms for comparison."""

    path_text = str(path)
    folded_path = path_text.casefold()
    if folded_path.startswith(_WINDOWS_EXTENDED_UNC_PREFIX.casefold()):
        return PureWindowsPath("\\\\" + path_text[len(_WINDOWS_EXTENDED_UNC_PREFIX) :])
    if folded_path.startswith(_WINDOWS_EXTENDED_PATH_PREFIX.casefold()):
        ordinary_path = path_text[len(_WINDOWS_EXTENDED_PATH_PREFIX) :]
        if (
            len(ordinary_path) >= 3
            and ordinary_path[0].isascii()
            and ordinary_path[0].isalpha()
            and ordinary_path[1] == ":"
            and ordinary_path[2] in {"\\", "/"}
        ):
            return PureWindowsPath(ordinary_path)
        raise ValueError("Unsupported Windows path namespace.")
    if any(
        folded_path.startswith(prefix.casefold())
        for prefix in _WINDOWS_UNSUPPORTED_PATH_PREFIXES
    ):
        raise ValueError("Unsupported Windows path namespace.")
    return path


def _relative_windows_path_for_containment(
    candidate: PureWindowsPath,
    root: PureWindowsPath,
) -> PureWindowsPath:
    return _windows_path_for_containment(candidate).relative_to(
        _windows_path_for_containment(root)
    )


class LocalJsonStorage:
    """Read or delete retained project and decision records under one local root."""

    def __init__(self, storage_root: Path) -> None:
        self._root = Path(storage_root).expanduser().resolve(strict=False)
        self._projects_root = self._root / "projects"

    def read_project(self, project_id: str) -> ProjectManifest:
        project_id = self._validate_storage_id(project_id, "Project")
        payload = self._read_json_object(
            self._manifest_path(project_id),
            object_type="project manifest",
            project_id=project_id,
        )
        version = self._storage_version(
            payload,
            version_field="manifest_version",
            object_type="project manifest",
            project_id=project_id,
        )
        if version != CURRENT_MANIFEST_VERSION:
            raise StorageVersionError(
                f"Project manifest for project '{project_id}' uses unsupported "
                "storage version; update the application before reading it."
            )
        try:
            return ProjectManifest.model_validate(payload)
        except ValidationError as exc:
            raise StorageValidationError(
                f"Project manifest for project '{project_id}' is invalid; restore "
                "or recreate the project record."
            ) from exc

    def delete_project(self, project_id: str) -> None:
        """Hide one complete project atomically, then clean its private tombstone."""

        project_id = self._validate_storage_id(project_id, "Project")
        project_dir = self._project_dir(project_id)
        if not self._manifest_path(project_id).exists():
            raise StorageNotFoundError(
                f"Project '{project_id}' was not found; check the project ID and "
                "explicit storage root."
            )
        deletion_root = self._ensure_under_root(self._root / ".deletions")
        tombstone = self._ensure_under_root(
            deletion_root / f".{project_id}.{uuid.uuid4().hex}.tombstone"
        )
        try:
            deletion_root.mkdir(parents=True, exist_ok=True)
            project_dir.replace(tombstone)
        except OSError as exc:
            raise StorageWriteError(
                "The project record could not be hidden for deletion; check storage "
                "permissions and retry."
            ) from exc
        try:
            shutil.rmtree(tombstone)
        except OSError as exc:
            raise StorageWriteError(
                "The project record is no longer active, but private deletion "
                "cleanup did not complete."
            ) from exc
        finally:
            try:
                deletion_root.rmdir()
            except OSError:
                pass

    def list_projects(self) -> tuple[ProjectManifest, ...]:
        if self._root.exists() and not self._root.is_dir():
            raise StorageValidationError("Storage root must be a directory.")
        if not self._projects_root.exists():
            return ()
        if not self._projects_root.is_dir():
            raise StorageValidationError("Storage projects must be a directory.")
        manifests = [
            self.read_project(manifest_path.parent.name)
            for manifest_path in sorted(self._projects_root.glob("*/manifest.json"))
        ]
        return tuple(manifests)

    def read_run(self, project_id: str, run_id: str) -> RunRecord:
        project_id = self._validate_storage_id(project_id, "Project")
        run_id = self._validate_storage_id(run_id, "Run")
        self.read_project(project_id)
        payload = self._read_json_object(
            self._run_path(project_id, run_id),
            object_type="run record",
            project_id=project_id,
            run_id=run_id,
        )
        version = self._storage_version(
            payload,
            version_field="run_version",
            object_type="run record",
            project_id=project_id,
            run_id=run_id,
        )
        if version != CURRENT_RUN_VERSION:
            raise StorageVersionError(
                f"Run record '{run_id}' for project '{project_id}' uses unsupported "
                "storage version; update the application before reading it."
            )
        try:
            return RunRecord.model_validate(payload)
        except ValidationError as exc:
            raise StorageValidationError(
                f"Run record '{run_id}' for project '{project_id}' is invalid; "
                "restore or recreate the run record."
            ) from exc

    def has_decision_continuity(self, project_id: str, run_id: str) -> bool:
        """Return true only when the complete private context passes read validation."""

        try:
            self.read_decision_context(project_id, run_id)
        except (
            DecisionContinuityNotFoundError,
            StorageValidationError,
            StorageVersionError,
        ):
            return False
        return True

    def read_decision_context(
        self,
        project_id: str,
        run_id: str,
    ) -> tuple[ResultSnapshot, DecisionRecord]:
        """Read and validate one complete private decision-context pair."""

        project_id = self._validate_storage_id(project_id, "Project")
        run_id = self._validate_storage_id(run_id, "Run")
        manifest = self.read_project(project_id)
        if run_id not in manifest.runs:
            raise StorageValidationError(
                "The saved decision context is orphaned from its project manifest."
            )
        run_record = self.read_run(project_id, run_id)
        snapshot_id = snapshot_id_for_run(run_id)
        decision_id = decision_id_for_snapshot(snapshot_id)
        snapshot_path = self._snapshot_path(project_id, snapshot_id)
        decision_path = self._decision_path(project_id, decision_id)
        snapshot_exists = snapshot_path.exists()
        decision_exists = decision_path.exists()
        if not snapshot_exists and not decision_exists:
            raise DecisionContinuityNotFoundError(
                "No saved decision context is available for this run."
            )
        if not snapshot_exists or not decision_exists:
            raise StorageValidationError(
                "The saved decision context is incomplete; remove the project record."
            )
        snapshot_payload = self._read_json_object(
            snapshot_path,
            object_type="result snapshot",
            project_id=project_id,
            run_id=run_id,
        )
        decision_payload = self._read_json_object(
            decision_path,
            object_type="decision record",
            project_id=project_id,
            run_id=run_id,
        )
        self._require_private_version(
            snapshot_payload,
            version_field="snapshot_version",
            current_version=CURRENT_SNAPSHOT_VERSION,
            object_type="result snapshot",
        )
        self._require_private_version(
            decision_payload,
            version_field="decision_version",
            current_version=CURRENT_DECISION_VERSION,
            object_type="decision record",
        )
        try:
            snapshot = ResultSnapshot.model_validate_json(
                json.dumps(snapshot_payload, ensure_ascii=False)
            )
            decision = DecisionRecord.model_validate_json(
                json.dumps(decision_payload, ensure_ascii=False)
            )
        except (TypeError, ValueError, ValidationError) as exc:
            raise StorageValidationError(
                "The saved decision context is invalid; remove the project record."
            ) from exc
        self._validate_decision_context_bundle(
            manifest,
            run_record,
            snapshot,
            decision,
        )
        return snapshot, decision

    def _validate_decision_context_bundle(
        self,
        manifest: ProjectManifest,
        run_record: RunRecord,
        snapshot: ResultSnapshot,
        decision: DecisionRecord,
    ) -> None:
        """Apply one semantic contract before publication and during every read."""

        try:
            validate_snapshot_decision_relationship(snapshot, decision)
        except ValueError as exc:
            raise StorageValidationError(
                "Decision continuity records do not form one valid bundle."
            ) from exc
        project_reference_ids = {
            reference.reference_id for reference in manifest.input_references
        }
        expected_provider_mode = (
            "offline" if snapshot.safe_analysis_trace.provider == "mock" else "online"
        )
        review = run_record.input_review_metadata
        if (
            run_record.project_id != manifest.project_id
            or run_record.run_id not in manifest.runs
            or set(run_record.input_reference_ids) != project_reference_ids
            or snapshot.project_id != manifest.project_id
            or snapshot.run_id != run_record.run_id
            or snapshot.snapshot_id != snapshot_id_for_run(run_record.run_id)
            or decision.decision_id != decision_id_for_snapshot(snapshot.snapshot_id)
            or run_record.provider_mode != expected_provider_mode
            or run_record.public_json_schema_version
            != snapshot.source_public_json_schema_version
            or run_record.safe_analysis_trace != snapshot.safe_analysis_trace
            or review is None
            or review.competitor_record_count != snapshot.scope_summary.competitor_count
            or review.feedback_record_count != snapshot.scope_summary.feedback_count
            or manifest.title != snapshot.scope_summary.project_name
            or manifest.context.target_market != snapshot.scope_summary.target_market
            or manifest.context.platforms != snapshot.scope_summary.platforms
            or manifest.context.genre != snapshot.scope_summary.genre
            or manifest.context.audience != snapshot.scope_summary.audience
            or manifest.context.business_question
            != snapshot.scope_summary.business_question
        ):
            raise StorageValidationError(
                "The saved decision context does not match its project or run metadata."
            )

    def delete_run(self, project_id: str, run_id: str) -> ProjectManifest:
        """Publish a replacement project directory without the target run bundle."""

        project_id = self._validate_storage_id(project_id, "Project")
        run_id = self._validate_storage_id(run_id, "Run")
        manifest = self.read_project(project_id)
        run_path = self._run_path(project_id, run_id)
        if not run_path.exists():
            raise StorageNotFoundError(
                f"Run '{run_id}' for project '{project_id}' was not found; check "
                "the run ID and explicit storage root."
            )
        snapshot_id = snapshot_id_for_run(run_id)
        decision_id = decision_id_for_snapshot(snapshot_id)
        snapshot_path = self._snapshot_path(project_id, snapshot_id)
        decision_path = self._decision_path(project_id, decision_id)
        if snapshot_path.exists() != decision_path.exists():
            raise StorageValidationError(
                "The run decision context is incomplete and cannot be deleted safely."
            )

        project_dir = self._project_dir(project_id)
        transaction_root = self._ensure_under_root(self._root / ".transactions")
        staging_dir = self._ensure_under_root(
            transaction_root / f".{project_id}.{run_id}.{uuid.uuid4().hex}.tmp"
        )
        deletion_root = self._ensure_under_root(self._root / ".deletions")
        tombstone = self._ensure_under_root(
            deletion_root / f".{project_id}.{uuid.uuid4().hex}.tombstone"
        )
        updated_manifest = self._copy_manifest(
            manifest,
            runs=tuple(run for run in manifest.runs if run != run_id),
            updated_at=datetime.now(UTC),
        )
        try:
            transaction_root.mkdir(parents=True, exist_ok=True)
            shutil.copytree(project_dir, staging_dir)
            self._ensure_under_root(staging_dir / "runs" / f"{run_id}.json").unlink()
            self._ensure_under_root(
                staging_dir / "snapshots" / f"{snapshot_id}.json"
            ).unlink(missing_ok=True)
            self._ensure_under_root(
                staging_dir / "decisions" / f"{decision_id}.json"
            ).unlink(missing_ok=True)
            self._atomic_write(staging_dir / "manifest.json", updated_manifest)
        except (OSError, StorageWriteError) as exc:
            shutil.rmtree(staging_dir, ignore_errors=True)
            raise StorageWriteError(
                "The run record could not be prepared for safe deletion."
            ) from exc
        try:
            deletion_root.mkdir(parents=True, exist_ok=True)
            project_dir.replace(tombstone)
            staging_dir.replace(project_dir)
        except OSError as exc:
            raise StorageWriteError(
                "The run record could not be published as deleted safely."
            ) from exc
        try:
            shutil.rmtree(tombstone)
        except OSError as exc:
            raise StorageWriteError(
                "The run is no longer active, but private deletion cleanup did not "
                "complete."
            ) from exc
        finally:
            try:
                transaction_root.rmdir()
            except OSError:
                pass
            try:
                deletion_root.rmdir()
            except OSError:
                pass
        return self.read_project(project_id)

    def _project_dir(self, project_id: str) -> Path:
        return self._ensure_under_root(self._projects_root / project_id)

    def _manifest_path(self, project_id: str) -> Path:
        return self._ensure_under_root(self._project_dir(project_id) / "manifest.json")

    def _runs_dir(self, project_id: str) -> Path:
        return self._ensure_under_root(self._project_dir(project_id) / "runs")

    def _run_path(self, project_id: str, run_id: str) -> Path:
        return self._ensure_under_root(self._runs_dir(project_id) / f"{run_id}.json")

    def _snapshots_dir(self, project_id: str) -> Path:
        return self._ensure_under_root(self._project_dir(project_id) / "snapshots")

    def _snapshot_path(self, project_id: str, snapshot_id: str) -> Path:
        snapshot_id = self._validate_storage_id(snapshot_id, "Snapshot")
        return self._ensure_under_root(
            self._snapshots_dir(project_id) / f"{snapshot_id}.json"
        )

    def _decisions_dir(self, project_id: str) -> Path:
        return self._ensure_under_root(self._project_dir(project_id) / "decisions")

    def _decision_path(self, project_id: str, decision_id: str) -> Path:
        decision_id = self._validate_storage_id(decision_id, "Decision")
        return self._ensure_under_root(
            self._decisions_dir(project_id) / f"{decision_id}.json"
        )

    def _ensure_under_root(self, path: Path) -> Path:
        resolved = path.resolve(strict=False)
        resolved_root = self._root.resolve(strict=False)
        try:
            if os.name == "nt":
                _relative_windows_path_for_containment(
                    PureWindowsPath(resolved),
                    PureWindowsPath(resolved_root),
                )
            else:
                resolved.relative_to(resolved_root)
        except ValueError as exc:
            raise StorageValidationError(
                "Storage path escaped the approved root; check the storage "
                "identifier and retry."
            ) from exc
        return resolved

    def _atomic_write(
        self,
        target: Path,
        record: ProjectManifest | RunRecord | ResultSnapshot | DecisionRecord,
    ) -> None:
        target = self._ensure_under_root(target)
        temp_path = self._ensure_under_root(
            target.parent / f".{target.name}.{uuid.uuid4().hex}.tmp"
        )
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            payload = record.model_dump(mode="json", exclude_none=True)
            with temp_path.open("w", encoding="utf-8", newline="\n") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            temp_path.replace(target)
        except OSError as exc:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise StorageWriteError(
                "Could not write storage record; check storage permissions and retry."
            ) from exc

    def _read_json_object(
        self,
        path: Path,
        *,
        object_type: str,
        project_id: str,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        try:
            raw_payload = path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            if run_id is None:
                raise StorageNotFoundError(
                    f"Project '{project_id}' was not found; check the project ID "
                    "and explicit storage root."
                ) from exc
            raise StorageNotFoundError(
                f"Run '{run_id}' for project '{project_id}' was not found; check "
                "the run ID and explicit storage root."
            ) from exc
        except OSError as exc:
            raise StorageValidationError(
                f"Could not read {object_type} for project '{project_id}'; check "
                "storage permissions and retry."
            ) from exc

        try:
            payload = json.loads(raw_payload)
        except json.JSONDecodeError as exc:
            if run_id is None:
                raise StorageValidationError(
                    f"Project manifest for project '{project_id}' is malformed; "
                    "restore or recreate the project record."
                ) from exc
            raise StorageValidationError(
                f"Run record '{run_id}' for project '{project_id}' is malformed; "
                "restore or recreate the run record."
            ) from exc

        if not isinstance(payload, dict):
            if run_id is None:
                raise StorageValidationError(
                    f"Project manifest for project '{project_id}' is invalid; "
                    "restore or recreate the project record."
                )
            raise StorageValidationError(
                f"Run record '{run_id}' for project '{project_id}' is invalid; "
                "restore or recreate the run record."
            )
        return payload

    def _storage_version(
        self,
        payload: dict[str, Any],
        *,
        version_field: str,
        object_type: str,
        project_id: str,
        run_id: str | None = None,
    ) -> int:
        version = payload.get(version_field)
        if not isinstance(version, int):
            if run_id is None:
                raise StorageValidationError(
                    f"Project manifest for project '{project_id}' is missing a "
                    "valid storage version."
                )
            raise StorageValidationError(
                f"Run record '{run_id}' for project '{project_id}' is missing a "
                "valid storage version."
            )
        current_version = (
            CURRENT_MANIFEST_VERSION
            if object_type == "project manifest"
            else CURRENT_RUN_VERSION
        )
        if version > current_version:
            if run_id is None:
                raise StorageVersionError(
                    f"Project manifest for project '{project_id}' uses unsupported "
                    "future storage version; update the application before reading it."
                )
            raise StorageVersionError(
                f"Run record '{run_id}' for project '{project_id}' uses unsupported "
                "future storage version; update the application before reading it."
            )
        return version

    def _require_private_version(
        self,
        payload: dict[str, Any],
        *,
        version_field: str,
        current_version: int,
        object_type: str,
    ) -> None:
        version = payload.get(version_field)
        if not isinstance(version, int):
            raise StorageValidationError(
                f"Saved {object_type} is missing a valid private version."
            )
        if version != current_version:
            raise StorageVersionError(
                f"Saved {object_type} uses an unsupported private version."
            )

    def _copy_manifest(
        self,
        manifest: ProjectManifest,
        *,
        runs: tuple[str, ...],
        updated_at: datetime,
    ) -> ProjectManifest:
        return ProjectManifest.model_validate(
            manifest.model_dump()
            | {
                "runs": runs,
                "updated_at": updated_at,
            }
        )

    def _validate_storage_id(self, value: str, label: str) -> str:
        if _STORAGE_ID_PATTERN.fullmatch(value) is None:
            raise StorageValidationError(
                f"{label} ID is invalid; use letters, numbers, dots, "
                "underscores, or hyphens."
            )
        return value
