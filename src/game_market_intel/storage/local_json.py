"""Reference-only local filesystem JSON storage."""

from __future__ import annotations

import json
import os
import re
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from game_market_intel.storage.errors import (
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


class LocalJsonStorage:
    """Store project manifests and run records under one explicit local root."""

    def __init__(self, storage_root: Path) -> None:
        self._root = Path(storage_root).expanduser().resolve(strict=False)
        self._projects_root = self._root / "projects"

    def create_project(self, manifest: ProjectManifest) -> ProjectManifest:
        project_id = self._validate_storage_id(manifest.project_id, "Project")
        manifest_path = self._manifest_path(project_id)
        if manifest_path.exists():
            raise StorageValidationError(
                f"Project '{project_id}' already exists; delete it before creating "
                "a replacement."
            )
        self._atomic_write(manifest_path, manifest)
        return self.read_project(project_id)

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
        project_id = self._validate_storage_id(project_id, "Project")
        project_dir = self._project_dir(project_id)
        if not self._manifest_path(project_id).exists():
            raise StorageNotFoundError(
                f"Project '{project_id}' was not found; create the project before "
                "reading or deleting it."
            )
        try:
            shutil.rmtree(project_dir)
        except OSError as exc:
            raise StorageWriteError(
                f"Could not delete project '{project_id}'; check storage "
                "permissions and retry."
            ) from exc

    def list_projects(self) -> tuple[ProjectManifest, ...]:
        if not self._projects_root.exists():
            return ()
        manifests = [
            self.read_project(manifest_path.parent.name)
            for manifest_path in sorted(self._projects_root.glob("*/manifest.json"))
        ]
        return tuple(manifests)

    def add_run(self, project_id: str, run_record: RunRecord) -> RunRecord:
        project_id = self._validate_storage_id(project_id, "Project")
        if run_record.project_id != project_id:
            raise StorageValidationError(
                f"Run '{run_record.run_id}' belongs to a different project; use the "
                "matching project ID."
            )
        manifest = self.read_project(project_id)
        reference_ids = {
            reference.reference_id for reference in manifest.input_references
        }
        unknown_references = sorted(set(run_record.input_reference_ids) - reference_ids)
        if unknown_references:
            raise StorageValidationError(
                f"Run '{run_record.run_id}' references unknown input records; add "
                "the input references before storing the run."
            )
        if (
            run_record.run_id in manifest.runs
            or self._run_path(project_id, run_record.run_id).exists()
        ):
            raise StorageValidationError(
                f"Run '{run_record.run_id}' already exists for project '{project_id}'."
            )

        self._atomic_write(self._run_path(project_id, run_record.run_id), run_record)
        updated_manifest = self._copy_manifest(
            manifest,
            runs=(*manifest.runs, run_record.run_id),
            updated_at=run_record.created_at,
        )
        self._atomic_write(self._manifest_path(project_id), updated_manifest)
        return self.read_run(project_id, run_record.run_id)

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

    def delete_run(self, project_id: str, run_id: str) -> ProjectManifest:
        project_id = self._validate_storage_id(project_id, "Project")
        run_id = self._validate_storage_id(run_id, "Run")
        manifest = self.read_project(project_id)
        run_path = self._run_path(project_id, run_id)
        if not run_path.exists():
            raise StorageNotFoundError(
                f"Run '{run_id}' for project '{project_id}' was not found; rerun "
                "the analysis or remove the stale run reference."
            )
        try:
            run_path.unlink()
        except OSError as exc:
            raise StorageWriteError(
                f"Could not delete run '{run_id}' for project '{project_id}'; "
                "check storage permissions and retry."
            ) from exc

        updated_manifest = self._copy_manifest(
            manifest,
            runs=tuple(run for run in manifest.runs if run != run_id),
            updated_at=datetime.now(UTC),
        )
        self._atomic_write(self._manifest_path(project_id), updated_manifest)
        return self.read_project(project_id)

    def _project_dir(self, project_id: str) -> Path:
        return self._ensure_under_root(self._projects_root / project_id)

    def _manifest_path(self, project_id: str) -> Path:
        return self._ensure_under_root(self._project_dir(project_id) / "manifest.json")

    def _runs_dir(self, project_id: str) -> Path:
        return self._ensure_under_root(self._project_dir(project_id) / "runs")

    def _run_path(self, project_id: str, run_id: str) -> Path:
        return self._ensure_under_root(self._runs_dir(project_id) / f"{run_id}.json")

    def _ensure_under_root(self, path: Path) -> Path:
        resolved = path.resolve(strict=False)
        try:
            resolved.relative_to(self._root)
        except ValueError as exc:
            raise StorageValidationError(
                "Storage path escaped the approved root; check the storage "
                "identifier and retry."
            ) from exc
        return resolved

    def _atomic_write(self, target: Path, record: ProjectManifest | RunRecord) -> None:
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
                    f"Project '{project_id}' was not found; create the project "
                    "before reading or deleting it."
                ) from exc
            raise StorageNotFoundError(
                f"Run '{run_id}' for project '{project_id}' was not found; rerun "
                "the analysis or remove the stale run reference."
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
