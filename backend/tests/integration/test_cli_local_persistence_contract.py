import json
import subprocess
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import pytest
from pytest import MonkeyPatch

from game_market_intel.services.projects import ProjectPersistenceService
from game_market_intel.storage import (
    DEFAULT_PUBLIC_JSON_SCHEMA_VERSION,
    StorageNotFoundError,
)
from tools.verification.legacy_format_fixtures import (
    legacy_result,
    seed_cli_metadata_fixture,
)
from tools.verification.offline_isolation import build_offline_child_environment

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = ROOT / "data" / "sample"

_EXPECTED_TOP_LEVEL_FIELDS = {
    "schema_version",
    "normalized_inputs",
    "competitor_summary",
    "player_feedback_themes",
    "opportunities_and_risks",
    "recommendation_candidates",
    "executive_snapshot",
    "evidence_audit",
    "source_register",
    "analysis_trace",
    "provider_metadata",
    "generated_at",
    "markdown",
}
_FORBIDDEN_PUBLIC_KEYS = {
    "copied_raw_input",
    "copied_raw_inputs",
    "generated_snapshot",
    "generated_snapshot_reference",
    "generated_snapshot_references",
    "generated_snapshots",
    "input_reference",
    "input_reference_id",
    "input_reference_ids",
    "input_references",
    "input_review_metadata",
    "manifest_version",
    "project_id",
    "project_manifest",
    "project_persistence",
    "project_storage",
    "run_id",
    "run_record",
    "run_version",
    "storage_internal_reference",
    "storage_manifest",
    "storage_root",
}
_FORBIDDEN_PUBLIC_TEXT = (
    "storage root",
    "project storage root",
    "storage manifest",
    "project manifest",
    "storage-internal run record",
    "storage internal run record",
    "copied raw input",
    "copied raw inputs",
    "generated snapshot",
    "generated snapshot reference",
    "generated snapshot references",
)
_PRIVATE_MARKER = "C3_PRIVATE_PATH_MARKER"


def _run_cli(
    args: list[str],
    monkeypatch: MonkeyPatch,
) -> subprocess.CompletedProcess[str]:
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    env = build_offline_child_environment(ROOT)

    return subprocess.run(
        [sys.executable, "-m", "game_market_intel.cli", *args],
        cwd=ROOT,
        env=env,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )


def _private_input_paths(tmp_path: Path) -> tuple[Path, Path]:
    input_root = tmp_path / f"{_PRIVATE_MARKER}_inputs"
    input_root.mkdir()
    competitor_path = input_root / "competitors.csv"
    feedback_path = input_root / "player_feedback.txt"
    competitor_path.write_bytes((SAMPLE_DIR / "competitors.csv").read_bytes())
    feedback_path.write_bytes((SAMPLE_DIR / "player_feedback.txt").read_bytes())
    return competitor_path, feedback_path


def _walk_keys(value: Any) -> Iterable[str]:
    if isinstance(value, Mapping):
        for key, nested in value.items():
            yield str(key)
            yield from _walk_keys(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from _walk_keys(nested)


def _assert_no_private_paths(text: str, *paths: Path) -> None:
    text_lower = text.lower()
    assert _PRIVATE_MARKER.lower() not in text_lower
    for path in paths:
        markers = {
            str(path).lower(),
            str(path).replace("\\", "\\\\").lower(),
        }
        assert all(marker not in text_lower for marker in markers)


def _assert_public_export_isolation(
    markdown: str,
    payload: Mapping[str, Any],
    *private_paths: Path,
) -> None:
    assert set(payload) == _EXPECTED_TOP_LEVEL_FIELDS
    assert payload["schema_version"] == "3c.3"
    assert payload["markdown"] == markdown
    assert payload["provider_metadata"] == {
        "provider": "mock",
        "model": "deterministic-mock-v1",
        "prompt_version": "mock-competitor-summary-v1",
        "mode": "offline",
    }

    keys = {key.lower() for key in _walk_keys(payload)}
    assert sorted(_FORBIDDEN_PUBLIC_KEYS & keys) == []

    serialized_payload = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    combined = f"{markdown}\n{serialized_payload}"
    combined_lower = combined.lower()
    for marker in _FORBIDDEN_PUBLIC_KEYS:
        assert marker not in combined_lower
    for marker in _FORBIDDEN_PUBLIC_TEXT:
        assert marker not in combined_lower
    for private_path in private_paths:
        _assert_no_private_paths(combined, private_path)

    _assert_source_register_remains_supplied_source_metadata(payload)
    _assert_evidence_audit_remains_citation_coverage(payload)
    _assert_analysis_trace_remains_safe_metadata(payload)


def _assert_source_register_remains_supplied_source_metadata(
    payload: Mapping[str, Any],
) -> None:
    rows = payload["source_register"]
    assert isinstance(rows, list)
    assert rows
    serialized_rows = json.dumps(rows, ensure_ascii=False, sort_keys=True).lower()
    for marker in _FORBIDDEN_PUBLIC_KEYS:
        assert marker not in serialized_rows
    for row in rows:
        assert set(row) == {
            "source_label",
            "source_type",
            "source_url",
            "evidence_scope",
            "evidence_ids",
        }
        assert row["evidence_scope"] in {
            "competitor evidence",
            "player-feedback evidence",
            "competitor + player-feedback evidence",
        }
        assert row["evidence_ids"]


def _assert_evidence_audit_remains_citation_coverage(
    payload: Mapping[str, Any],
) -> None:
    rows = payload["evidence_audit"]
    assert isinstance(rows, list)
    assert rows
    assert "Analysis trace" not in {row["analysis_output"] for row in rows}
    assert "Source register" not in {row["analysis_output"] for row in rows}
    serialized_rows = json.dumps(rows, ensure_ascii=False, sort_keys=True).lower()
    for marker in _FORBIDDEN_PUBLIC_KEYS:
        assert marker not in serialized_rows
    for row in rows:
        assert set(row) == {
            "analysis_output",
            "item",
            "evidence_scope",
            "resolved_evidence_ids",
        }
        assert row["resolved_evidence_ids"]


def _assert_analysis_trace_remains_safe_metadata(payload: Mapping[str, Any]) -> None:
    assert set(payload["analysis_trace"]) == {
        "generated_at",
        "provider",
        "model",
        "prompt_version",
        "feedback_analyzer_version",
        "opportunity_risk_analyzer_version",
        "recommendation_candidate_analyzer_version",
        "executive_snapshot_analyzer_version",
    }
    assert payload["analysis_trace"]["provider"] == "mock"
    assert payload["analysis_trace"]["model"] == "deterministic-mock-v1"
    assert "Analysis trace" not in {
        row["analysis_output"] for row in payload["evidence_audit"]
    }


def test_cli_retained_list_show_delete_is_reference_only_and_display_safe(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    competitor_path, feedback_path = _private_input_paths(tmp_path)
    storage_root = tmp_path / f"{_PRIVATE_MARKER}_storage" / "records"
    project_id = seed_cli_metadata_fixture(storage_root)
    result = legacy_result()
    _assert_public_export_isolation(
        result.markdown,
        json.loads(result.json_export),
        storage_root,
        competitor_path,
        feedback_path,
    )

    service = ProjectPersistenceService(storage_root)
    manifest = service.read_project(project_id)
    runs = service.list_runs(project_id)

    assert manifest.title == "Custom Hades"
    assert manifest.context.target_market == "North America"
    assert manifest.context.platforms == (
        "PC",
        "Nintendo Switch",
        "PlayStation",
        "Xbox",
    )
    assert [reference.kind for reference in manifest.input_references] == [
        "competitor_csv",
        "feedback_txt",
    ]
    assert [reference.display_label for reference in manifest.input_references] == [
        "CLI competitor CSV input",
        "CLI player-feedback TXT input",
    ]
    assert len(runs) == 1
    assert runs[0].provider_mode == "offline"
    assert runs[0].public_json_schema_version == DEFAULT_PUBLIC_JSON_SCHEMA_VERSION
    assert runs[0].safe_analysis_trace.provider == "mock"
    assert runs[0].input_review_metadata is not None
    assert runs[0].input_review_metadata.competitor_input_kind == "CSV"
    assert runs[0].input_review_metadata.feedback_input_kind == "TXT"
    assert runs[0].input_review_metadata.competitor_record_count == 2
    assert runs[0].input_review_metadata.feedback_record_count == 4
    assert runs[0].input_review_metadata.required_competitor_columns_missing == ()
    assert runs[0].input_review_metadata.supplied_project_context_fields == (
        "Target market",
        "Platforms",
        "Genre",
        "Audience",
        "Business question",
    )

    manifest_path = storage_root / "projects" / project_id / "manifest.json"
    run_path = (
        storage_root / "projects" / project_id / "runs" / f"{runs[0].run_id}.json"
    )
    assert manifest_path.is_file()
    assert run_path.is_file()
    storage_files = {
        path.relative_to(storage_root).as_posix()
        for path in storage_root.rglob("*")
        if path.is_file()
    }
    assert storage_files == {
        f"projects/{project_id}/manifest.json",
        f"projects/{project_id}/runs/{runs[0].run_id}.json",
    }
    serialized_storage = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted(storage_root.rglob("*.json"))
    )
    assert competitor_path.read_text(encoding="utf-8") not in serialized_storage
    for feedback_line in feedback_path.read_text(encoding="utf-8").splitlines():
        label, feedback_body = feedback_line.split("\t", maxsplit=1)
        assert label not in serialized_storage
        assert feedback_body not in serialized_storage
    assert str(competitor_path) not in serialized_storage
    assert str(feedback_path) not in serialized_storage
    assert "markdown" not in serialized_storage.lower()
    assert "json_export" not in serialized_storage.lower()
    assert "generated_snapshot" not in serialized_storage.lower()
    assert "copied_raw_input" not in serialized_storage.lower()

    listed = _run_cli(
        ["projects", "list", "--project-storage-root", str(storage_root)],
        monkeypatch,
    )
    shown = _run_cli(
        ["projects", "show", project_id, "--project-storage-root", str(storage_root)],
        monkeypatch,
    )
    deleted = _run_cli(
        ["projects", "delete", project_id, "--project-storage-root", str(storage_root)],
        monkeypatch,
    )

    assert listed.returncode == 0, listed.stderr
    assert "Saved project records:" in listed.stdout
    assert project_id in listed.stdout
    assert "Custom Hades" in listed.stdout
    assert "runs 1" in listed.stdout
    _assert_no_private_paths(
        listed.stdout, storage_root, competitor_path, feedback_path
    )

    assert shown.returncode == 0, shown.stderr
    assert f"Project ID: {project_id}" in shown.stdout
    assert "Title: Custom Hades" in shown.stdout
    assert "Reference-only inputs:" in shown.stdout
    assert "CLI competitor CSV input" in shown.stdout
    assert "CLI player-feedback TXT input" in shown.stdout
    assert "Completed custom run metadata:" in shown.stdout
    assert "provider mode offline" in shown.stdout
    assert "schema 3c.3" in shown.stdout
    assert "Input review metadata:" in shown.stdout
    assert "Competitor input: CSV, 2 records" in shown.stdout
    assert "Required competitor columns missing: None" in shown.stdout
    assert "Competitor source-label coverage: 2/2 records" in shown.stdout
    assert "Player-feedback input: TXT, 4 records" in shown.stdout
    assert "Player-feedback source-label coverage: 4/4 records" in shown.stdout
    assert "Project context missing: None" in shown.stdout
    assert "storage_internal_reference" not in shown.stdout
    assert "inputs/competitors.csv" not in shown.stdout
    assert "inputs/player_feedback.txt" not in shown.stdout
    _assert_no_private_paths(shown.stdout, storage_root, competitor_path, feedback_path)

    assert deleted.returncode == 0, deleted.stderr
    assert f"Deleted project: {project_id}" in deleted.stdout
    assert "stored project, run and private decision-context records" in deleted.stdout
    assert "Original input files were not deleted." in deleted.stdout
    assert "Existing Markdown/JSON export files were not deleted." in deleted.stdout
    _assert_no_private_paths(
        deleted.stdout, storage_root, competitor_path, feedback_path
    )
    assert competitor_path.exists()
    assert feedback_path.exists()
    assert service.list_projects() == ()

    after_delete = _run_cli(
        ["projects", "show", project_id, "--project-storage-root", str(storage_root)],
        monkeypatch,
    )
    assert after_delete.returncode != 0
    assert f"Project '{project_id}' was not found" in after_delete.stderr
    _assert_no_private_paths(
        after_delete.stderr,
        storage_root,
        competitor_path,
        feedback_path,
    )
    with pytest.raises(StorageNotFoundError):
        service.read_project(project_id)


def test_cli_projects_show_handles_records_without_input_review_metadata(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    competitor_path, feedback_path = _private_input_paths(tmp_path)
    storage_root = tmp_path / f"{_PRIVATE_MARKER}_storage"
    project_id = seed_cli_metadata_fixture(storage_root)
    runs = ProjectPersistenceService(storage_root).list_runs(project_id)
    assert len(runs) == 1
    run_path = (
        storage_root / "projects" / project_id / "runs" / f"{runs[0].run_id}.json"
    )
    payload = json.loads(run_path.read_text(encoding="utf-8"))
    payload.pop("input_review_metadata", None)
    run_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    shown = _run_cli(
        ["projects", "show", project_id, "--project-storage-root", str(storage_root)],
        monkeypatch,
    )

    assert shown.returncode == 0, shown.stderr
    assert "Input review metadata:" in shown.stdout
    assert "Not stored for this record." in shown.stdout
    _assert_no_private_paths(shown.stdout, storage_root, competitor_path, feedback_path)


def test_cli_persistence_errors_are_actionable_and_path_safe(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    competitor_path, feedback_path = _private_input_paths(tmp_path)
    blocked_storage_root = tmp_path / f"{_PRIVATE_MARKER}_blocked_storage"
    blocked_storage_root.write_text("not a directory", encoding="utf-8")
    invalid_root = _run_cli(
        ["projects", "list", "--project-storage-root", str(blocked_storage_root)],
        monkeypatch,
    )
    missing_project_show = _run_cli(
        [
            "projects",
            "show",
            "missing-project",
            "--project-storage-root",
            str(tmp_path / f"{_PRIVATE_MARKER}_storage"),
        ],
        monkeypatch,
    )
    missing_project_delete = _run_cli(
        [
            "projects",
            "delete",
            "missing-project",
            "--project-storage-root",
            str(tmp_path / f"{_PRIVATE_MARKER}_storage"),
        ],
        monkeypatch,
    )

    assert invalid_root.returncode != 0
    assert "Storage root" in invalid_root.stderr
    assert "directory" in invalid_root.stderr
    _assert_no_private_paths(
        invalid_root.stderr,
        blocked_storage_root,
        competitor_path,
        feedback_path,
    )
    assert not (tmp_path / f"{_PRIVATE_MARKER}_blocked_storage" / "projects").exists()

    for completed in (missing_project_show, missing_project_delete):
        assert completed.returncode != 0
        assert "Project 'missing-project' was not found" in completed.stderr
        assert "check the project ID and explicit storage root" in completed.stderr
        _assert_no_private_paths(
            completed.stderr, tmp_path / f"{_PRIVATE_MARKER}_storage"
        )


def test_cli_persistence_non_goal_guards_remain_unwired() -> None:
    cli_source = (ROOT / "src" / "game_market_intel" / "cli.py").read_text(
        encoding="utf-8"
    )
    projects_service_source = (
        ROOT / "src" / "game_market_intel" / "services" / "projects.py"
    ).read_text(encoding="utf-8")
    storage_source = (
        ROOT / "src" / "game_market_intel" / "storage" / "local_json.py"
    ).read_text(encoding="utf-8")

    project_parser_section = cli_source[
        cli_source.index("projects_parser = subparsers.add_parser(") : cli_source.index(
            "return parser"
        )
    ]

    assert "ProjectPersistenceService" in cli_source

    assert "projects_list_parser" in project_parser_section
    assert "projects_show_parser" in project_parser_section
    assert "projects_delete_parser" in project_parser_section
    for unsupported_command in (
        '"run"',
        "'run'",
        '"runs"',
        "'runs'",
        '"load"',
        "'load'",
        '"snapshot"',
        "'snapshot'",
    ):
        assert unsupported_command not in project_parser_section

    for source in (
        cli_source,
        projects_service_source,
        storage_source,
    ):
        assert "generated_snapshot" not in source
        assert "copied_raw_input" not in source
        assert "FastAPI" not in source
        assert "source_connector" not in source
