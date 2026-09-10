"""Offline contract tests for backend Project Records list/show/delete."""

from __future__ import annotations

import json
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import Condition, Event
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from httpx2 import Response
from pytest import MonkeyPatch

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings, load_settings
from game_market_intel.services.projects import (
    ProjectContextRequest,
    ProjectInputReferenceRequest,
    ProjectPersistenceService,
    ProjectRunRequest,
)
from game_market_intel.storage import (
    CustomInputReviewMetadata,
    LocalJsonStorage,
    SafeAnalysisTrace,
    SourceLabelCoverage,
    StorageWriteError,
)


def _timestamp(hour: int) -> datetime:
    return datetime(2026, 7, 12, hour, 0, tzinfo=UTC)


def _client(storage_root: Path | None = None) -> TestClient:
    return TestClient(
        create_app(
            surface="legacy_workbench",
            settings=AppSettings(
                provider="mock",
                project_storage_root=storage_root,
            ),
        )
    )


def _trace() -> SafeAnalysisTrace:
    return SafeAnalysisTrace(
        generated_at=_timestamp(10),
        provider="mock",
        model="deterministic-mock-v1",
        prompt_version="mock-competitor-summary-v1",
        feedback_analyzer_version="deterministic-keyword-rules-v1",
        opportunity_risk_analyzer_version="deterministic-opportunity-risk-rules-v1",
        recommendation_candidate_analyzer_version=(
            "deterministic-recommendation-candidate-rules-v1"
        ),
        executive_snapshot_analyzer_version="deterministic-executive-snapshot-v1",
    )


def _review_metadata() -> CustomInputReviewMetadata:
    return CustomInputReviewMetadata(
        competitor_input_kind="CSV",
        feedback_input_kind="TXT",
        competitor_record_count=2,
        feedback_record_count=4,
        required_competitor_columns_present=("name", "genre", "platforms"),
        required_competitor_columns_missing=(),
        competitor_source_type_status="not_supplied",
        competitor_source_label_coverage=SourceLabelCoverage(
            present_count=2,
            total_count=2,
        ),
        feedback_source_metadata_columns_present=(),
        feedback_source_metadata_status="not_applicable_for_txt",
        feedback_source_label_coverage=SourceLabelCoverage(
            present_count=4,
            total_count=4,
        ),
        supplied_project_context_fields=("Target market", "Platforms"),
        missing_project_context_fields=("Genre",),
    )


def _seed_project(
    storage_root: Path,
    *,
    project_id: str = "project-alpha",
    include_review: bool = True,
) -> ProjectPersistenceService:
    service = ProjectPersistenceService(storage_root)
    service.create_project(
        project_id=project_id,
        title="Project Alpha",
        created_at=_timestamp(9),
        context=ProjectContextRequest(
            target_market="North America",
            platforms=("PC", "Nintendo Switch"),
            genre="Action roguelike",
            audience="Players who value replayable combat",
            business_question="Which positioning signals should be reviewed?",
        ),
        input_references=(
            ProjectInputReferenceRequest(
                reference_id="competitors",
                kind="competitor_csv",
                display_label="Competitor CSV upload",
                storage_internal_reference="private/competitors.csv",
                last_known_safe_metadata={"extension": ".csv"},
            ),
            ProjectInputReferenceRequest(
                reference_id="feedback",
                kind="feedback_txt",
                display_label="Player feedback TXT upload",
                storage_internal_reference="private/player_feedback.txt",
                last_known_safe_metadata={"extension": ".txt"},
            ),
        ),
    )
    service.add_run(
        project_id,
        ProjectRunRequest(
            run_id="run-001",
            created_at=_timestamp(10),
            input_reference_ids=("competitors", "feedback"),
            provider_mode="offline",
            public_json_schema_version="3c.3",
            safe_analysis_trace=_trace(),
            input_review_metadata=_review_metadata() if include_review else None,
        ),
    )
    return service


def _payload(response: Response) -> dict[str, Any]:
    payload = response.json()
    assert isinstance(payload, dict)
    assert set(payload) == {"data", "warnings", "errors"}
    return cast(dict[str, Any], payload)


def _create_request(
    *,
    capture_id: str = "12345678-1234-4234-8234-123456789abc",
    title: str = "Completed Hades run",
) -> dict[str, Any]:
    return {
        "capture_id": capture_id,
        "title": title,
        "context": {
            "target_market": "North America",
            "platforms": ["PC", "Nintendo Switch"],
            "genre": "Action roguelike",
            "audience": "Players who value replayable combat",
            "business_question": "Which positioning signals should be reviewed?",
        },
        "competitor_display_label": "competitors.csv",
        "feedback_display_label": "feedback.txt",
        "feedback_kind": "feedback_txt",
        "input_review_metadata": _review_metadata().model_dump(mode="json"),
        "run_metadata": {
            "provider_mode": "offline",
            "public_json_schema_version": "3c.3",
            "safe_analysis_trace": _trace().model_dump(mode="json"),
        },
    }


_CONCURRENCY_TIMEOUT_SECONDS = 60.0
_MAX_DIAGNOSTIC_BODY_CHARS = 1000


@dataclass
class _ConcurrentWorkerOutcome:
    label: str
    response_status: int | None = None
    response_body: str | None = None
    exception: str | None = None


class _ConcurrentPublicationHarness:
    def __init__(
        self,
        root: Path,
        worker_labels: tuple[str, str],
    ) -> None:
        self._root = root
        self._condition = Condition()
        self._start_event = Event()
        self._release_event = Event()
        self._ready_count = 0
        self._worker_outcomes = [
            _ConcurrentWorkerOutcome(label=label) for label in worker_labels
        ]
        self._seen_publications: set[Path] = set()
        self._publication_arrivals: list[tuple[str, str]] = []
        self._staging_coexisted = False

    def post(self, index: int, request: dict[str, Any]) -> Any:
        try:
            with _client(self._root) as client:
                with self._condition:
                    self._ready_count += 1
                    self._condition.notify_all()
                self._start_event.wait()
                response = client.post("/api/projects", json=request)
        except BaseException as exc:
            with self._condition:
                self._worker_outcomes[index].exception = type(exc).__name__
                self._condition.notify_all()
            raise
        with self._condition:
            outcome = self._worker_outcomes[index]
            outcome.response_status = response.status_code
            outcome.response_body = self._bounded_response_body(response)
            self._condition.notify_all()
        return response

    def wait_for_workers_ready(self) -> bool:
        with self._condition:
            self._condition.wait_for(
                lambda: (
                    self._ready_count == 2
                    or any(outcome.exception for outcome in self._worker_outcomes)
                ),
                timeout=_CONCURRENCY_TIMEOUT_SECONDS,
            )
            return self._ready_count == 2

    def release_start(self) -> None:
        self._start_event.set()

    def wait_for_publication_arrivals(self) -> bool:
        with self._condition:
            self._condition.wait_for(
                lambda: (
                    len(self._publication_arrivals) == 2
                    or any(
                        outcome.response_status is not None or outcome.exception
                        for outcome in self._worker_outcomes
                    )
                ),
                timeout=_CONCURRENCY_TIMEOUT_SECONDS,
            )
            return len(self._publication_arrivals) == 2

    def record_publication(self, source: Path, target: Path) -> None:
        with self._condition:
            if source not in self._seen_publications:
                self._seen_publications.add(source)
                ordinal = len(self._publication_arrivals) + 1
                self._publication_arrivals.append(
                    (
                        f".transactions/staging-{ordinal}",
                        f"projects/{target.name}",
                    )
                )
                if len(self._seen_publications) == 2:
                    self._staging_coexisted = all(
                        staging.exists() for staging in self._seen_publications
                    )
                self._condition.notify_all()
        self._release_event.wait()

    def publication_snapshot(self) -> tuple[int, bool, tuple[str, ...]]:
        with self._condition:
            return (
                len(self._publication_arrivals),
                self._staging_coexisted,
                tuple(sorted(path.name for path in self._seen_publications)),
            )

    def release_all(self) -> None:
        self._start_event.set()
        self._release_event.set()
        with self._condition:
            self._condition.notify_all()

    def diagnostics(self) -> str:
        with self._condition:
            workers = tuple(
                (
                    f"{outcome.label}: status={outcome.response_status}, "
                    f"body={outcome.response_body!r}, "
                    f"exception={outcome.exception!r}"
                )
                for outcome in self._worker_outcomes
            )
            ready_count = self._ready_count
            publication_arrivals = tuple(self._publication_arrivals)
            staging_coexisted = self._staging_coexisted
            release_set = self._release_event.is_set()
        transaction_root = self._root / ".transactions"
        transaction_residue = (
            len(list(transaction_root.iterdir())) if transaction_root.exists() else 0
        )
        projects_root = self._root / "projects"
        visible_projects = (
            len([path for path in projects_root.iterdir() if path.is_dir()])
            if projects_root.exists()
            else 0
        )
        return (
            f"ready_count={ready_count}; workers={workers}; "
            f"publication_arrivals={publication_arrivals}; "
            f"staging_coexisted={staging_coexisted}; "
            f"release_event_set={release_set}; "
            f"visible_projects={visible_projects}; "
            f"visible_manifests={len(list(self._root.rglob('manifest.json')))}; "
            f"visible_runs={len(list(self._root.rglob('runs/*.json')))}; "
            f"temporary_files={len(list(self._root.rglob('*.tmp')))}; "
            f"transaction_residue={transaction_residue}"
        )

    def _bounded_response_body(self, response: Any) -> str:
        try:
            rendered = json.dumps(response.json(), sort_keys=True)
        except (TypeError, ValueError):
            rendered = "<non-json response>"
        return rendered[:_MAX_DIAGNOSTIC_BODY_CHARS]


def _synchronize_project_publication(
    root: Path,
    monkeypatch: MonkeyPatch,
    worker_labels: tuple[str, str],
) -> _ConcurrentPublicationHarness:
    synchronizer = _ConcurrentPublicationHarness(root, worker_labels)
    original_replace = Path.replace

    def synchronized_replace(source: Path, target: Path) -> Path:
        if (
            source.parent.name == ".transactions"
            and target.parent.name == "projects"
            and source.name.startswith(".project-")
            and source.name.endswith(".tmp")
            and target.name.startswith("project-")
        ):
            try:
                qualifies = source.parent.parent.samefile(
                    root
                ) and target.parent.samefile(root / "projects")
            except OSError:
                qualifies = False
            if qualifies:
                synchronizer.record_publication(source, target)
        return original_replace(source, target)

    monkeypatch.setattr(Path, "replace", synchronized_replace)
    return synchronizer


def _post_concurrently(
    requests: tuple[dict[str, Any], dict[str, Any]],
    synchronizer: _ConcurrentPublicationHarness,
    *,
    expected_statuses: tuple[int, int],
) -> tuple[Any, Any]:
    executor = ThreadPoolExecutor(max_workers=2)
    futures = tuple(
        executor.submit(synchronizer.post, index, request)
        for index, request in enumerate(requests)
    )
    timed_out: set[Future[Any]] = set()
    still_pending: set[Future[Any]] = set()
    try:
        both_ready = synchronizer.wait_for_workers_ready()
        if both_ready:
            synchronizer.release_start()
            both_publications_arrived = synchronizer.wait_for_publication_arrivals()
        else:
            both_publications_arrived = False
        synchronizer.release_all()

        _, pending = wait(
            futures,
            timeout=_CONCURRENCY_TIMEOUT_SECONDS,
        )
        timed_out = set(pending)
        if timed_out:
            synchronizer.release_all()
            _, still_pending = wait(
                timed_out,
                timeout=_CONCURRENCY_TIMEOUT_SECONDS,
            )

        diagnostics = synchronizer.diagnostics()
        exceptions = tuple(
            future.exception()
            for future in futures
            if future.done() and not future.cancelled()
        )
        cancelled = any(future.cancelled() for future in futures)

        if not both_ready:
            pytest.fail(
                f"Concurrency setup failed before both requests started; {diagnostics}",
                pytrace=False,
            )
        if not both_publications_arrived:
            pytest.fail(
                "Concurrency setup failed before both final publication calls "
                f"arrived; {diagnostics}",
                pytrace=False,
            )
        if (
            timed_out
            or cancelled
            or any(exception is not None for exception in exceptions)
        ):
            pytest.fail(
                "A worker failed after both final publication calls were released; "
                f"{diagnostics}",
                pytrace=False,
            )

        responses = (futures[0].result(), futures[1].result())
        actual_statuses = tuple(sorted(response.status_code for response in responses))
        if actual_statuses != tuple(sorted(expected_statuses)):
            pytest.fail(
                "Production result mismatch after both final publication calls "
                f"arrived and were released; expected={expected_statuses}, "
                f"actual={actual_statuses}; {diagnostics}",
                pytrace=False,
            )
        return responses
    finally:
        synchronizer.release_all()
        executor.shutdown(
            wait=not still_pending,
            cancel_futures=True,
        )


def _assert_one_complete_capture(
    root: Path,
    diagnostics: str,
) -> tuple[str, str]:
    service = ProjectPersistenceService(root)
    projects = service.list_projects()
    assert len(projects) == 1, diagnostics
    runs = service.list_runs(projects[0].project_id)
    assert len(runs) == 1, diagnostics
    assert runs[0].project_id == projects[0].project_id, diagnostics
    assert projects[0].runs == (runs[0].run_id,), diagnostics
    assert len(list(root.rglob("manifest.json"))) == 1, diagnostics
    assert len(list(root.rglob("runs/*.json"))) == 1, diagnostics
    assert list(root.rglob("*.tmp")) == [], diagnostics
    transaction_root = root / ".transactions"
    assert not transaction_root.exists() or list(transaction_root.iterdir()) == [], (
        diagnostics
    )
    return projects[0].project_id, runs[0].run_id


def _assert_private_distinct_staging(
    root: Path,
    responses: tuple[Any, Any],
    synchronizer: _ConcurrentPublicationHarness,
    diagnostics: str,
) -> None:
    publication_count, staging_coexisted, staging_names = (
        synchronizer.publication_snapshot()
    )
    assert publication_count == 2, diagnostics
    assert staging_coexisted, diagnostics
    assert len(staging_names) == 2, diagnostics
    metadata_paths = tuple(root.rglob("manifest.json")) + tuple(
        root.rglob("runs/*.json")
    )
    serialized = "".join(response.text for response in responses) + "".join(
        path.read_text(encoding="utf-8") for path in metadata_paths
    )
    assert all(staging_name not in serialized for staging_name in staging_names), (
        diagnostics
    )


def test_app_creation_and_blank_setting_leave_project_root_unconfigured(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setenv("GMI_PROJECT_STORAGE_ROOT", "   ")
    settings = load_settings(env_file=None)
    assert settings.project_storage_root is None

    response = TestClient(
        create_app(settings=settings, surface="legacy_workbench")
    ).get("/api/projects")
    assert response.status_code == 503
    payload = _payload(response)
    assert payload["data"] is None
    assert payload["errors"] == [
        {
            "category": "persistence_root",
            "message": (
                "Project Records requires restarting the local backend with an "
                "explicit project storage root."
            ),
            "field": None,
        }
    ]
    assert "C:\\" not in response.text
    assert "/Users/" not in response.text


def test_configured_empty_root_returns_empty_project_list(tmp_path: Path) -> None:
    response = _client(tmp_path / "records").get("/api/projects")
    assert response.status_code == 200
    assert _payload(response)["data"] == {
        "operation": "project_list",
        "projects": [],
    }


def test_list_and_show_return_only_explicit_display_safe_views(
    tmp_path: Path,
) -> None:
    root = tmp_path / "private-storage-root"
    _seed_project(root)

    list_response = _client(root).get("/api/projects")
    assert list_response.status_code == 200
    list_data = _payload(list_response)["data"]
    assert list_data["operation"] == "project_list"
    assert list_data["projects"] == [
        {
            "project_id": "project-alpha",
            "title": "Project Alpha",
            "created_at": "2026-07-12T09:00:00Z",
            "updated_at": "2026-07-12T10:00:00Z",
            "run_count": 1,
        }
    ]

    show_response = _client(root).get("/api/projects/project-alpha")
    assert show_response.status_code == 200
    data = _payload(show_response)["data"]
    assert data["operation"] == "project_show"
    project = data["project"]
    assert project["context"] == {
        "target_market": "North America",
        "platforms": ["PC", "Nintendo Switch"],
        "genre": "Action roguelike",
        "audience": "Players who value replayable combat",
        "business_question": "Which positioning signals should be reviewed?",
    }
    assert project["inputs"] == [
        {
            "reference_id": "competitors",
            "kind": "competitor_csv",
            "display_label": "Competitor CSV upload",
            "last_known_safe_metadata": {"extension": ".csv"},
        },
        {
            "reference_id": "feedback",
            "kind": "feedback_txt",
            "display_label": "Player feedback TXT upload",
            "last_known_safe_metadata": {"extension": ".txt"},
        },
    ]
    assert project["runs"][0] == {
        "run_id": "run-001",
        "created_at": "2026-07-12T10:00:00Z",
        "provider_mode": "offline",
        "public_json_schema_version": "3c.3",
        "provider": "mock",
        "model": "deterministic-mock-v1",
        "prompt_version": "mock-competitor-summary-v1",
        "decision_continuity_available": False,
        "input_review_metadata": {
            "competitor_input_kind": "CSV",
            "feedback_input_kind": "TXT",
            "competitor_record_count": 2,
            "feedback_record_count": 4,
            "required_competitor_columns_present": ["name", "genre", "platforms"],
            "required_competitor_columns_missing": [],
            "competitor_source_type_status": "not_supplied",
            "competitor_source_label_coverage": {"present_count": 2, "total_count": 2},
            "feedback_source_metadata_columns_present": [],
            "feedback_source_metadata_status": "not_applicable_for_txt",
            "feedback_source_label_coverage": {"present_count": 4, "total_count": 4},
            "supplied_project_context_fields": ["Target market", "Platforms"],
            "missing_project_context_fields": ["Genre"],
        },
    }
    serialized = json.dumps(data, sort_keys=True)
    for forbidden in (
        str(root),
        "storage_internal_reference",
        "private/competitors.csv",
        "raw_input",
        "rendered_markdown",
        "json_export",
        "generated_snapshot",
        "connector",
        "run_history",
        "OPENAI_API_KEY",
    ):
        assert forbidden not in serialized


def test_older_run_without_input_review_metadata_returns_null(tmp_path: Path) -> None:
    root = tmp_path / "records"
    _seed_project(root, include_review=False)
    data = _payload(_client(root).get("/api/projects/project-alpha"))["data"]
    assert data["project"]["runs"][0]["input_review_metadata"] is None


def test_invalid_missing_malformed_and_future_records_are_controlled(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    _seed_project(root)
    client = _client(root)

    invalid = client.get("/api/projects/not!valid")
    assert invalid.status_code == 422
    assert _payload(invalid)["errors"][0] == {
        "category": "project_record",
        "message": "The requested project record is invalid or unsupported.",
        "field": "project_id",
    }

    missing = client.get("/api/projects/project-missing")
    assert missing.status_code == 404
    assert _payload(missing)["errors"][0]["category"] == "project_record"

    manifest_path = root / "projects" / "project-alpha" / "manifest.json"
    manifest_path.write_text("not json", encoding="utf-8")
    malformed = client.get("/api/projects/project-alpha")
    assert malformed.status_code == 422
    assert str(root) not in malformed.text

    _seed_project(root, project_id="project-future")
    future_path = root / "projects" / "project-future" / "manifest.json"
    payload = json.loads(future_path.read_text(encoding="utf-8"))
    payload["manifest_version"] = 999
    future_path.write_text(json.dumps(payload), encoding="utf-8")
    future = client.get("/api/projects/project-future")
    assert future.status_code == 422
    assert _payload(future)["errors"][0]["category"] == "project_record"


def test_unsafe_saved_display_metadata_is_rejected_without_leakage(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    service = ProjectPersistenceService(root)
    service.create_project(
        project_id="project-unsafe",
        title="Unsafe metadata fixture",
        input_references=(
            ProjectInputReferenceRequest(
                reference_id="competitors",
                kind="competitor_csv",
                display_label="Competitor input",
                storage_internal_reference="inputs/competitors.csv",
                last_known_safe_metadata={"filename": "C:\\private\\competitors.csv"},
            ),
        ),
    )

    response = _client(root).get("/api/projects/project-unsafe")
    assert response.status_code == 422
    assert "C:\\private" not in response.text
    assert _payload(response)["errors"][0]["category"] == "project_record"


def test_delete_removes_only_storage_owned_records_and_not_original_inputs(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    competitor = tmp_path / "original-competitors.csv"
    feedback = tmp_path / "original-feedback.txt"
    competitor.write_text("name,genre\nA,Action\n", encoding="utf-8")
    feedback.write_text("keep me", encoding="utf-8")
    _seed_project(root)

    response = _client(root).delete("/api/projects/project-alpha")
    assert response.status_code == 200
    assert _payload(response)["data"] == {
        "operation": "project_delete",
        "project_id": "project-alpha",
        "deleted": True,
        "deleted_scope": "storage_owned_project_run_and_decision_context_records",
    }
    assert competitor.read_text(encoding="utf-8").startswith("name,genre")
    assert feedback.read_text(encoding="utf-8") == "keep me"
    assert ProjectPersistenceService(root).list_projects() == ()


def test_delete_not_found_and_write_failure_are_safe(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    root = tmp_path / "records"
    missing = _client(root).delete("/api/projects/project-missing")
    assert missing.status_code == 404
    assert _payload(missing)["errors"][0]["field"] == "project_id"

    def fail_delete(_service: ProjectPersistenceService, _project_id: str) -> None:
        raise StorageWriteError(f"private root: {root}")

    monkeypatch.setattr(ProjectPersistenceService, "delete_project", fail_delete)
    failed = _client(root).delete("/api/projects/project-alpha")
    assert failed.status_code == 500
    assert str(root) not in failed.text
    assert _payload(failed)["errors"][0] == {
        "category": "project_record",
        "message": "The project record could not be deleted safely.",
        "field": "project_id",
    }


def test_create_requires_configured_root() -> None:
    response = _client().post("/api/projects", json=_create_request())

    assert response.status_code == 503
    payload = _payload(response)
    assert payload["data"] is None
    assert payload["errors"][0]["category"] == "persistence_root"
    assert "storage root" in payload["errors"][0]["message"].lower()


def test_create_is_metadata_only_visible_and_exactly_idempotent(
    tmp_path: Path,
) -> None:
    root = tmp_path / "private-storage-root"
    original_competitors = tmp_path / "competitors.csv"
    original_feedback = tmp_path / "feedback.txt"
    original_competitors.write_text("PRIVATE COMPETITOR ROWS", encoding="utf-8")
    original_feedback.write_text("PRIVATE FEEDBACK EXCERPTS", encoding="utf-8")
    client = _client(root)
    request = _create_request()

    created_response = client.post("/api/projects", json=request)

    assert created_response.status_code == 200
    created_data = _payload(created_response)["data"]
    assert created_data["operation"] == "project_create"
    assert created_data["created"] is True
    assert created_data["idempotent_replay"] is False
    assert created_data["retention"] == "metadata_only"
    assert created_data["project"]["run_count"] == 1
    project_id = created_data["project"]["project_id"]
    assert project_id.startswith("project-")

    replay_data = _payload(client.post("/api/projects", json=request))["data"]
    assert replay_data["project"] == created_data["project"]
    assert replay_data["created"] is False
    assert replay_data["idempotent_replay"] is True

    list_data = _payload(client.get("/api/projects"))["data"]
    assert list_data["projects"] == [created_data["project"]]
    show_data = _payload(client.get(f"/api/projects/{project_id}"))["data"]
    project = show_data["project"]
    assert len(project["runs"]) == 1
    assert [item["display_label"] for item in project["inputs"]] == [
        "competitors.csv",
        "feedback.txt",
    ]
    assert project["context"]["platforms"] == ["PC", "Nintendo Switch"]
    assert project["runs"][0]["public_json_schema_version"] == "3c.3"
    assert project["runs"][0]["provider"] == "mock"

    stored_paths = sorted(root.rglob("*.json"))
    assert len(stored_paths) == 2
    stored_text = "\n".join(path.read_text(encoding="utf-8") for path in stored_paths)
    response_text = created_response.text + json.dumps(show_data, sort_keys=True)
    for forbidden in (
        "PRIVATE COMPETITOR ROWS",
        "PRIVATE FEEDBACK EXCERPTS",
        "rendered_markdown",
        "json_export",
        "normalized_inputs",
        "evidence_audit",
        "source_register",
        '"executive_snapshot":',
        "raw provider",
        "storage root",
        str(root),
    ):
        assert forbidden not in stored_text
        assert forbidden not in response_text
    for private_response_field in (
        "storage_internal_reference",
        "react-upload-labels",
        "root",
        "full_path",
        "snapshot_reference",
    ):
        assert private_response_field not in response_text
    assert original_competitors.read_text(encoding="utf-8") == (
        "PRIVATE COMPETITOR ROWS"
    )
    assert original_feedback.read_text(encoding="utf-8") == (
        "PRIVATE FEEDBACK EXCERPTS"
    )


def test_concurrent_identical_capture_creates_once_then_replays(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    root = tmp_path / "records"
    synchronizer = _synchronize_project_publication(
        root,
        monkeypatch,
        ("identical A", "identical B"),
    )

    responses = _post_concurrently(
        (_create_request(), _create_request()),
        synchronizer,
        expected_statuses=(200, 200),
    )
    diagnostics = synchronizer.diagnostics()
    _assert_private_distinct_staging(root, responses, synchronizer, diagnostics)

    assert all(response.status_code != 500 for response in responses), diagnostics
    assert [response.status_code for response in responses] == [200, 200], diagnostics
    results = tuple(_payload(response)["data"] for response in responses)
    assert sorted(
        (result["created"], result["idempotent_replay"]) for result in results
    ) == [(False, True), (True, False)], diagnostics
    assert results[0]["project"] == results[1]["project"], diagnostics
    assert len({result["project"]["project_id"] for result in results}) == 1, (
        diagnostics
    )

    project_id, run_id = _assert_one_complete_capture(root, diagnostics)
    assert {result["project"]["project_id"] for result in results} == {project_id}, (
        diagnostics
    )
    visible_project = _payload(_client(root).get(f"/api/projects/{project_id}"))[
        "data"
    ]["project"]
    visible_run_ids = {item["run_id"] for item in visible_project["runs"]}
    assert visible_run_ids == {run_id}, diagnostics


def test_concurrent_conflicting_capture_creates_once_and_conflicts_once(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    root = tmp_path / "records"
    requests = (
        _create_request(title="Concurrent alpha"),
        _create_request(title="Concurrent beta"),
    )
    synchronizer = _synchronize_project_publication(
        root,
        monkeypatch,
        ("conflicting payload A", "conflicting payload B"),
    )

    responses = _post_concurrently(
        requests,
        synchronizer,
        expected_statuses=(200, 409),
    )
    diagnostics = synchronizer.diagnostics()
    _assert_private_distinct_staging(root, responses, synchronizer, diagnostics)

    assert all(response.status_code != 500 for response in responses), diagnostics
    assert sorted(response.status_code for response in responses) == [
        200,
        409,
    ], diagnostics
    created_response = next(
        response for response in responses if response.status_code == 200
    )
    conflict_response = next(
        response for response in responses if response.status_code == 409
    )
    created_data = _payload(created_response)["data"]
    assert created_data["created"] is True, diagnostics
    assert created_data["idempotent_replay"] is False, diagnostics
    assert _payload(conflict_response)["errors"] == [
        {
            "category": "project_record",
            "message": "The capture ID conflicts with different project metadata.",
            "field": "capture_id",
        }
    ], diagnostics

    project_id, run_id = _assert_one_complete_capture(root, diagnostics)
    assert created_data["project"]["project_id"] == project_id, diagnostics
    stored_project = _payload(_client(root).get(f"/api/projects/{project_id}"))["data"][
        "project"
    ]
    assert stored_project["title"] == created_data["project"]["title"], diagnostics
    assert stored_project["title"] in {
        "Concurrent alpha",
        "Concurrent beta",
    }, diagnostics
    assert [item["run_id"] for item in stored_project["runs"]] == [run_id], diagnostics


def test_duplicate_title_uses_distinct_capture_identity_and_collision_is_safe(
    tmp_path: Path,
) -> None:
    client = _client(tmp_path / "records")
    first_request = _create_request()
    second_request = _create_request(capture_id="87654321-4321-4321-8321-cba987654321")

    first = _payload(client.post("/api/projects", json=first_request))["data"]
    second = _payload(client.post("/api/projects", json=second_request))["data"]

    assert first["project"]["title"] == second["project"]["title"]
    assert first["project"]["project_id"] != second["project"]["project_id"]
    assert len(_payload(client.get("/api/projects"))["data"]["projects"]) == 2

    changed_request = _create_request(title="Changed metadata")
    conflict = client.post("/api/projects", json=changed_request)
    assert conflict.status_code == 409
    assert _payload(conflict)["errors"] == [
        {
            "category": "project_record",
            "message": "The capture ID conflicts with different project metadata.",
            "field": "capture_id",
        }
    ]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", "   "),
        ("target_market", "x" * 501),
        ("platforms", ["x" * 501]),
        ("genre", "x" * 501),
        ("audience", "x" * 501),
        ("business_question", "x" * 501),
    ],
)
def test_create_rejects_title_or_context_outside_custom_contract(
    tmp_path: Path,
    field: str,
    value: Any,
) -> None:
    root = tmp_path / "records"
    request = _create_request()
    if field == "title":
        request["title"] = value
    else:
        request["context"][field] = value

    response = _client(root).post("/api/projects", json=request)

    assert response.status_code == 422
    assert _payload(response)["data"] is None
    assert _payload(response)["errors"][0]["category"] == "project_record"
    assert list(root.rglob("*.json")) == []
    assert list(root.rglob("*.tmp")) == []


def test_create_uses_custom_blank_length_and_platform_normalization(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    request = _create_request(title="  Completed   Hades run  ")
    request["context"] = {
        "target_market": "x" * 500,
        "platforms": [" PC ", "PC", "Nintendo   Switch", "   "],
        "genre": " Action   roguelike ",
        "audience": "   ",
        "business_question": None,
    }

    created = _payload(_client(root).post("/api/projects", json=request))["data"]
    project_id = created["project"]["project_id"]
    project = _payload(_client(root).get(f"/api/projects/{project_id}"))["data"][
        "project"
    ]

    assert project["title"] == "Completed Hades run"
    assert len(project["context"]["target_market"]) == 500
    assert project["context"]["platforms"] == ["PC", "Nintendo Switch"]
    assert project["context"]["genre"] == "Action roguelike"
    assert project["context"]["audience"] == "Not supplied by custom upload"
    assert project["context"]["business_question"] == ("Not supplied by custom upload")


@pytest.mark.parametrize(
    ("provider_mode", "trace_provider"),
    [("offline", "mock"), ("online", "openai")],
)
def test_create_accepts_consistent_provider_mode_and_trace_provider(
    tmp_path: Path,
    provider_mode: str,
    trace_provider: str,
) -> None:
    request = _create_request()
    request["run_metadata"]["provider_mode"] = provider_mode
    request["run_metadata"]["safe_analysis_trace"]["provider"] = trace_provider

    response = _client(tmp_path / "records").post("/api/projects", json=request)

    assert response.status_code == 200
    data = _payload(response)["data"]
    project = _payload(
        _client(tmp_path / "records").get(
            f"/api/projects/{data['project']['project_id']}"
        )
    )["data"]["project"]
    assert project["runs"][0]["provider_mode"] == provider_mode
    assert project["runs"][0]["provider"] == trace_provider


@pytest.mark.parametrize(
    ("provider_mode", "trace_provider"),
    [("offline", "openai"), ("online", "mock")],
)
def test_create_rejects_inconsistent_provider_mode_and_trace_provider(
    tmp_path: Path,
    provider_mode: str,
    trace_provider: str,
) -> None:
    root = tmp_path / "records"
    request = _create_request()
    request["run_metadata"]["provider_mode"] = provider_mode
    request["run_metadata"]["safe_analysis_trace"]["provider"] = trace_provider

    response = _client(root).post("/api/projects", json=request)

    assert response.status_code == 422
    assert _payload(response)["data"] is None
    assert _payload(response)["errors"][0]["category"] == "project_record"
    assert list(root.rglob("*.json")) == []
    assert list(root.rglob("*.tmp")) == []


@pytest.mark.parametrize(
    "forbidden_field",
    [
        "rendered_markdown",
        "json_export",
        "normalized_inputs",
        "competitor_rows",
        "feedback_excerpts",
        "evidence_records",
        "analysis_result",
        "evidence_audit",
        "source_register",
        "executive_snapshot",
        "raw_provider_output",
        "raw_file_bytes",
        "base64_data",
        "absolute_path",
        "storage_root",
        "storage_internal_reference",
        "source_candidates",
        "source_url",
        "credentials",
        "secrets",
    ],
)
def test_create_rejects_every_unapproved_request_field_safely(
    tmp_path: Path,
    forbidden_field: str,
) -> None:
    request = _create_request()
    request[forbidden_field] = "PRIVATE_SENTINEL"

    response = _client(tmp_path / "records").post("/api/projects", json=request)

    assert response.status_code == 422
    payload = _payload(response)
    assert payload["data"] is None
    assert payload["errors"][0]["category"] == "project_record"
    assert "detail" not in response.text
    assert "PRIVATE_SENTINEL" not in response.text
    assert list((tmp_path / "records").rglob("*.json")) == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("capture_id", "not-a-uuid"),
        ("competitor_display_label", "C:\\private\\competitors.csv"),
        ("competitor_display_label", "../competitors.csv"),
        ("feedback_display_label", "https://example.test/feedback.txt"),
        ("feedback_display_label", "OPENAI_API_KEY=secret"),
    ],
)
def test_create_rejects_invalid_identity_paths_urls_and_secret_like_labels(
    tmp_path: Path,
    field: str,
    value: str,
) -> None:
    request = _create_request()
    request[field] = value

    response = _client(tmp_path / "records").post("/api/projects", json=request)

    assert response.status_code == 422
    assert _payload(response)["errors"][0]["category"] == "project_record"
    assert value not in response.text
    assert list((tmp_path / "records").rglob("*.json")) == []


@pytest.mark.parametrize("fail_on_write", [1, 2])
def test_create_write_failures_leave_no_project_run_or_transaction_orphan(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
    fail_on_write: int,
) -> None:
    root = tmp_path / "records"
    original_write = LocalJsonStorage._atomic_write
    call_count = 0

    def fail_selected_write(
        storage: LocalJsonStorage,
        target: Path,
        record: Any,
    ) -> None:
        nonlocal call_count
        call_count += 1
        if call_count == fail_on_write:
            raise StorageWriteError(f"private path: {root}")
        original_write(storage, target, record)

    monkeypatch.setattr(LocalJsonStorage, "_atomic_write", fail_selected_write)

    response = _client(root).post("/api/projects", json=_create_request())

    assert response.status_code == 500
    assert _payload(response)["errors"][0] == {
        "category": "project_record",
        "message": "The project metadata could not be saved safely.",
        "field": None,
    }
    assert str(root) not in response.text
    assert ProjectPersistenceService(root).list_projects() == ()
    assert list(root.rglob("manifest.json")) == []
    assert list(root.rglob("runs/*.json")) == []
    assert list(root.rglob("*.tmp")) == []
    assert list(root.rglob("*.json")) == []


def test_route_set_is_exactly_thirty_approved_method_path_operations(
    tmp_path: Path,
) -> None:
    app = _client(tmp_path / "records").app
    assert isinstance(app, FastAPI)
    operations: set[tuple[str, str]] = set()
    for route in app.routes:
        if isinstance(route, APIRoute) and route.path.startswith("/api/"):
            assert route.methods is not None
            operations.update((method, route.path) for method in route.methods)

    assert operations == {
        ("GET", "/api/health"),
        ("GET", "/api/examples"),
        ("POST", "/api/examples/{example_id}/run"),
        ("GET", "/api/research-report-examples"),
        ("POST", "/api/research-report-examples/{example_id}/run"),
        ("POST", "/api/research-reports/igdb-game-profile"),
        ("POST", "/api/research-reports/wikidata-game-profile"),
        ("POST", "/api/research-reports/igdb-wikidata-game-profile"),
        ("POST", "/api/research-reports/igdb-steam-store-profile"),
        ("POST", "/api/research-reports/igdb-steam-store-profile/user-page"),
        ("POST", "/api/research-reports/igdb-steam-store-player-feedback"),
        (
            "POST",
            "/api/research-reports/igdb-steam-store-player-feedback/user-page",
        ),
        ("GET", "/api/research-reports/history"),
        ("GET", "/api/research-reports/history/{report_id}"),
        ("DELETE", "/api/research-reports/history/{report_id}"),
        (
            "POST",
            "/api/research-reports/history/{report_id}/regeneration-intents",
        ),
        ("POST", "/api/research-reports/regeneration-intents/run"),
        (
            "POST",
            "/api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page",
        ),
        (
            "POST",
            "/api/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page",
        ),
        ("POST", "/api/custom/preview"),
        ("POST", "/api/custom/run"),
        ("POST", "/api/source-candidates/steam-news/fetch"),
        ("POST", "/api/game-identities/resolve"),
        ("POST", "/api/game-identities/wikidata/resolve"),
        ("POST", "/api/game-identities/matches/resolve"),
        ("GET", "/api/projects"),
        ("POST", "/api/projects"),
        ("GET", "/api/projects/{project_id}"),
        ("GET", "/api/projects/{project_id}/runs/{run_id}/decision-context"),
        ("DELETE", "/api/projects/{project_id}"),
    }
