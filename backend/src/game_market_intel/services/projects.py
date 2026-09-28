"""Internal project persistence service over local JSON storage."""

from __future__ import annotations

from pathlib import Path

from game_market_intel.storage import (
    DecisionRecord,
    LocalJsonStorage,
    ProjectManifest,
    ResultSnapshot,
    RunRecord,
)


class ProjectPersistenceService:
    """Application-level facade for storage-internal project records."""

    def __init__(self, storage_root: Path) -> None:
        self._storage = LocalJsonStorage(storage_root)

    def read_project(self, project_id: str) -> ProjectManifest:
        """Read a storage-internal project manifest."""

        return self._storage.read_project(project_id)

    def list_projects(self) -> tuple[ProjectManifest, ...]:
        """List storage-internal project manifests."""

        return self._storage.list_projects()

    def delete_project(self, project_id: str) -> None:
        """Delete a storage-internal project and its storage-owned run records."""

        self._storage.delete_project(project_id)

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
