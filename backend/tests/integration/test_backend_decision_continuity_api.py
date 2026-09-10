"""End-to-end API contracts for snapshot-scoped decision continuity."""

from __future__ import annotations

import copy
import importlib
import json
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from httpx2 import Response
from pytest import LogCaptureFixture

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings, load_settings
from game_market_intel.examples import (
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)
from game_market_intel.storage import (
    LocalJsonStorage,
    StorageWriteError,
    decision_id_for_snapshot,
    snapshot_id_for_run,
)

CAPTURE_ID = "12345678-1234-4234-8234-123456789abc"


def _client(root: Path) -> TestClient:
    return TestClient(
        create_app(
            settings=AppSettings(provider="mock", project_storage_root=root),
            surface="legacy_workbench",
        )
    )


def _envelope(response: Response) -> dict[str, Any]:
    payload = response.json()
    assert isinstance(payload, dict)
    assert set(payload) == {"data", "warnings", "errors"}
    return cast(dict[str, Any], payload)


def _request(*, capture_id: str = CAPTURE_ID) -> dict[str, Any]:
    result = run_example_pack_analysis(
        get_example_pack_by_cli_id("hades"),
        settings=load_settings(env_file=None),
    )
    export = json.loads(result.json_export)
    game = export["normalized_inputs"]["game"]
    competitor_count = len(export["normalized_inputs"]["competitors"])
    feedback_count = len(export["normalized_inputs"]["player_feedback"])
    return {
        "capture_id": capture_id,
        "title": game["name"],
        "context": {
            "target_market": game["target_market"],
            "platforms": game["platforms"],
            "genre": game["genre"],
            "audience": game["audience"],
            "business_question": game["business_question"],
        },
        "competitor_display_label": "competitors.csv",
        "feedback_display_label": "feedback.txt",
        "feedback_kind": "feedback_txt",
        "input_review_metadata": {
            "competitor_input_kind": "CSV",
            "feedback_input_kind": "TXT",
            "competitor_record_count": competitor_count,
            "feedback_record_count": feedback_count,
            "required_competitor_columns_present": [
                "name",
                "genre",
                "platforms",
                "positioning",
                "differentiators",
            ],
            "required_competitor_columns_missing": [],
            "competitor_source_type_status": "not_supplied",
            "competitor_source_label_coverage": {
                "present_count": competitor_count,
                "total_count": competitor_count,
            },
            "feedback_source_metadata_columns_present": [],
            "feedback_source_metadata_status": "not_applicable_for_txt",
            "feedback_source_label_coverage": {
                "present_count": feedback_count,
                "total_count": feedback_count,
            },
            "supplied_project_context_fields": [
                "Target market",
                "Platforms",
                "Genre",
                "Audience",
                "Business question",
            ],
            "missing_project_context_fields": [],
        },
        "run_metadata": {
            "provider_mode": export["provider_metadata"]["mode"],
            "public_json_schema_version": export["schema_version"],
            "safe_analysis_trace": export["analysis_trace"],
        },
        "decision_continuity_capture": {
            "json_export": export,
            "triage_items": [
                {
                    "item_key": "opportunity:0",
                    "disposition": "advance",
                    "note": "",
                },
                {
                    "item_key": "risk:0",
                    "disposition": "hold",
                    "note": "  preserve whitespace\n",
                },
                {
                    "item_key": "recommendation:0",
                    "disposition": "no_current_follow_up",
                    "note": "😀" * 250,
                },
            ],
        },
    }


def _omitted_context_request(
    *,
    capture_id: str = CAPTURE_ID,
) -> dict[str, Any]:
    request = _request(capture_id=capture_id)
    fallback = "Not supplied by custom upload"
    request["context"] = {
        "target_market": None,
        "platforms": [],
        "genre": None,
        "audience": None,
        "business_question": None,
    }
    game = request["decision_continuity_capture"]["json_export"]["normalized_inputs"][
        "game"
    ]
    game.update(
        {
            "target_market": fallback,
            "platforms": [fallback],
            "genre": fallback,
            "audience": fallback,
            "business_question": fallback,
        }
    )
    review = request["input_review_metadata"]
    review["supplied_project_context_fields"] = []
    review["missing_project_context_fields"] = [
        "Target market",
        "Platforms",
        "Genre",
        "Audience",
        "Business question",
    ]
    return request


def _created_identity(client: TestClient, request: dict[str, Any]) -> tuple[str, str]:
    response = client.post("/api/projects", json=request)
    assert response.status_code == 200
    data = _envelope(response)["data"]
    project_id = data["project"]["project_id"]
    detail = _envelope(client.get(f"/api/projects/{project_id}"))["data"]
    return project_id, detail["project"]["runs"][0]["run_id"]


def test_continuity_create_replay_privacy_and_explicit_read_contract(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    client = _client(root)
    request = _request()

    response = client.post("/api/projects", json=request)
    assert response.status_code == 200
    created = _envelope(response)["data"]
    assert created["created"] is True
    assert created["idempotent_replay"] is False
    assert created["retention"] == "decision_context_plaintext_json"
    project_id = created["project"]["project_id"]

    replay = client.post("/api/projects", json=request)
    assert replay.status_code == 200
    replay_data = _envelope(replay)["data"]
    assert replay_data["created"] is False
    assert replay_data["idempotent_replay"] is True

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


def test_omitted_custom_context_capture_is_canonical_readable_and_atomic(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    client = _client(root)
    request = _omitted_context_request()

    response = client.post("/api/projects", json=request)

    assert response.status_code == 200
    created = _envelope(response)["data"]
    assert created["created"] is True
    project_id = created["project"]["project_id"]
    projects = _envelope(client.get("/api/projects"))["data"]["projects"]
    assert [project["project_id"] for project in projects] == [project_id]
    detail_response = client.get(f"/api/projects/{project_id}")
    detail = _envelope(detail_response)["data"]["project"]
    fallback = "Not supplied by custom upload"
    assert detail["context"] == {
        "target_market": fallback,
        "platforms": [fallback],
        "genre": fallback,
        "audience": fallback,
        "business_question": fallback,
    }
    run = detail["runs"][0]
    assert run["decision_continuity_available"] is True

    read_response = client.get(
        f"/api/projects/{project_id}/runs/{run['run_id']}/decision-context"
    )
    assert read_response.status_code == 200
    assert read_response.headers["cache-control"] == "no-store"
    scope = _envelope(read_response)["data"]["snapshot"]["scope_summary"]
    assert {
        key: scope[key]
        for key in (
            "target_market",
            "platforms",
            "genre",
            "audience",
            "business_question",
        )
    } == detail["context"]
    project_files = {
        path.relative_to(root / "projects" / project_id).as_posix()
        for path in (root / "projects" / project_id).rglob("*.json")
    }
    snapshot_id = snapshot_id_for_run(run["run_id"])
    assert project_files == {
        "manifest.json",
        f"runs/{run['run_id']}.json",
        f"snapshots/{snapshot_id}.json",
        f"decisions/{decision_id_for_snapshot(snapshot_id)}.json",
    }
    assert not (root / ".transactions").exists()
    assert not (root / ".deletions").exists()

    replay = client.post("/api/projects", json=request)
    assert replay.status_code == 200
    assert _envelope(replay)["data"]["idempotent_replay"] is True
    assert len(_envelope(client.get("/api/projects"))["data"]["projects"]) == 1


def test_continuity_mismatch_reference_and_strict_optional_object_fail_before_storage(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    client = _client(root)

    mismatched = _request()
    mismatched["title"] = "Different title"
    response = client.post("/api/projects", json=mismatched)
    assert response.status_code == 422
    assert _envelope(response)["data"] is None

    context_mismatch = _request(capture_id="11111111-4321-4321-8321-cba987654321")
    context_mismatch["context"]["genre"] = "Different genre"
    response = client.post("/api/projects", json=context_mismatch)
    assert response.status_code == 422
    assert _envelope(response)["data"] is None

    count_mismatch = _request(capture_id="22222222-4321-4321-8321-cba987654321")
    count_mismatch["input_review_metadata"]["competitor_record_count"] = 99
    response = client.post("/api/projects", json=count_mismatch)
    assert response.status_code == 422
    assert _envelope(response)["data"] is None

    unresolved = _request(capture_id="87654321-4321-4321-8321-cba987654321")
    unresolved["decision_continuity_capture"]["json_export"]["opportunities_and_risks"][
        0
    ]["evidence_ids"] = ["fb-aaaaaaaaaaaa"]
    response = client.post("/api/projects", json=unresolved)
    assert response.status_code == 422

    invalid = _request(capture_id="aaaaaaaa-1234-4234-8234-123456789abc")
    invalid["decision_continuity_capture"]["unexpected"] = True
    response = client.post("/api/projects", json=invalid)
    assert response.status_code == 422
    assert not (root / "projects").exists()


@pytest.mark.parametrize(
    "direction", ["metadata_to_continuity", "continuity_to_metadata"]
)
def test_capture_mode_conflicts_without_upgrade_or_fallback(
    tmp_path: Path,
    direction: str,
) -> None:
    client = _client(tmp_path / direction)
    continuity = _request()
    metadata = copy.deepcopy(continuity)
    metadata.pop("decision_continuity_capture")
    first, second = (
        (metadata, continuity)
        if direction == "metadata_to_continuity"
        else (continuity, metadata)
    )

    assert client.post("/api/projects", json=first).status_code == 200
    conflict = client.post("/api/projects", json=second)
    assert conflict.status_code == 409
    body = conflict.text
    for private_text in ("preserve whitespace", "evidence_ids", "source_url"):
        assert private_text not in body


def test_snapshot_and_decision_changes_conflict_without_overwrite(
    tmp_path: Path,
) -> None:
    client = _client(tmp_path / "records")
    request = _request()
    assert client.post("/api/projects", json=request).status_code == 200

    changed_decision = copy.deepcopy(request)
    changed_decision["decision_continuity_capture"]["triage_items"][0][
        "disposition"
    ] = "hold"
    assert client.post("/api/projects", json=changed_decision).status_code == 409

    changed_snapshot = copy.deepcopy(request)
    changed_snapshot["decision_continuity_capture"]["json_export"][
        "opportunities_and_risks"
    ][0]["analysis"] = "Changed generated analysis sentinel"
    assert client.post("/api/projects", json=changed_snapshot).status_code == 409


def test_no_continuity_missing_and_corrupt_sidecars_are_safe_no_store_errors(
    tmp_path: Path,
) -> None:
    root = tmp_path / "records"
    client = _client(root)
    metadata = _request()
    metadata.pop("decision_continuity_capture")
    project_id, run_id = _created_identity(client, metadata)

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

    continuity = _request(capture_id="87654321-4321-4321-8321-cba987654321")
    continuity_project, continuity_run = _created_identity(client, continuity)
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
    project_id, run_id = _created_identity(client, _request())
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
    project_id, _run_id = _created_identity(client, _request())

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
    request = _request()
    note = "SENSITIVE_NOTE_SENTINEL"
    evidence = "SENSITIVE_EVIDENCE_SENTINEL"
    source = "sensitive-source.invalid"
    analysis = "SENSITIVE_ANALYSIS_SENTINEL"
    capture = request["decision_continuity_capture"]
    capture["triage_items"][0]["note"] = note
    capture["json_export"]["normalized_inputs"]["player_feedback"][0]["text"] = evidence
    capture["json_export"]["normalized_inputs"]["player_feedback"][0]["source_url"] = (
        f"https://{source}/feedback"
    )
    capture["json_export"]["opportunities_and_risks"][0]["analysis"] = analysis
    project_id, _run_id = _created_identity(client, request)

    changed = copy.deepcopy(request)
    changed["decision_continuity_capture"]["triage_items"][0]["note"] = "changed"
    conflict = client.post("/api/projects", json=changed)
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


def test_publication_exception_reconciles_only_an_exact_complete_bundle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = LocalJsonStorage.create_project_with_continuity

    def publish_then_raise(
        storage: LocalJsonStorage,
        manifest: Any,
        run: Any,
        snapshot: Any,
        decision: Any,
    ) -> Any:
        original(storage, manifest, run, snapshot, decision)
        raise StorageWriteError("Publication result was unavailable.")

    monkeypatch.setattr(
        LocalJsonStorage,
        "create_project_with_continuity",
        publish_then_raise,
    )
    response = _client(tmp_path / "records").post("/api/projects", json=_request())
    assert response.status_code == 200
    data = _envelope(response)["data"]
    assert data["created"] is False
    assert data["idempotent_replay"] is True
    assert data["retention"] == "decision_context_plaintext_json"


def test_incomplete_post_publication_bundle_is_never_replay_success(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = LocalJsonStorage.create_project_with_continuity

    def publish_drop_decision_then_raise(
        storage: LocalJsonStorage,
        manifest: Any,
        run: Any,
        snapshot: Any,
        decision: Any,
    ) -> Any:
        original(storage, manifest, run, snapshot, decision)
        decision_path = (
            tmp_path
            / "records"
            / "projects"
            / manifest.project_id
            / "decisions"
            / f"{decision.decision_id}.json"
        )
        decision_path.unlink()
        raise StorageWriteError("Publication result was unavailable.")

    monkeypatch.setattr(
        LocalJsonStorage,
        "create_project_with_continuity",
        publish_drop_decision_then_raise,
    )
    client = _client(tmp_path / "records")
    response = client.post("/api/projects", json=_request())
    assert response.status_code == 422
    assert _envelope(response)["data"] is None
    assert "Publication result was unavailable" not in response.text
    assert client.get("/api/projects").json()["data"]["projects"] == []
    assert not list((tmp_path / "records" / "projects").glob("*"))
    assert not (tmp_path / "records" / ".transactions").exists()
    assert not (tmp_path / "records" / ".deletions").exists()


def test_success_response_mapping_failure_rolls_back_only_the_new_bundle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "records"

    def reject_success_response(_result: Any) -> dict[str, Any]:
        raise ValueError("controlled response mapping failure")

    app_module = importlib.import_module("game_market_intel.api.app")
    monkeypatch.setattr(app_module, "create_project_data", reject_success_response)
    client = _client(root)
    response = client.post("/api/projects", json=_request())

    assert response.status_code == 422
    assert _envelope(response)["data"] is None
    assert "controlled response mapping failure" not in response.text
    assert client.get("/api/projects").json()["data"]["projects"] == []
    assert not list((root / "projects").glob("*"))
    assert not (root / ".transactions").exists()
    assert not (root / ".deletions").exists()


def test_success_response_failure_never_rolls_back_an_exact_replay(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "records"
    client = _client(root)
    request = _request()
    project_id, run_id = _created_identity(client, request)

    def reject_success_response(_result: Any) -> dict[str, Any]:
        raise ValueError("controlled replay response mapping failure")

    app_module = importlib.import_module("game_market_intel.api.app")
    monkeypatch.setattr(app_module, "create_project_data", reject_success_response)
    replay = client.post("/api/projects", json=request)

    assert replay.status_code == 422
    assert _envelope(replay)["data"] is None
    projects = client.get("/api/projects").json()["data"]["projects"]
    assert [project["project_id"] for project in projects] == [project_id]
    detail = client.get(f"/api/projects/{project_id}").json()["data"]["project"]
    assert detail["runs"][0]["run_id"] == run_id
    assert detail["runs"][0]["decision_continuity_available"] is True


def test_route_set_is_exactly_thirty_operations(tmp_path: Path) -> None:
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
