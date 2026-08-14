import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping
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
from game_market_intel.services.analysis import run_custom_analysis

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = BACKEND_ROOT.parent
ROOT = BACKEND_ROOT
SAMPLE_DIR = ROOT / "data" / "sample"

_EVIDENCE_ID_PATTERN = re.compile(r"(cmp|fb)-[0-9a-f]{12}")
_SECRET_VALUE_PATTERNS = (
    re.compile(r"(?<![A-Za-z])sk-[A-Za-z0-9_-]{8,}"),
    re.compile(r"\.env", re.IGNORECASE),
)
_SECRET_MARKERS = (
    "api_key",
    "apikey",
    "token",
    "secret",
    "credential",
    "password",
    "raw_provider",
    "raw_response",
    "provider_payload",
)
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
_FORBIDDEN_RUNTIME_FIELD_NAMES = {
    "acceptance_score",
    "api_endpoint",
    "api_route",
    "api_schema",
    "backend_api",
    "connector",
    "crawler",
    "crawler_run",
    "dataset_readiness_score",
    "dataset_score",
    "input_quality_score",
    "persistence",
    "project_storage",
    "readiness_diagnostics",
    "readiness_score",
    "scraper",
    "source_adapter",
    "source_connector",
    "source_credibility_score",
    "source_freshness",
    "source_freshness_score",
    "source_rank",
    "source_ranking",
    "source_score",
    "upload_diagnostics",
    "url_validation",
    "url_validation_result",
    "url_validation_status",
    "validation_score",
}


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
    monkeypatch.setenv("GMI_PROVIDER", "mock")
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


def _available_evidence_by_id(
    payload: Mapping[str, Any],
) -> dict[str, Mapping[str, Any]]:
    normalized_inputs = payload["normalized_inputs"]
    return {
        item["evidence_id"]: item
        for item in (
            normalized_inputs["competitors"] + normalized_inputs["player_feedback"]
        )
    }


def _available_evidence_ids(payload: Mapping[str, Any]) -> set[str]:
    return set(_available_evidence_by_id(payload))


def _private_path_markers() -> tuple[str, ...]:
    paths = (str(ROOT), str(Path.home()))
    return tuple(
        marker.lower()
        for path in paths
        for marker in (path, path.replace("\\", "\\\\"))
        if marker
    ) + (".codex",)


def _assert_resolved_evidence_ids(
    evidence_ids: Iterable[str],
    available_ids: set[str],
) -> None:
    evidence_ids = tuple(evidence_ids)
    assert evidence_ids
    assert set(evidence_ids) <= available_ids
    assert all(
        _EVIDENCE_ID_PATTERN.fullmatch(evidence_id) for evidence_id in evidence_ids
    )


def _assert_no_secret_or_private_path_markers(
    payload: Mapping[str, Any],
    markdown: str,
) -> None:
    serialized_payload = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    combined = f"{serialized_payload}\n{markdown}"
    combined_lower = combined.lower()
    keys = {key.lower() for key in _walk_keys(payload)}

    for marker in _SECRET_MARKERS:
        assert not any(marker in key for key in keys)
        assert marker.lower() not in combined_lower
    for marker in _private_path_markers():
        assert marker not in combined_lower
    for pattern in _SECRET_VALUE_PATTERNS:
        assert pattern.search(combined) is None


def _assert_no_future_runtime_fields(payload: Mapping[str, Any]) -> None:
    keys = {key.lower() for key in _walk_keys(payload)}
    unexpected = sorted(_FORBIDDEN_RUNTIME_FIELD_NAMES & keys)
    assert unexpected == []


def _assert_mock_default_metadata(payload: Mapping[str, Any]) -> None:
    assert payload["provider_metadata"] == {
        "provider": "mock",
        "model": "deterministic-mock-v1",
        "prompt_version": "mock-competitor-summary-v1",
        "mode": "offline",
    }
    assert payload["analysis_trace"]["provider"] == "mock"
    assert payload["analysis_trace"]["model"] == "deterministic-mock-v1"
    assert payload["analysis_trace"]["prompt_version"] == ("mock-competitor-summary-v1")


def _assert_evidence_audit_boundary(payload: Mapping[str, Any]) -> None:
    available_ids = _available_evidence_ids(payload)
    rows = payload["evidence_audit"]

    assert rows
    assert "Analysis trace" not in {row["analysis_output"] for row in rows}
    assert "Source register" not in {row["analysis_output"] for row in rows}
    for row in rows:
        assert set(row) == {
            "analysis_output",
            "item",
            "evidence_scope",
            "resolved_evidence_ids",
        }
        _assert_resolved_evidence_ids(row["resolved_evidence_ids"], available_ids)


def _assert_source_register_boundary(payload: Mapping[str, Any]) -> None:
    evidence_by_id = _available_evidence_by_id(payload)
    available_ids = set(evidence_by_id)
    rows = payload["source_register"]

    assert rows
    for row in rows:
        assert set(row) == {
            "source_label",
            "source_type",
            "source_url",
            "evidence_scope",
            "evidence_ids",
        }
        assert row["source_label"]
        assert _EVIDENCE_ID_PATTERN.fullmatch(row["source_label"]) is None
        assert row["evidence_scope"] in {
            "competitor evidence",
            "player-feedback evidence",
            "competitor + player-feedback evidence",
        }
        _assert_resolved_evidence_ids(row["evidence_ids"], available_ids)

        for evidence_id in row["evidence_ids"]:
            evidence = evidence_by_id[evidence_id]
            assert evidence["source_label"] == row["source_label"]
            assert evidence.get("source_type") == row["source_type"]
            assert evidence.get("source_url") == row["source_url"]


def _assert_source_metadata_is_not_audit_evidence(
    payload: Mapping[str, Any],
    markers: Iterable[str],
) -> None:
    audit_text = json.dumps(
        payload["evidence_audit"],
        ensure_ascii=False,
        sort_keys=True,
    ).lower()
    for marker in markers:
        assert marker.lower() not in audit_text


def _section(markdown: str, start: str, end: str) -> str:
    return markdown[markdown.index(start) : markdown.index(end)]


def _assert_markdown_boundary_language(markdown: str) -> None:
    assert "Generated fully offline; no live research" in markdown
    assert "no live research or external API call was performed" in markdown
    assert "## Project context (user-supplied)" in markdown
    assert "supplied project context for scoping the analysis" in markdown
    assert "not observed market facts or external research" in markdown

    snapshot_section = _section(
        markdown,
        "## Executive snapshot (analysis/inference)",
        "## Competitor comparison matrix",
    )
    assert "deterministically derived from already validated analysis outputs" in (
        snapshot_section
    )
    assert "not GTM strategy, localization advice, market sizing" in snapshot_section

    recommendation_section = _section(
        markdown,
        "## Recommendation candidates (analysis/inference)",
        "## Evidence audit / citation coverage map",
    )
    assert "deterministic analysis/inference from supplied evidence" in (
        recommendation_section
    )
    assert "not GTM strategy, localization advice, market sizing" in (
        recommendation_section
    )

    audit_section = _section(
        markdown,
        "## Evidence audit / citation coverage map",
        "## Source register",
    )
    assert "adds no new claims" in audit_section

    source_section = _section(markdown, "## Source register", "## Evidence register")
    assert "derived from supplied source metadata" in source_section
    assert "not source credibility scoring" in source_section
    assert "upload diagnostics" in source_section
    assert "dataset readiness assessment" in source_section


def _assert_json_runtime_boundary(
    result: AnalysisResult,
    payload: Mapping[str, Any],
) -> None:
    assert set(payload) == _EXPECTED_TOP_LEVEL_FIELDS
    assert payload["schema_version"] == "3c.3"
    assert payload["normalized_inputs"] == result.project.model_dump(mode="json")
    assert payload["source_register"] == [
        row.model_dump(mode="json") for row in result.source_register
    ]
    assert payload["analysis_trace"]["generated_at"] == payload["generated_at"]
    assert payload["markdown"] == result.markdown

    _assert_mock_default_metadata(payload)
    _assert_evidence_audit_boundary(payload)
    _assert_source_register_boundary(payload)
    _assert_no_future_runtime_fields(payload)
    _assert_no_secret_or_private_path_markers(payload, result.markdown)


@pytest.mark.parametrize(
    ("cli_id", "expected_title"),
    (
        ("hades", "Hades"),
        ("trails-first-chapter", "Trails in the Sky 1st Chapter"),
    ),
)
def test_example_pack_runtime_boundary_contracts(
    cli_id: str,
    expected_title: str,
    monkeypatch: MonkeyPatch,
) -> None:
    result, payload = _run_example_contract(cli_id, monkeypatch)

    assert result.project.game.name == expected_title
    _assert_json_runtime_boundary(result, payload)
    _assert_markdown_boundary_language(result.markdown)


def test_custom_source_metadata_remains_metadata_only(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    competitor_csv = (
        b"name,genre,platforms,positioning,differentiators,source_label,"
        b"source_url,source_type\n"
        b"Cipher Dash,Action roguelite,PC; Steam Deck,"
        b"a fast combat roguelite positioned around weapon routing,"
        b"responsive combat; route variety; weapon builds,"
        b"Competitor Metadata Alpha,https://example.com/cipher-dash,"
        b"official store page\n"
        b"Loop Archive,Action roguelite,PC; PlayStation,"
        b"a replayable action game positioned around curse tradeoffs,"
        b"stamina combat; curse tradeoffs; room variation,"
        b"Competitor Metadata Beta,https://example.com/loop-archive,\n"
    )
    feedback_csv = (
        b"source_label,source_url,source_type,feedback\n"
        b"Feedback Metadata Alpha,https://example.com/reviews/a,public review excerpt,"
        b"Responsive combat and weapon variety keep repeat runs interesting.\n"
        b"Feedback Metadata Beta,https://example.com/reviews/b,forum excerpt,"
        b"Character dialogue makes failed runs feel like story progress.\n"
        b"Feedback Metadata Gamma,,community note,"
        b"Some upgrade choices were hard to understand during first runs.\n"
        b"Feedback Metadata Delta,,,"
        b"Repeated rooms became familiar, but changing dialogue helped momentum.\n"
    )

    result = run_custom_analysis(
        project_title="Metadata Boundary Fixture",
        competitor_csv=competitor_csv,
        competitor_filename="competitors.csv",
        feedback_txt=feedback_csv,
        feedback_filename="player_feedback.csv",
    )
    payload = json.loads(result.json_export)
    competitors = payload["normalized_inputs"]["competitors"]
    feedback = payload["normalized_inputs"]["player_feedback"]
    metadata_markers = (
        "Competitor Metadata Alpha",
        "Competitor Metadata Beta",
        "Feedback Metadata Alpha",
        "Feedback Metadata Beta",
        "Feedback Metadata Gamma",
        "Feedback Metadata Delta",
        "official store page",
        "public review excerpt",
        "forum excerpt",
        "community note",
        "https://example.com/cipher-dash",
        "https://example.com/reviews/a",
        "https://example.com/reviews/b",
    )

    assert competitors[0]["source_type"] == "official store page"
    assert competitors[1]["source_type"] is None
    assert feedback[0]["source_url"] == "https://example.com/reviews/a"
    assert feedback[0]["source_type"] == "public review excerpt"
    assert feedback[2]["source_url"] is None
    assert feedback[2]["source_type"] == "community note"
    assert feedback[3]["source_type"] is None
    assert all(
        not _EVIDENCE_ID_PATTERN.fullmatch(value)
        for value in (
            competitors[0]["source_type"],
            feedback[0]["source_type"],
            feedback[1]["source_type"],
        )
    )

    _assert_json_runtime_boundary(result, payload)
    _assert_markdown_boundary_language(result.markdown)
    _assert_source_metadata_is_not_audit_evidence(payload, metadata_markers)
    source_register_text = json.dumps(
        payload["source_register"],
        ensure_ascii=False,
        sort_keys=True,
    )
    assert "official store page" in source_register_text
    assert "public review excerpt" in source_register_text
    assert "https://example.com/reviews/a" in source_register_text


def test_legacy_custom_competitor_csv_and_feedback_txt_contract(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    result = run_custom_analysis(
        project_title="Legacy Custom Fixture",
        competitor_csv=(SAMPLE_DIR / "competitors.csv").read_bytes(),
        competitor_filename="competitors.csv",
        feedback_txt=(SAMPLE_DIR / "player_feedback.txt").read_bytes(),
        feedback_filename="player_feedback.txt",
    )
    payload = json.loads(result.json_export)

    assert payload["schema_version"] == "3c.3"
    assert all(
        competitor["source_type"] is None
        for competitor in payload["normalized_inputs"]["competitors"]
    )
    assert all(
        feedback["source_url"] is None and feedback["source_type"] is None
        for feedback in payload["normalized_inputs"]["player_feedback"]
    )
    _assert_json_runtime_boundary(result, payload)


def test_top_level_backend_workspace_target_layout() -> None:
    repository_root = REPOSITORY_ROOT
    backend_root = BACKEND_ROOT
    environment_path = repository_root / ".codex" / "environments" / "environment.toml"
    environment_text = environment_path.read_text(encoding="utf-8")

    assert (backend_root / "pyproject.toml").is_file()
    assert (backend_root / "src" / "game_market_intel").is_dir()
    assert (backend_root / "tests").is_dir()
    assert (backend_root / "data").is_dir()
    assert (backend_root / "tools").is_dir()
    assert (backend_root / ".env.example").is_file()
    assert not (repository_root / "pyproject.toml").exists()
    for legacy_root_path in (
        "src",
        "tests",
        "data",
        "tools",
        "conftest.py",
        ".env.example",
    ):
        assert not (repository_root / legacy_root_path).exists()
    assert 'Join-Path $root "backend"' in environment_text
    assert 'Join-Path $backend ".venv\\Scripts\\python.exe"' in environment_text
    assert "Set-Location -LiteralPath $backend" in environment_text
    assert "Assert-GmiPythonAuthority -Root $backend" in environment_text
    assert 'RelativePath "src"' in environment_text
    assert (repository_root / "frontend").is_dir()
    assert (repository_root / "webextension").is_dir()

    import game_market_intel
    from game_market_intel.api.app import app

    assert game_market_intel.__name__ == "game_market_intel"
    assert app.title == "Game Market Intelligence Agent Local Backend"


@pytest.mark.parametrize("cli_id", ("hades", "trails-first-chapter"))
def test_cli_example_pack_runtime_boundary_smoke(
    cli_id: str,
    monkeypatch: MonkeyPatch,
) -> None:
    output_dir = ROOT / ".runtime-boundary-cli-outputs"
    output_dir.mkdir(exist_ok=True)
    markdown_out = output_dir / f"{cli_id}.md"
    json_out = output_dir / f"{cli_id}.json"

    try:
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
        assert payload["schema_version"] == "3c.3"
        assert payload["markdown"] == markdown
        assert {"analysis_trace", "executive_snapshot", "evidence_audit"} <= set(
            payload
        )
        assert "source_register" in payload
        _assert_mock_default_metadata(payload)
        _assert_evidence_audit_boundary(payload)
        _assert_source_register_boundary(payload)
        _assert_no_future_runtime_fields(payload)
        _assert_no_secret_or_private_path_markers(payload, markdown)
    finally:
        markdown_out.unlink(missing_ok=True)
        json_out.unlink(missing_ok=True)
        try:
            output_dir.rmdir()
        except OSError:
            pass
