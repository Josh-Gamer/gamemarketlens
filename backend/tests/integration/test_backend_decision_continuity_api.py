"""End-to-end API contracts for snapshot-scoped decision continuity."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from httpx2 import Response
from pytest import LogCaptureFixture

from game_market_intel.api.local_data_app import create_local_data_app
from game_market_intel.storage import decision_id_for_snapshot, snapshot_id_for_run
from tools.verification.legacy_format_fixtures import seed_continuity_fixture


def _client(root: Path) -> TestClient:
    return TestClient(create_local_data_app(storage_root=root))


def _envelope(response: Response) -> dict[str, Any]:
    payload = response.json()
    assert isinstance(payload, dict)
    assert set(payload) == {"data", "warnings", "errors"}
    return cast(dict[str, Any], payload)


def test_retained_continuity_privacy_and_explicit_read_contract(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    client = _client(root)
    project_id, _ = seed_continuity_fixture(root)

    list_payload = client.get("/api/projects").text
    detail_response = client.get(f"/api/projects/{project_id}")
    detail_payload = detail_response.text
    for private_text in (
        "preserve whitespace",
        "Combat feel as a replayability signal",
        "http",
        "feedback_evidence",
        "snapshot_id",
        "decision_id",
    ):
        assert private_text not in list_payload
        assert private_text not in detail_payload
    detail = _envelope(detail_response)["data"]["project"]
    run = detail["runs"][0]
    assert run["decision_continuity_available"] is True

    decision_response = client.get(
        f"/api/projects/{project_id}/runs/{run['run_id']}/decision-context"
    )
    assert decision_response.status_code == 200
    assert decision_response.headers["cache-control"] == "no-store"
    decision_data = _envelope(decision_response)["data"]
    assert decision_data["operation"] == "project_run_decision_context"
    assert decision_data["project"] == {
        "project_id": project_id,
        "title": "Hades",
    }
    assert decision_data["run"]["run_id"] == run["run_id"]
    assert decision_data["snapshot"]["projection_kind"] == "decision_context_v1"
    assert (
        decision_data["snapshot"]["captured_at"]
        != decision_data["snapshot"]["analysis_generated_at"]
    )
    assert [item["item_key"] for item in decision_data["decision"]["items"]] == [
        "opportunity:0",
        "risk:0",
        "recommendation:0",
    ]
    assert decision_data["decision"]["items"][1]["note"] == "  preserve whitespace\n"
    assert decision_data["retention"]["application_layer_encryption"] is False
    assert decision_data["retention"]["automatic_ttl"] is False
    assert decision_data["retention"]["secure_erase_guaranteed"] is False
    assert decision_data["retention"]["raw_upload_files_stored"] is False
    assert decision_data["retention"]["full_report_exports_stored"] is False


def test_no_continuity_missing_and_corrupt_sidecars_are_safe_no_store_errors(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    client = _client(root)
    project_id, run_id = seed_continuity_fixture(root, with_context=False)

    no_context = client.get(
        f"/api/projects/{project_id}/runs/{run_id}/decision-context"
    )
    assert no_context.status_code == 404
    assert no_context.headers["cache-control"] == "no-store"
    assert _envelope(no_context)["data"] is None

    missing_project = client.get(
        "/api/projects/project-missing/runs/run-missing/decision-context"
    )
    assert missing_project.status_code == 404
    assert missing_project.headers["cache-control"] == "no-store"

    missing_run = client.get(
        f"/api/projects/{project_id}/runs/run-missing/decision-context"
    )
    assert missing_run.status_code == 404
    assert missing_run.headers["cache-control"] == "no-store"

    continuity_project, continuity_run = seed_continuity_fixture(
        root, project_id="project-continuity"
    )
    snapshot_id = snapshot_id_for_run(continuity_run)
    decision_id = decision_id_for_snapshot(snapshot_id)
    decision_path = (
        root / "projects" / continuity_project / "decisions" / f"{decision_id}.json"
    )
    decision_path.write_text("{", encoding="utf-8")

    corrupt = client.get(
        f"/api/projects/{continuity_project}/runs/{continuity_run}/decision-context"
    )
    assert corrupt.status_code == 422
    assert corrupt.headers["cache-control"] == "no-store"
    body = corrupt.text
    for private_text in ("preserve whitespace", "feedback_evidence", str(root)):
        assert private_text not in body
    detail = _envelope(client.get(f"/api/projects/{continuity_project}"))["data"]
    assert detail["project"]["runs"][0]["decision_continuity_available"] is False


@pytest.mark.parametrize(
    "case",
    [
        "missing_snapshot",
        "missing_decision",
        "future_snapshot",
        "future_decision",
        "relationship_mismatch",
    ],
)
def test_sidecar_failures_return_safe_no_store_422_while_metadata_remains_usable(
    tmp_path: Path,
    case: str,
) -> None:
    root = tmp_path / "records"
    client = _client(root)
    project_id, run_id = seed_continuity_fixture(root)
    snapshot_id = snapshot_id_for_run(run_id)
    decision_id = decision_id_for_snapshot(snapshot_id)
    snapshot_path = root / "projects" / project_id / "snapshots" / f"{snapshot_id}.json"
    decision_path = root / "projects" / project_id / "decisions" / f"{decision_id}.json"
    if case == "missing_snapshot":
        snapshot_path.unlink()
    elif case == "missing_decision":
        decision_path.unlink()
    elif case == "future_snapshot":
        payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
        payload["snapshot_version"] = 2
        snapshot_path.write_text(json.dumps(payload), encoding="utf-8")
    elif case == "future_decision":
        payload = json.loads(decision_path.read_text(encoding="utf-8"))
        payload["decision_version"] = 2
        decision_path.write_text(json.dumps(payload), encoding="utf-8")
    else:
        payload = json.loads(decision_path.read_text(encoding="utf-8"))
        payload["snapshot_id"] = "snapshot-other"
        decision_path.write_text(json.dumps(payload), encoding="utf-8")

    response = client.get(f"/api/projects/{project_id}/runs/{run_id}/decision-context")
    assert response.status_code == 422
    assert response.headers["cache-control"] == "no-store"
    assert _envelope(response)["data"] is None
    for private_text in ("preserve whitespace", "feedback_evidence", str(root)):
        assert private_text not in response.text

    detail = _envelope(client.get(f"/api/projects/{project_id}"))["data"]
    assert detail["project"]["project_id"] == project_id
    assert detail["project"]["runs"][0]["decision_continuity_available"] is False


def test_delete_continuity_project_removes_the_complete_active_bundle(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    client = _client(root)
    project_id, _run_id = seed_continuity_fixture(root)

    response = client.delete(f"/api/projects/{project_id}")
    assert response.status_code == 200
    data = _envelope(response)["data"]
    assert data == {
        "operation": "project_delete",
        "project_id": project_id,
        "deleted": True,
        "deleted_scope": "storage_owned_project_run_and_decision_context_records",
    }
    assert not (root / "projects" / project_id).exists()
    assert client.get(f"/api/projects/{project_id}").status_code == 404


def test_sensitive_content_is_absent_from_logs_errors_list_and_show(
    tmp_path: Path,
    caplog: LogCaptureFixture,
) -> None:
    root = tmp_path / "records"
    client = _client(root)
    project_id, run_id = seed_continuity_fixture(root)
    note = "SENSITIVE_NOTE_SENTINEL"
    evidence = "SENSITIVE_EVIDENCE_SENTINEL"
    source = "sensitive-source.invalid"
    analysis = "SENSITIVE_ANALYSIS_SENTINEL"
    project = root / "projects" / project_id
    snapshot_id = snapshot_id_for_run(run_id)
    snapshot_path = project / "snapshots" / f"{snapshot_id}.json"
    decision_path = (
        project / "decisions" / f"{decision_id_for_snapshot(snapshot_id)}.json"
    )
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    snapshot["feedback_evidence"][0]["text"] = evidence
    snapshot["feedback_evidence"][0]["source_url"] = f"https://{source}/feedback"
    snapshot["opportunities"][0]["analysis"] = analysis
    snapshot_path.write_text(json.dumps(snapshot), encoding="utf-8")
    decision = json.loads(decision_path.read_text(encoding="utf-8"))
    decision["items"][0]["note"] = note
    decision_path.write_text(json.dumps(decision), encoding="utf-8")

    # Prove the sentinels are valid held data before checking private projections.
    context = client.get(f"/api/projects/{project_id}/runs/{run_id}/decision-context")
    assert context.status_code == 200
    for sentinel in (note, evidence, source, analysis):
        assert sentinel in context.text
    conflict = client.post("/api/projects", json={"note": note})
    assert conflict.status_code == 405
    combined = "\n".join(
        (
            caplog.text,
            conflict.text,
            client.get("/api/projects").text,
            client.get(f"/api/projects/{project_id}").text,
        )
    )
    for sentinel in (note, evidence, source, analysis):
        assert sentinel not in combined


def test_route_set_is_exactly_five_maintenance_operations(tmp_path: Path) -> None:
    app = _client(tmp_path / "records").app
    assert isinstance(app, FastAPI)
    operations: set[tuple[str, str]] = set()
    for route in app.routes:
        if isinstance(route, APIRoute) and route.path.startswith("/api/"):
            assert route.methods is not None
            operations.update((method, route.path) for method in route.methods)
    assert operations == {
        ("GET", "/api/health"),
        ("GET", "/api/projects"),
        ("GET", "/api/projects/{project_id}"),
        ("GET", "/api/projects/{project_id}/runs/{run_id}/decision-context"),
        ("DELETE", "/api/projects/{project_id}"),
    }
