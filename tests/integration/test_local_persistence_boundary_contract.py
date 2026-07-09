import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pytest import MonkeyPatch

from game_market_intel.config import load_settings
from game_market_intel.examples import (
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)
from game_market_intel.models import AnalysisResult
from game_market_intel.services.projects import (
    ProjectContextRequest,
    ProjectInputReferenceRequest,
    ProjectPersistenceService,
    ProjectRunRequest,
)
from game_market_intel.storage import SafeAnalysisTrace, StorageValidationError

ROOT = Path(__file__).resolve().parents[2]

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
_FORBIDDEN_PUBLIC_EXPORT_KEYS = {
    "backend_api",
    "copied_raw_input",
    "copied_raw_inputs",
    "durable_run_history",
    "export_snapshot",
    "generated_snapshot",
    "generated_snapshot_state",
    "generated_snapshots",
    "input_reference_id",
    "input_reference_ids",
    "input_reference_records",
    "input_references",
    "manifest_version",
    "missing_input_reference",
    "missing_input_reference_state",
    "project_id",
    "project_manifest",
    "project_persistence",
    "project_record",
    "project_storage",
    "run_id",
    "run_record",
    "run_version",
    "storage_internal_reference",
    "storage_manifest",
    "storage_root",
}
_FORBIDDEN_PUBLIC_TEXT_MARKERS = (
    "backend/api behavior",
    "cli project commands",
    "cli `projects`",
    "copied raw input",
    "copied raw inputs",
    "crawler behavior",
    "durable user-facing run history",
    "generated json snapshot",
    "generated markdown snapshot",
    "generated snapshot",
    "project manager ui",
    "project save/load",
    "save/load ux",
    "source connector",
    "streamlit project management",
    "streamlit project save/load",
    "user-facing persistence",
)
_STORAGE_INTERNAL_VALUE_MARKERS = (
    "project-alpha",
    "run-001",
    "inputs/competitors.csv",
    "inputs/player_feedback.txt",
    "manifest_version",
    "run_version",
    "storage_internal_reference",
    "missing_input_reference",
    "generated_snapshot",
    "export_snapshot",
    "durable_run_history",
    "copied_raw_input",
)


def _timestamp(hour: int = 8) -> datetime:
    return datetime(2026, 7, 5, hour, 0, tzinfo=UTC)


def _safe_trace() -> SafeAnalysisTrace:
    return SafeAnalysisTrace(
        generated_at=_timestamp(9),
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


def _project_context() -> ProjectContextRequest:
    return ProjectContextRequest(
        target_market="North America and Western Europe",
        platforms=("PC", "Nintendo Switch", "PlayStation", "Xbox"),
        genre="Action roguelike",
        audience="Players who value replayable combat",
        business_question="Which positioning signals should be reviewed?",
    )


def _input_reference_requests() -> tuple[ProjectInputReferenceRequest, ...]:
    return (
        ProjectInputReferenceRequest(
            reference_id="competitors",
            kind="competitor_csv",
            display_label="Competitor CSV upload",
            storage_internal_reference="inputs/competitors.csv",
            last_known_safe_metadata={"extension": ".csv"},
        ),
        ProjectInputReferenceRequest(
            reference_id="feedback",
            kind="feedback_txt",
            display_label="Player feedback TXT upload",
            storage_internal_reference="inputs/player_feedback.txt",
            last_known_safe_metadata={"extension": ".txt"},
        ),
    )


def _run_request(run_id: str = "run-001") -> ProjectRunRequest:
    return ProjectRunRequest(
        run_id=run_id,
        created_at=_timestamp(9),
        input_reference_ids=("competitors", "feedback"),
        provider_mode="offline",
        public_json_schema_version="3c.3",
        safe_analysis_trace=_safe_trace(),
    )


def _create_internal_project(
    service: ProjectPersistenceService,
    *,
    project_id: str = "project-alpha",
) -> None:
    service.create_project(
        project_id=project_id,
        title="Project Alpha",
        context=_project_context(),
        input_references=_input_reference_requests(),
        created_at=_timestamp(),
    )
    service.add_run(project_id, _run_request())


def _run_example_contract(
    cli_id: str,
    monkeypatch: MonkeyPatch,
) -> tuple[AnalysisResult, dict[str, Any]]:
    monkeypatch.delenv("GMI_PROVIDER", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    result = run_example_pack_analysis(
        get_example_pack_by_cli_id(cli_id),
        settings=load_settings(env_file=None),
    )
    return result, json.loads(result.json_export)


def _run_cli(
    args: list[str],
    monkeypatch: MonkeyPatch,
) -> subprocess.CompletedProcess[str]:
    monkeypatch.delenv("GMI_PROVIDER", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")

    return subprocess.run(
        [sys.executable, "-m", "game_market_intel.cli", *args],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def _walk_keys(value: Any) -> Iterable[str]:
    if isinstance(value, Mapping):
        for key, nested in value.items():
            yield str(key)
            yield from _walk_keys(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from _walk_keys(nested)


def _assert_public_export_boundary(
    markdown: str,
    payload: Mapping[str, Any],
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
    assert payload["analysis_trace"]["provider"] == "mock"
    assert payload["analysis_trace"]["model"] == "deterministic-mock-v1"

    keys = {key.lower() for key in _walk_keys(payload)}
    assert sorted(_FORBIDDEN_PUBLIC_EXPORT_KEYS & keys) == []

    serialized_payload = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    serialized_lower = serialized_payload.lower()
    markdown_lower = markdown.lower()
    for marker in _STORAGE_INTERNAL_VALUE_MARKERS:
        assert marker not in serialized_lower
        assert marker not in markdown_lower
    for marker in _FORBIDDEN_PUBLIC_TEXT_MARKERS:
        assert marker not in markdown_lower


def _assert_error_omits_private_path(exc: BaseException, private_path: Path) -> None:
    message = str(exc).lower()
    private_markers = {
        str(private_path).lower(),
        str(private_path).replace("\\", "\\\\").lower(),
        ".codex",
        "users",
    }
    assert all(marker not in message for marker in private_markers)


@pytest.mark.parametrize(
    ("cli_id", "expected_title"),
    (
        ("hades", "Hades"),
        ("trails-first-chapter", "Trails in the Sky 1st Chapter"),
    ),
)
def test_example_pack_exports_stay_isolated_from_internal_persistence_records(
    cli_id: str,
    expected_title: str,
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    service = ProjectPersistenceService(tmp_path / "storage root")
    _create_internal_project(service)

    result, payload = _run_example_contract(cli_id, monkeypatch)

    assert result.project.game.name == expected_title
    _assert_public_export_boundary(result.markdown, payload)


@pytest.mark.parametrize("cli_id", ("hades", "trails-first-chapter"))
def test_cli_example_pack_outputs_keep_public_contract(
    cli_id: str,
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    markdown_out = tmp_path / f"{cli_id}.md"
    json_out = tmp_path / f"{cli_id}.json"

    completed = _run_cli(
        [
            "examples",
            "run",
            cli_id,
            "--markdown-out",
            str(markdown_out),
            "--json-out",
            str(json_out),
        ],
        monkeypatch,
    )

    assert completed.returncode == 0, completed.stderr
    markdown = markdown_out.read_text(encoding="utf-8")
    payload = json.loads(json_out.read_text(encoding="utf-8"))

    assert payload["markdown"] == markdown
    _assert_public_export_boundary(markdown, payload)


def test_cli_projects_commands_are_supported_only_with_explicit_storage_root(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    completed = _run_cli(["examples", "list"], monkeypatch)
    storage_root = tmp_path / "storage root"
    service = ProjectPersistenceService(storage_root)
    _create_internal_project(service)

    assert completed.returncode == 0, completed.stderr
    assert "Available example packs:" in completed.stdout
    assert "hades" in completed.stdout
    assert "trails-first-chapter" in completed.stdout

    missing_root = _run_cli(["projects", "list"], monkeypatch)
    listed = _run_cli(
        ["projects", "list", "--project-storage-root", str(storage_root)],
        monkeypatch,
    )
    shown = _run_cli(
        [
            "projects",
            "show",
            "project-alpha",
            "--project-storage-root",
            str(storage_root),
        ],
        monkeypatch,
    )
    deleted = _run_cli(
        [
            "projects",
            "delete",
            "project-alpha",
            "--project-storage-root",
            str(storage_root),
        ],
        monkeypatch,
    )

    assert missing_root.returncode != 0
    assert "--project-storage-root" in missing_root.stderr
    assert listed.returncode == 0, listed.stderr
    assert "project-alpha" in listed.stdout
    assert "Project Alpha" in listed.stdout
    assert "runs 1" in listed.stdout
    assert shown.returncode == 0, shown.stderr
    assert "Project ID: project-alpha" in shown.stdout
    assert "Competitor CSV upload" in shown.stdout
    assert "provider mode offline" in shown.stdout
    assert "inputs/competitors.csv" not in shown.stdout
    assert str(storage_root) not in listed.stdout + shown.stdout
    assert deleted.returncode == 0, deleted.stderr
    assert "Removed storage-owned metadata records only" in deleted.stdout
    assert "Original input files were not deleted." in deleted.stdout
    assert "Generated Markdown/JSON outputs were not retained" in deleted.stdout
    assert service.list_projects() == ()

    for args in (["projects", "run"], ["projects", "load"]):
        unsupported = _run_cli(args, monkeypatch)
        assert unsupported.returncode != 0
        assert "invalid choice" in unsupported.stderr


def test_internal_project_service_remains_reference_only_and_storage_internal(
    tmp_path: Path,
) -> None:
    raw_input = "PRIVATE RAW FEEDBACK THAT MUST NOT BE STORED"
    private_input_path = tmp_path / "private inputs" / "player_feedback.txt"
    private_input_path.parent.mkdir()
    private_input_path.write_text(raw_input, encoding="utf-8")
    storage_root = tmp_path / "storage"
    service = ProjectPersistenceService(storage_root)

    _create_internal_project(service)

    manifest = service.read_project("project-alpha")
    run = service.read_run("project-alpha", "run-001")
    assert service.list_projects() == (manifest,)
    assert service.list_runs("project-alpha") == (run,)
    assert manifest.runs == ("run-001",)
    assert manifest.input_references[1].storage_internal_reference == (
        "inputs/player_feedback.txt"
    )
    assert run.public_json_schema_version == "3c.3"
    assert run.safe_analysis_trace.provider == "mock"

    manifest_payload = json.loads(
        (storage_root / "projects" / "project-alpha" / "manifest.json").read_text(
            encoding="utf-8"
        )
    )
    run_payload = json.loads(
        (
            storage_root / "projects" / "project-alpha" / "runs" / "run-001.json"
        ).read_text(encoding="utf-8")
    )
    assert set(run_payload) == {
        "created_at",
        "input_reference_ids",
        "project_id",
        "provider_mode",
        "public_json_schema_version",
        "run_id",
        "run_version",
        "safe_analysis_trace",
    }

    serialized_storage = json.dumps(
        {"manifest": manifest_payload, "run": run_payload},
        ensure_ascii=False,
        sort_keys=True,
    )
    assert raw_input not in serialized_storage
    assert str(private_input_path) not in serialized_storage
    assert "markdown" not in run_payload
    assert "json_export" not in run_payload
    assert "generated_snapshot" not in serialized_storage
    assert "copied_raw_input" not in serialized_storage
    assert not any(
        path.name == "player_feedback.txt" for path in storage_root.rglob("*")
    )

    updated_manifest = service.delete_run("project-alpha", "run-001")
    assert updated_manifest.runs == ()
    service.delete_project("project-alpha")
    assert service.list_projects() == ()


def test_internal_service_path_errors_are_safe_and_not_public_export_fields(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    private_path = tmp_path / "private inputs" / "competitors.csv"
    service = ProjectPersistenceService(tmp_path / "storage")
    unsafe_reference = ProjectInputReferenceRequest(
        reference_id="competitors",
        kind="competitor_csv",
        display_label="Competitor CSV upload",
        storage_internal_reference=str(private_path),
    )

    with pytest.raises(StorageValidationError) as exc_info:
        service.create_project(
            project_id="project-alpha",
            title="Project Alpha",
            input_references=(unsafe_reference,),
            created_at=_timestamp(),
        )

    _assert_error_omits_private_path(exc_info.value, tmp_path)

    result, payload = _run_example_contract("hades", monkeypatch)
    _assert_public_export_boundary(result.markdown, payload)


def test_streamlit_wires_only_c1_project_persistence_service() -> None:
    cli_source = (ROOT / "src" / "game_market_intel" / "cli.py").read_text(
        encoding="utf-8"
    )
    streamlit_source = (
        ROOT / "src" / "game_market_intel" / "ui" / "streamlit_app.py"
    ).read_text(encoding="utf-8")

    assert "ProjectPersistenceService" in cli_source
    assert re.search(r'add_parser\(\s*["\']projects["\']', cli_source) is not None
    assert "LocalJsonStorage" not in cli_source

    assert "ProjectPersistenceService" in streamlit_source
    assert "streamlit-upload-labels" in streamlit_source
    for unsupported_marker in (
        "load_project",
        "rerun_project",
        "Load saved project",
        "Rerun saved project",
        "generated_snapshot",
        "copied_raw_input",
    ):
        assert unsupported_marker not in streamlit_source
    assert "LocalJsonStorage" not in streamlit_source
    assert "game_market_intel.storage" not in streamlit_source
