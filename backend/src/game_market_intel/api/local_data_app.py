"""Explicit local-only read/delete access to retained Project/D1 records.

This separate maintenance factory never mounts research, upload or capture routes.
Bind it to loopback only. It is not a hosted or authenticated product entry.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from game_market_intel.api.project_records import (
    decision_context_data,
    delete_project_data,
    list_projects_data,
    show_project_data,
)
from game_market_intel.services.projects import ProjectPersistenceService
from game_market_intel.storage import (
    DecisionContinuityNotFoundError,
    StorageNotFoundError,
    StorageValidationError,
    StorageVersionError,
    StorageWriteError,
)

LOCAL_DATA_CAPABILITIES = (
    "project_list",
    "project_show",
    "project_decision_context_read",
    "project_delete",
)
LOCAL_DATA_OPERATIONS = (
    ("GET", "/api/health"),
    ("GET", "/api/projects"),
    ("GET", "/api/projects/{project_id}"),
    ("GET", "/api/projects/{project_id}/runs/{run_id}/decision-context"),
    ("DELETE", "/api/projects/{project_id}"),
)


def create_local_data_app(*, storage_root: Path | None = None) -> FastAPI:
    """Use an explicit root; no default path, startup scan or provider settings."""
    configured_root = storage_root
    if configured_root is None:
        raw_root = os.environ.get("GMI_PROJECT_STORAGE_ROOT", "").strip()
        configured_root = Path(raw_root) if raw_root else None
    backend = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def reply(
        data: dict[str, Any] | None = None,
        *,
        status: int = 200,
        message: str | None = None,
        category: str = "project_record",
        field: str | None = None,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status,
            content={
                "data": data,
                "warnings": [],
                "errors": (
                    [{"category": category, "message": message, "field": field}]
                    if message is not None
                    else []
                ),
            },
            headers={"Cache-Control": "no-store"},
        )

    @backend.exception_handler(Exception)
    async def unexpected_error(_request: Request, _error: Exception) -> JSONResponse:
        return reply(
            status=500,
            category="internal_error",
            message="An unexpected internal error occurred.",
        )

    def execute(
        operation: Callable[[ProjectPersistenceService], dict[str, Any]],
        *,
        field: str | None = None,
    ) -> JSONResponse:
        if configured_root is None:
            return reply(
                status=503,
                category="persistence_root",
                message=(
                    "Project Records requires restarting the local backend with an "
                    "explicit project storage root."
                ),
            )
        try:
            return reply(operation(ProjectPersistenceService(configured_root)))
        except DecisionContinuityNotFoundError:
            return reply(
                status=404,
                message="No saved decision context is available for this run.",
                field=field,
            )
        except StorageNotFoundError:
            return reply(
                status=404,
                message="The requested project record was not found.",
                field=field,
            )
        except (StorageValidationError, StorageVersionError):
            return reply(
                status=422,
                message="The requested project record is invalid or unsupported.",
                field=field,
            )
        except StorageWriteError:
            return reply(
                status=500,
                message="The project record could not be deleted safely.",
                field=field,
            )

    @backend.get("/api/health")
    def health() -> JSONResponse:
        return reply(
            {
                "status": "ok",
                "runtime": "local-only",
                "capabilities": list(LOCAL_DATA_CAPABILITIES),
            }
        )

    @backend.get("/api/projects")
    def list_projects() -> JSONResponse:
        return execute(list_projects_data)

    @backend.get("/api/projects/{project_id}")
    def show_project(project_id: str) -> JSONResponse:
        return execute(
            lambda service: show_project_data(service, project_id),
            field="project_id",
        )

    @backend.get("/api/projects/{project_id}/runs/{run_id}/decision-context")
    def show_decision_context(project_id: str, run_id: str) -> JSONResponse:
        return execute(
            lambda service: decision_context_data(service, project_id, run_id)
        )

    @backend.delete("/api/projects/{project_id}")
    def delete_project(project_id: str) -> JSONResponse:
        return execute(
            lambda service: delete_project_data(service, project_id),
            field="project_id",
        )

    return backend
