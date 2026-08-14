import json
import os
import re
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any

from pytest import MonkeyPatch

from game_market_intel.services.projects import ProjectPersistenceService

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = ROOT / "data" / "sample"
TRAILS_EXAMPLE_DIR = ROOT / "data" / "examples" / "trails_first_chapter"
CUSTOM_BUSINESS_QUESTION = (
    "What positioning signals and risks should be considered for a premium "
    "roguelike launch?"
)
TRAILS_BUSINESS_QUESTION = (
    "What positioning signals and onboarding risks should be considered when "
    "evaluating a classic JRPG remake for modern audiences?"
)
SECRET_LIKE_MARKERS = (
    "OPENAI_API_KEY",
    ".env",
    "api_key",
    "token",
    "raw_provider",
    "raw provider",
    "provider_payload",
    "raw_response",
)
SECRET_LIKE_PATTERNS = (re.compile(r"(?<![A-Za-z])sk-[A-Za-z0-9_-]{8,}"),)
PERSISTENCE_EXPORT_KEYS = {
    "copied_raw_input",
    "copied_raw_inputs",
    "durable_run_history",
    "generated_snapshot",
    "generated_snapshots",
    "input_reference_id",
    "input_reference_ids",
    "input_references",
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


def _run_cli(
    args: list[str],
    monkeypatch: MonkeyPatch,
    *,
    provider: str = "mock",
) -> subprocess.CompletedProcess[str]:
    monkeypatch.setenv("GMI_PROVIDER", provider)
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


def _load_cli_outputs(
    markdown_out: Path,
    json_out: Path,
) -> tuple[str, dict[str, Any]]:
    assert markdown_out.is_file()
    assert json_out.is_file()
    assert markdown_out.stat().st_size > 0
    assert json_out.stat().st_size > 0
    markdown_bytes = markdown_out.read_bytes()
    json_bytes = json_out.read_bytes()
    assert markdown_bytes.endswith(b"\n")
    assert json_bytes.endswith(b"\n")
    assert b"\r" not in markdown_bytes
    assert b"\r" not in json_bytes
    return (
        markdown_bytes.decode("utf-8"),
        json.loads(json_bytes.decode("utf-8")),
    )


def _private_path_markers() -> tuple[str, ...]:
    paths = (str(ROOT), str(Path.home()))
    return tuple(
        marker.lower()
        for path in paths
        for marker in (path, path.replace("\\", "\\\\"))
        if marker
    ) + (".codex",)


def _assert_no_secret_or_private_path_markers(payload: dict[str, Any]) -> None:
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    serialized_lower = serialized.lower()
    for marker in SECRET_LIKE_MARKERS:
        assert marker.lower() not in serialized_lower
    for pattern in SECRET_LIKE_PATTERNS:
        assert pattern.search(serialized) is None
    for marker in _private_path_markers():
        assert marker not in serialized_lower


def _payload_keys(value: Any) -> set[str]:
    if isinstance(value, dict):
        return {str(key) for key in value} | {
            nested_key
            for nested in value.values()
            for nested_key in _payload_keys(nested)
        }
    if isinstance(value, list):
        return {nested_key for nested in value for nested_key in _payload_keys(nested)}
    return set()


def _assert_no_source_scoring_or_diagnostic_fields(payload: dict[str, Any]) -> None:
    keys = {key.lower() for key in _payload_keys(payload)}
    assert (
        not {
            "source_score",
            "source_rank",
            "input_quality_score",
            "upload_diagnostics",
            "validation_score",
            "acceptance_score",
            "dataset_readiness_score",
            "readiness_diagnostics",
        }
        & keys
    )


def _assert_no_persistence_metadata_in_outputs(
    markdown: str,
    payload: dict[str, Any],
    *private_paths: Path,
) -> None:
    keys = {key.lower() for key in _payload_keys(payload)}
    assert sorted(PERSISTENCE_EXPORT_KEYS & keys) == []

    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    serialized_lower = serialized.lower()
    markdown_lower = markdown.lower()
    for marker in PERSISTENCE_EXPORT_KEYS:
        assert marker not in serialized_lower
        assert marker not in markdown_lower
    for private_path in private_paths:
        private_markers = (
            str(private_path).lower(),
            str(private_path).replace("\\", "\\\\").lower(),
        )
        for marker in private_markers:
            assert marker not in serialized_lower
            assert marker not in markdown_lower


def _normalize_generated_markdown(markdown: str) -> str:
    return re.sub(r"- Generated: .+", "- Generated: <generated>", markdown)


def _normalized_payload_for_comparison(payload: dict[str, Any]) -> dict[str, Any]:
    normalized = deepcopy(payload)
    normalized["generated_at"] = "<generated>"
    normalized["analysis_trace"]["generated_at"] = "<generated>"
    normalized["markdown"] = _normalize_generated_markdown(normalized["markdown"])
    return normalized


def _parse_saved_project_id(stdout: str) -> str:
    match = re.search(r"Saved project: ([A-Za-z0-9._-]+)", stdout)
    assert match is not None, stdout
    return match.group(1)


def _assert_cli_markdown_export_contract(markdown: str) -> None:
    assert markdown
    assert "## Analysis trace" in markdown
    assert "## Executive snapshot" in markdown
    assert "## Evidence audit / citation coverage map" in markdown
    assert "## Source register" in markdown
    assert "## Evidence register" in markdown


def _markdown_table_cell(value: str) -> str:
    single_line = value.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    escaped = single_line.replace("\\", "\\\\")
    for character in ("`", "*", "_", "{", "}", "[", "]", "<", ">", "#", "|"):
        escaped = escaped.replace(character, f"\\{character}")
    return escaped


def _assert_cli_markdown_has_matrix(markdown: str, payload: dict[str, Any]) -> None:
    matrix_start = markdown.index("## Competitor comparison matrix")
    summary_start = markdown.index("## Mock cited competitor summary")
    matrix_section = markdown[matrix_start:summary_start]
    competitors = payload["normalized_inputs"]["competitors"]

    assert matrix_start < summary_start
    for competitor in competitors:
        evidence_id = competitor["evidence_id"]
        assert _markdown_table_cell(competitor["name"]) in matrix_section
        assert _markdown_table_cell(competitor["genre"]) in matrix_section
        assert (
            _markdown_table_cell(", ".join(competitor["platforms"])) in matrix_section
        )
        assert _markdown_table_cell(competitor["positioning"]) in matrix_section
        assert (
            _markdown_table_cell(", ".join(competitor["differentiators"]))
            in matrix_section
        )
        assert f"[{evidence_id}]" in matrix_section
        assert f"#### [{evidence_id}]" in markdown


def _assert_cli_json_evidence_audit_resolves(payload: dict[str, Any]) -> None:
    normalized_inputs = payload["normalized_inputs"]
    available_ids = {
        item["evidence_id"] for item in normalized_inputs["competitors"]
    } | {item["evidence_id"] for item in normalized_inputs["player_feedback"]}
    rows = payload["evidence_audit"]

    assert isinstance(rows, list)
    assert rows
    assert {
        "Competitor matrix row",
        "Competitor summary claim",
        "Player-feedback theme",
        "Opportunity finding",
        "Risk finding",
        "Recommendation candidate",
        "Executive snapshot",
    } <= {row["analysis_output"] for row in rows}
    assert "Analysis trace" not in {row["analysis_output"] for row in rows}
    assert "Source register" not in {row["analysis_output"] for row in rows}
    for row in rows:
        assert set(row) == {
            "analysis_output",
            "item",
            "evidence_scope",
            "resolved_evidence_ids",
        }
        audit_text = " ".join(
            row[field] for field in ("analysis_output", "item", "evidence_scope")
        ).lower()
        assert "analysis trace" not in audit_text
        assert "analysis_trace" not in audit_text
        resolved_ids = row["resolved_evidence_ids"]
        assert resolved_ids
        assert set(resolved_ids) <= available_ids
        assert all(
            re.fullmatch(r"(cmp|fb)-[0-9a-f]{12}", evidence_id)
            for evidence_id in resolved_ids
        )


def _assert_cli_json_source_register_resolves(payload: dict[str, Any]) -> None:
    normalized_inputs = payload["normalized_inputs"]
    available_ids = {
        item["evidence_id"] for item in normalized_inputs["competitors"]
    } | {item["evidence_id"] for item in normalized_inputs["player_feedback"]}
    rows = payload["source_register"]

    assert isinstance(rows, list)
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
        assert row["evidence_scope"] in {
            "competitor evidence",
            "player-feedback evidence",
            "competitor + player-feedback evidence",
        }
        evidence_ids = row["evidence_ids"]
        assert evidence_ids
        assert set(evidence_ids) <= available_ids
        assert all(
            re.fullmatch(r"(cmp|fb)-[0-9a-f]{12}", evidence_id)
            for evidence_id in evidence_ids
        )


def _assert_cli_json_executive_snapshot_resolves(payload: dict[str, Any]) -> None:
    normalized_inputs = payload["normalized_inputs"]
    available_ids = {
        item["evidence_id"] for item in normalized_inputs["competitors"]
    } | {item["evidence_id"] for item in normalized_inputs["player_feedback"]}
    snapshot = payload["executive_snapshot"]

    assert snapshot["classification"] == "analysis/inference"
    assert snapshot["items"]
    assert snapshot["coverage_note"]
    for item in snapshot["items"]:
        assert set(item) == {"label", "item_type", "summary", "evidence_ids"}
        evidence_ids = item["evidence_ids"]
        assert evidence_ids
        assert set(evidence_ids) <= available_ids
        assert all(
            re.fullmatch(r"(cmp|fb)-[0-9a-f]{12}", evidence_id)
            for evidence_id in evidence_ids
        )


def _assert_cli_json_analysis_trace(payload: dict[str, Any]) -> None:
    assert payload["analysis_trace"] == {
        "generated_at": payload["generated_at"],
        "provider": payload["competitor_summary"]["provider"],
        "model": payload["competitor_summary"]["model"],
        "prompt_version": payload["competitor_summary"]["prompt_version"],
        "feedback_analyzer_version": "deterministic-keyword-rules-v1",
        "opportunity_risk_analyzer_version": (
            "deterministic-opportunity-risk-rules-v1"
        ),
        "recommendation_candidate_analyzer_version": (
            "deterministic-recommendation-candidate-rules-v1"
        ),
        "executive_snapshot_analyzer_version": "deterministic-executive-snapshot-v1",
    }


def _assert_cli_json_export_contract(payload: dict[str, Any]) -> None:
    assert {
        "schema_version",
        "analysis_trace",
        "executive_snapshot",
        "evidence_audit",
        "source_register",
        "provider_metadata",
    } <= set(payload)
    assert payload["schema_version"] == "3c.3"
    assert payload["provider_metadata"] == {
        "provider": "mock",
        "model": payload["competitor_summary"]["model"],
        "prompt_version": payload["competitor_summary"]["prompt_version"],
        "mode": "offline",
    }
    assert payload["competitor_summary"]["provider"] == "mock"
    _assert_cli_json_analysis_trace(payload)
    _assert_cli_json_executive_snapshot_resolves(payload)
    _assert_cli_json_evidence_audit_resolves(payload)
    _assert_cli_json_source_register_resolves(payload)
    _assert_no_secret_or_private_path_markers(payload)


def test_cli_examples_list_displays_registered_example_packs(
    monkeypatch: MonkeyPatch,
) -> None:
    completed = _run_cli(["examples", "list"], monkeypatch)

    assert completed.returncode == 0, completed.stderr
    assert completed.stderr == ""
    assert "Available example packs:" in completed.stdout
    assert "hades" in completed.stdout
    assert "Hades bundled sample" in completed.stdout
    assert "trails-first-chapter" in completed.stdout
    assert "Trails in the Sky 1st Chapter offline example pack" in completed.stdout


def test_cli_examples_run_hades_writes_markdown_and_json(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    markdown_out = tmp_path / "hades-report.md"
    json_out = tmp_path / "hades-report.json"

    completed = _run_cli(
        [
            "examples",
            "run",
            "hades",
            "--markdown-out",
            str(markdown_out),
            "--json-out",
            str(json_out),
        ],
        monkeypatch,
    )

    assert completed.returncode == 0, completed.stderr
    markdown, payload = _load_cli_outputs(markdown_out, json_out)
    assert "# Hades market intelligence brief" in markdown
    _assert_cli_markdown_export_contract(markdown)
    _assert_cli_markdown_has_matrix(markdown, payload)
    _assert_cli_json_export_contract(payload)
    assert payload["schema_version"] == "3c.3"
    assert payload["markdown"] == markdown


def test_cli_examples_run_trails_first_chapter_writes_markdown_and_json(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    markdown_out = tmp_path / "trails-first-chapter-report.md"
    json_out = tmp_path / "trails-first-chapter-report.json"

    completed = _run_cli(
        [
            "examples",
            "run",
            "trails-first-chapter",
            "--markdown-out",
            str(markdown_out),
            "--json-out",
            str(json_out),
        ],
        monkeypatch,
    )

    assert completed.returncode == 0, completed.stderr
    markdown, payload = _load_cli_outputs(markdown_out, json_out)
    assert "# Trails in the Sky 1st Chapter market intelligence brief" in markdown
    _assert_cli_markdown_export_contract(markdown)
    _assert_cli_markdown_has_matrix(markdown, payload)
    _assert_cli_json_export_contract(payload)
    assert payload["schema_version"] == "3c.3"
    assert payload["markdown"] == markdown

    game = payload["normalized_inputs"]["game"]
    assert game["name"] == "Trails in the Sky 1st Chapter"
    assert game["target_market"] == "North America and Western Europe"
    assert game["business_question"] == TRAILS_BUSINESS_QUESTION
    assert "Persona 3 Reload" in markdown
    assert "DRAGON QUEST III HD-2D Remake" in markdown


def test_cli_examples_run_unknown_id_is_actionable(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    markdown_out = tmp_path / "unknown.md"
    json_out = tmp_path / "unknown.json"

    completed = _run_cli(
        [
            "examples",
            "run",
            "unknown-example",
            "--markdown-out",
            str(markdown_out),
            "--json-out",
            str(json_out),
        ],
        monkeypatch,
    )

    assert completed.returncode != 0
    assert "Unknown example pack ID: unknown-example" in completed.stderr
    assert "Available example pack IDs: hades, trails-first-chapter" in completed.stderr
    assert not markdown_out.exists()
    assert not json_out.exists()


def test_cli_sample_writes_markdown_and_json(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    markdown_out = tmp_path / "reports" / "sample.md"
    json_out = tmp_path / "reports" / "sample.json"

    completed = _run_cli(
        [
            "sample",
            "--markdown-out",
            str(markdown_out),
            "--json-out",
            str(json_out),
        ],
        monkeypatch,
    )

    assert completed.returncode == 0, completed.stderr
    markdown, payload = _load_cli_outputs(markdown_out, json_out)
    assert "# Hades market intelligence brief" in markdown
    _assert_cli_markdown_export_contract(markdown)
    _assert_cli_markdown_has_matrix(markdown, payload)
    assert (
        markdown.index("## Scope and limitations")
        < markdown.index("## Executive snapshot (analysis/inference)")
        < markdown.index("## Competitor comparison matrix")
    )
    assert "## Recommendation candidates (analysis/inference)" in markdown
    assert "Competitor summary claim" in markdown
    assert "Player-feedback theme" in markdown
    assert "Recommendation candidate" in markdown
    assert payload["recommendation_candidates"]
    _assert_cli_json_export_contract(payload)
    assert payload["markdown"] == markdown


def test_cli_custom_without_persistence_flags_does_not_create_storage(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    markdown_out = tmp_path / "custom.md"
    json_out = tmp_path / "custom.json"
    unused_storage_root = tmp_path / "project-storage"

    completed = _run_cli(
        [
            "custom",
            "--title",
            "Custom Hades",
            "--competitors",
            str(SAMPLE_DIR / "competitors.csv"),
            "--feedback",
            str(SAMPLE_DIR / "player_feedback.txt"),
            "--markdown-out",
            str(markdown_out),
            "--json-out",
            str(json_out),
        ],
        monkeypatch,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout == ""
    assert not unused_storage_root.exists()
    markdown, payload = _load_cli_outputs(markdown_out, json_out)
    _assert_cli_markdown_export_contract(markdown)
    _assert_cli_json_export_contract(payload)
    _assert_no_persistence_metadata_in_outputs(markdown, payload, unused_storage_root)


def test_cli_custom_preview_succeeds_for_feedback_txt_without_outputs_or_provider(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    private_inputs = tmp_path / "private inputs"
    private_inputs.mkdir()
    competitor_path = private_inputs / "competitors.csv"
    feedback_path = private_inputs / "player_feedback.txt"
    competitor_path.write_bytes((SAMPLE_DIR / "competitors.csv").read_bytes())
    feedback_path.write_bytes((SAMPLE_DIR / "player_feedback.txt").read_bytes())
    markdown_out = tmp_path / "should-not-exist.md"
    json_out = tmp_path / "should-not-exist.json"
    storage_root = tmp_path / "should-not-exist-storage"

    completed = _run_cli(
        [
            "custom-preview",
            "--title",
            "Custom Hades",
            "--target-market",
            "North America",
            "--platforms",
            "PC; Nintendo Switch",
            "--competitors",
            str(competitor_path),
            "--feedback",
            str(feedback_path),
        ],
        monkeypatch,
        provider="openai",
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stderr == ""
    assert "Custom input review preview" in completed.stdout
    assert "not analysis" in completed.stdout
    assert "provider calls" in completed.stdout
    assert "upload diagnostics scoring" in completed.stdout
    assert "dataset readiness scoring" in completed.stdout
    assert "source-candidate review" in completed.stdout
    assert "local project persistence" in completed.stdout
    assert "Project title: Custom Hades" in completed.stdout
    assert "Competitor input:" in completed.stdout
    assert "- Display label: competitors.csv" in completed.stdout
    assert "- Recognized kind: CSV" in completed.stdout
    assert "- Records: 2" in completed.stdout
    assert "- Missing required columns: None" in completed.stdout
    assert "- Source-label coverage: 2/2 records" in completed.stdout
    assert "- Optional source metadata: source_type: Not supplied" in completed.stdout
    assert "Player-feedback input:" in completed.stdout
    assert "- Display label: player_feedback.txt" in completed.stdout
    assert "- Recognized kind: TXT" in completed.stdout
    assert "- Records: 4" in completed.stdout
    assert (
        "- Optional source metadata: Not applicable for TXT input" in completed.stdout
    )
    assert "- Source-label coverage: 4/4 records" in completed.stdout
    assert "- Target market: Supplied - North America" in completed.stdout
    assert "- Platforms: Supplied - PC, Nintendo Switch" in completed.stdout
    assert "- Genre: Not supplied - Not supplied by custom upload" in completed.stdout
    assert str(tmp_path) not in completed.stdout
    assert "Responsive combat" not in completed.stdout
    assert not markdown_out.exists()
    assert not json_out.exists()
    assert not storage_root.exists()


def test_cli_custom_preview_succeeds_for_feedback_csv_and_source_metadata(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    competitor_csv = tmp_path / "competitors-with-source-type.csv"
    competitor_csv.write_text(
        "name,genre,platforms,positioning,differentiators,source_label,"
        "source_url,source_type\n"
        "Comparable Rival,Action roguelike,PC; Switch,Fast combat,"
        "Weapon variety,Comparable source,https://example.com/rival,store page\n"
        "Second Rival,Action RPG,PC,Narrative-heavy runs,Story,"
        "Second source,https://example.com/second,\n",
        encoding="utf-8",
    )
    feedback_csv = tmp_path / "player_feedback.csv"
    feedback_csv.write_text(
        "source_label,source_url,source_type,feedback\n"
        "CSV row 1,https://example.com/reviews/1,store review,"
        "Combat feels responsive and weapon variety keeps runs interesting.\n"
        "CSV row 2,,forum excerpt,"
        "Dialogue makes failed runs feel like story progress.\n",
        encoding="utf-8",
    )

    completed = _run_cli(
        [
            "custom-preview",
            "--title",
            "Custom Hades",
            "--genre",
            "Action roguelike",
            "--business-question",
            CUSTOM_BUSINESS_QUESTION,
            "--competitors",
            str(competitor_csv),
            "--feedback",
            str(feedback_csv),
        ],
        monkeypatch,
    )

    assert completed.returncode == 0, completed.stderr
    assert "- Display label: competitors-with-source-type.csv" in completed.stdout
    assert "- Optional source metadata: source_type: Present" in completed.stdout
    assert "Player-feedback input:" in completed.stdout
    assert "- Display label: player_feedback.csv" in completed.stdout
    assert "- Recognized kind: CSV" in completed.stdout
    assert "- Optional source metadata columns recognized: source_url, source_type" in (
        completed.stdout
    )
    assert "- Optional source metadata: Present" in completed.stdout
    assert "- Source-label coverage: 2/2 records" in completed.stdout
    assert "- Genre: Supplied - Action roguelike" in completed.stdout
    assert f"- Business question: Supplied - {CUSTOM_BUSINESS_QUESTION}" in (
        completed.stdout
    )
    assert "https://example.com/reviews/1" not in completed.stdout
    assert "Combat feels responsive" not in completed.stdout


def test_cli_custom_preview_rejects_local_persistence_flags(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    storage_root = tmp_path / "project-storage"

    completed = _run_cli(
        [
            "custom-preview",
            "--title",
            "Custom Hades",
            "--competitors",
            str(SAMPLE_DIR / "competitors.csv"),
            "--feedback",
            str(SAMPLE_DIR / "player_feedback.txt"),
            "--save-project",
            "--project-storage-root",
            str(storage_root),
        ],
        monkeypatch,
    )

    assert completed.returncode != 0
    assert "does not save local project records" in completed.stderr
    assert "--save-project" in completed.stderr
    assert "--project-storage-root" in completed.stderr
    assert not storage_root.exists()


def test_cli_custom_preview_bad_input_path_is_actionable(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    missing_csv = tmp_path / "missing.csv"

    completed = _run_cli(
        [
            "custom-preview",
            "--title",
            "Missing CSV",
            "--competitors",
            str(missing_csv),
            "--feedback",
            str(SAMPLE_DIR / "player_feedback.txt"),
        ],
        monkeypatch,
    )

    assert completed.returncode != 0
    assert "Could not read competitor CSV" in completed.stderr
    assert str(missing_csv) in completed.stderr


def test_cli_custom_preview_malformed_competitor_csv_is_actionable(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    malformed_csv = tmp_path / "malformed.csv"
    malformed_csv.write_text("name,genre\n", encoding="utf-8")

    completed = _run_cli(
        [
            "custom-preview",
            "--title",
            "Malformed CSV",
            "--competitors",
            str(malformed_csv),
            "--feedback",
            str(SAMPLE_DIR / "player_feedback.txt"),
        ],
        monkeypatch,
    )

    assert completed.returncode != 0
    assert "missing columns" in completed.stderr
    assert "malformed.csv" in completed.stderr
    assert "source_label" in completed.stderr


def test_cli_custom_reuses_existing_analysis_service(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    markdown_out = tmp_path / "custom.md"
    json_out = tmp_path / "custom.json"

    completed = _run_cli(
        [
            "custom",
            "--title",
            "Custom Hades",
            "--target-market",
            "North America",
            "--platforms",
            "PC; Nintendo Switch; PlayStation; Xbox",
            "--genre",
            "Action roguelike",
            "--audience",
            "Players interested in replayable combat and narrative progression",
            "--business-question",
            CUSTOM_BUSINESS_QUESTION,
            "--competitors",
            str(SAMPLE_DIR / "competitors.csv"),
            "--feedback",
            str(SAMPLE_DIR / "player_feedback.txt"),
            "--markdown-out",
            str(markdown_out),
            "--json-out",
            str(json_out),
        ],
        monkeypatch,
    )

    assert completed.returncode == 0, completed.stderr
    markdown, payload = _load_cli_outputs(markdown_out, json_out)
    assert "# Custom Hades market intelligence brief" in markdown
    game = payload["normalized_inputs"]["game"]
    assert game["name"] == "Custom Hades"
    assert game["target_market"] == "North America"
    assert game["platforms"] == [
        "PC",
        "Nintendo Switch",
        "PlayStation",
        "Xbox",
    ]
    assert game["genre"] == "Action roguelike"
    assert (
        game["audience"]
        == "Players interested in replayable combat and narrative progression"
    )
    assert game["business_question"] == CUSTOM_BUSINESS_QUESTION
    assert "## Project context (user-supplied)" in markdown
    assert "- Target market: North America" in markdown
    assert "not observed market facts" in markdown
    _assert_cli_markdown_export_contract(markdown)
    _assert_cli_markdown_has_matrix(markdown, payload)
    assert (
        markdown.index("## Scope and limitations")
        < markdown.index("## Executive snapshot (analysis/inference)")
        < markdown.index("## Competitor comparison matrix")
    )
    assert "## Recommendation candidates (analysis/inference)" in markdown
    assert "Competitor summary claim" in markdown
    assert "Player-feedback theme" in markdown
    assert "Recommendation candidate" in markdown
    assert payload["recommendation_candidates"]
    _assert_cli_json_export_contract(payload)
    assert payload["markdown"] == markdown


def test_cli_custom_save_project_writes_reference_only_project_record(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    private_inputs = tmp_path / "private inputs"
    private_inputs.mkdir()
    competitor_path = private_inputs / "competitors.csv"
    feedback_path = private_inputs / "player_feedback.txt"
    competitor_path.write_bytes((SAMPLE_DIR / "competitors.csv").read_bytes())
    feedback_path.write_bytes((SAMPLE_DIR / "player_feedback.txt").read_bytes())
    storage_root = tmp_path / "project-storage"
    no_save_markdown_out = tmp_path / "no-save.md"
    no_save_json_out = tmp_path / "no-save.json"
    saved_markdown_out = tmp_path / "saved.md"
    saved_json_out = tmp_path / "saved.json"

    no_save = _run_cli(
        [
            "custom",
            "--title",
            "Custom Hades",
            "--target-market",
            "North America",
            "--platforms",
            "PC; Nintendo Switch; PlayStation; Xbox",
            "--genre",
            "Action roguelike",
            "--audience",
            "Players interested in replayable combat and narrative progression",
            "--business-question",
            CUSTOM_BUSINESS_QUESTION,
            "--competitors",
            str(competitor_path),
            "--feedback",
            str(feedback_path),
            "--markdown-out",
            str(no_save_markdown_out),
            "--json-out",
            str(no_save_json_out),
        ],
        monkeypatch,
    )
    saved = _run_cli(
        [
            "custom",
            "--title",
            "Custom Hades",
            "--target-market",
            "North America",
            "--platforms",
            "PC; Nintendo Switch; PlayStation; Xbox",
            "--genre",
            "Action roguelike",
            "--audience",
            "Players interested in replayable combat and narrative progression",
            "--business-question",
            CUSTOM_BUSINESS_QUESTION,
            "--competitors",
            str(competitor_path),
            "--feedback",
            str(feedback_path),
            "--markdown-out",
            str(saved_markdown_out),
            "--json-out",
            str(saved_json_out),
            "--save-project",
            "--project-storage-root",
            str(storage_root),
        ],
        monkeypatch,
    )

    assert no_save.returncode == 0, no_save.stderr
    assert saved.returncode == 0, saved.stderr
    project_id = _parse_saved_project_id(saved.stdout)
    assert str(tmp_path) not in saved.stdout
    no_save_markdown, no_save_payload = _load_cli_outputs(
        no_save_markdown_out,
        no_save_json_out,
    )
    saved_markdown, saved_payload = _load_cli_outputs(
        saved_markdown_out,
        saved_json_out,
    )

    assert _normalize_generated_markdown(no_save_markdown) == (
        _normalize_generated_markdown(saved_markdown)
    )
    assert _normalized_payload_for_comparison(no_save_payload) == (
        _normalized_payload_for_comparison(saved_payload)
    )
    _assert_cli_json_export_contract(saved_payload)
    _assert_no_persistence_metadata_in_outputs(
        saved_markdown,
        saved_payload,
        competitor_path,
        feedback_path,
        storage_root,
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
    assert [
        reference.storage_internal_reference for reference in manifest.input_references
    ] == ["inputs/competitors.csv", "inputs/player_feedback.txt"]
    assert len(runs) == 1
    assert runs[0].provider_mode == "offline"
    assert runs[0].public_json_schema_version == "3c.3"
    assert runs[0].safe_analysis_trace.provider == "mock"
    assert runs[0].safe_analysis_trace.model == "deterministic-mock-v1"
    assert runs[0].input_review_metadata is not None
    assert runs[0].input_review_metadata.competitor_input_kind == "CSV"
    assert runs[0].input_review_metadata.feedback_input_kind == "TXT"
    assert runs[0].input_review_metadata.competitor_record_count == 2
    assert runs[0].input_review_metadata.feedback_record_count == 4

    serialized_storage = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted(storage_root.rglob("*.json"))
    )
    assert feedback_path.read_text(encoding="utf-8") not in serialized_storage
    assert str(competitor_path) not in serialized_storage
    assert str(feedback_path) not in serialized_storage
    assert "markdown" not in serialized_storage.lower()
    assert "json_export" not in serialized_storage.lower()
    assert "generated_snapshot" not in serialized_storage.lower()
    assert "copied_raw_input" not in serialized_storage.lower()
    storage_files = {
        path.relative_to(storage_root).as_posix()
        for path in storage_root.rglob("*")
        if path.is_file()
    }
    assert storage_files == {
        f"projects/{project_id}/manifest.json",
        f"projects/{project_id}/runs/{runs[0].run_id}.json",
    }


def test_cli_projects_list_show_and_delete_are_display_safe(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    storage_root = tmp_path / "private storage root"
    original_feedback_path = tmp_path / "private inputs" / "player_feedback.txt"
    original_feedback_path.parent.mkdir()
    original_feedback_path.write_text(
        "Original input remains user-owned", encoding="utf-8"
    )
    create_markdown = tmp_path / "create.md"
    create_json = tmp_path / "create.json"

    created = _run_cli(
        [
            "custom",
            "--title",
            "Custom Hades",
            "--competitors",
            str(SAMPLE_DIR / "competitors.csv"),
            "--feedback",
            str(SAMPLE_DIR / "player_feedback.txt"),
            "--markdown-out",
            str(create_markdown),
            "--json-out",
            str(create_json),
            "--save-project",
            "--project-storage-root",
            str(storage_root),
        ],
        monkeypatch,
    )
    assert created.returncode == 0, created.stderr
    project_id = _parse_saved_project_id(created.stdout)

    listed = _run_cli(
        ["projects", "list", "--project-storage-root", str(storage_root)],
        monkeypatch,
    )
    shown = _run_cli(
        ["projects", "show", project_id, "--project-storage-root", str(storage_root)],
        monkeypatch,
    )
    deleted = _run_cli(
        [
            "projects",
            "delete",
            project_id,
            "--project-storage-root",
            str(storage_root),
        ],
        monkeypatch,
    )

    assert listed.returncode == 0, listed.stderr
    assert project_id in listed.stdout
    assert "Custom Hades" in listed.stdout
    assert "runs 1" in listed.stdout
    assert shown.returncode == 0, shown.stderr
    assert "CLI competitor CSV input" in shown.stdout
    assert "CLI player-feedback TXT input" in shown.stdout
    assert "provider mode offline" in shown.stdout
    assert "schema 3c.3" in shown.stdout
    assert "Input review metadata:" in shown.stdout
    assert "Competitor input: CSV, 2 records" in shown.stdout
    assert "Player-feedback input: TXT, 4 records" in shown.stdout
    assert "storage_internal_reference" not in shown.stdout
    assert "inputs/competitors.csv" not in shown.stdout
    assert str(storage_root) not in listed.stdout + shown.stdout
    assert str(tmp_path) not in listed.stdout + shown.stdout
    assert deleted.returncode == 0, deleted.stderr
    assert "Removed storage-owned metadata records only" in deleted.stdout
    assert "Original input files were not deleted." in deleted.stdout
    assert "Generated Markdown/JSON outputs were not retained" in deleted.stdout
    assert original_feedback_path.exists()
    assert ProjectPersistenceService(storage_root).list_projects() == ()


def test_cli_projects_require_storage_root_and_reject_unsupported_commands(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    missing_root = _run_cli(["projects", "list"], monkeypatch)
    missing_project = _run_cli(
        [
            "projects",
            "show",
            "missing-project",
            "--project-storage-root",
            str(tmp_path / "very private storage"),
        ],
        monkeypatch,
    )

    assert missing_root.returncode != 0
    assert "--project-storage-root" in missing_root.stderr
    assert str(tmp_path) not in missing_root.stderr
    assert missing_project.returncode != 0
    assert "Project 'missing-project' was not found" in missing_project.stderr
    assert str(tmp_path) not in missing_project.stderr

    for args in (["projects", "run"], ["projects", "load"]):
        unsupported = _run_cli(args, monkeypatch)
        assert unsupported.returncode != 0
        assert "invalid choice" in unsupported.stderr


def test_cli_custom_accepts_competitor_csv_with_source_type_metadata(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    competitor_csv = tmp_path / "competitors-with-source-type.csv"
    competitor_csv.write_text(
        "name,genre,platforms,positioning,differentiators,source_label,"
        "source_url,source_type\n"
        "Dead Cells,Roguevania action platformer,PC; Nintendo Switch; PlayStation; "
        "Xbox; Mobile,a fast action platformer that combines roguelite runs with "
        "interconnected exploration,2D side-scrolling combat; unlockable weapons; "
        "route variation,Custom competitor source 1,https://dead-cells.com/,"
        "store page\n"
        "Curse of the Dead Gods,Action roguelite,PC; Nintendo Switch; PlayStation; "
        "Xbox,a temple-themed roguelite emphasizing curses and risk-reward combat,"
        "curse management; stamina-driven combat; relic builds,Custom competitor "
        "source 2,https://www.focus-entmt.com/en/games/curse-of-the-dead-gods,\n",
        encoding="utf-8",
    )
    markdown_out = tmp_path / "custom-competitor-source-type.md"
    json_out = tmp_path / "custom-competitor-source-type.json"

    completed = _run_cli(
        [
            "custom",
            "--title",
            "Custom Hades",
            "--competitors",
            str(competitor_csv),
            "--feedback",
            str(SAMPLE_DIR / "player_feedback.txt"),
            "--markdown-out",
            str(markdown_out),
            "--json-out",
            str(json_out),
        ],
        monkeypatch,
    )

    assert completed.returncode == 0, completed.stderr
    markdown, payload = _load_cli_outputs(markdown_out, json_out)
    competitors = payload["normalized_inputs"]["competitors"]
    source_rows = payload["source_register"]
    audit_section = markdown[
        markdown.index("## Evidence audit / citation coverage map") : markdown.index(
            "## Source register"
        )
    ]
    source_section = markdown[
        markdown.index("## Source register") : markdown.index("## Evidence register")
    ]

    assert payload["schema_version"] == "3c.3"
    assert competitors[0]["source_type"] == "store page"
    assert competitors[1]["source_type"] is None
    assert any(
        row["source_label"] == "Custom competitor source 1"
        and row["source_type"] == "store page"
        and row["evidence_scope"] == "competitor evidence"
        for row in source_rows
    )
    assert any(
        row["source_label"] == "Custom competitor source 2"
        and row["source_type"] is None
        for row in source_rows
    )
    assert "store page" in source_section
    assert "Not supplied" in source_section
    assert "store page" not in audit_section
    _assert_cli_markdown_export_contract(markdown)
    _assert_cli_markdown_has_matrix(markdown, payload)
    _assert_cli_json_export_contract(payload)
    _assert_no_source_scoring_or_diagnostic_fields(payload)
    assert payload["markdown"] == markdown


def test_cli_custom_accepts_feedback_csv_with_source_metadata(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    feedback_csv = tmp_path / "player_feedback.csv"
    feedback_csv.write_text(
        "source_label,source_url,source_type,feedback\n"
        "CSV review row 1,https://example.com/reviews/1,store review,"
        "Combat feels responsive and weapon variety keeps runs interesting.\n"
        "CSV review row 2,,forum excerpt,"
        "Dialogue makes failed runs feel like story progress.\n"
        "CSV review row 3,https://example.com/reviews/3,,"
        "Some upgrade choices were hard to understand during first runs.\n"
        "CSV review row 4,,,"
        "Repeated rooms became familiar but dialogue kept momentum.\n",
        encoding="utf-8",
    )
    markdown_out = tmp_path / "custom-csv-feedback.md"
    json_out = tmp_path / "custom-csv-feedback.json"

    completed = _run_cli(
        [
            "custom",
            "--title",
            "Custom Hades",
            "--competitors",
            str(SAMPLE_DIR / "competitors.csv"),
            "--feedback",
            str(feedback_csv),
            "--markdown-out",
            str(markdown_out),
            "--json-out",
            str(json_out),
        ],
        monkeypatch,
    )

    assert completed.returncode == 0, completed.stderr
    markdown, payload = _load_cli_outputs(markdown_out, json_out)
    feedback = payload["normalized_inputs"]["player_feedback"]
    audit_section = markdown[
        markdown.index("## Evidence audit / citation coverage map") : markdown.index(
            "## Source register"
        )
    ]
    source_section = markdown[
        markdown.index("## Source register") : markdown.index("## Evidence register")
    ]

    assert payload["schema_version"] == "3c.3"
    assert feedback[0]["source_label"] == "CSV review row 1"
    assert feedback[0]["source_url"] == "https://example.com/reviews/1"
    assert feedback[0]["source_type"] == "store review"
    assert feedback[1]["source_url"] is None
    assert feedback[2]["source_type"] is None
    assert "Source type: store review" in markdown
    assert "Source URL: https://example.com/reviews/1" in markdown
    assert "https://example.com/reviews/1" not in audit_section
    assert "https://example.com/reviews/1" in source_section
    assert "store review" in source_section
    _assert_cli_markdown_export_contract(markdown)
    _assert_cli_markdown_has_matrix(markdown, payload)
    _assert_cli_json_export_contract(payload)
    assert payload["markdown"] == markdown


def test_cli_custom_runs_trails_first_chapter_example_pack(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    markdown_out = tmp_path / "trails-first-chapter-report.md"
    json_out = tmp_path / "trails-first-chapter-report.json"

    completed = _run_cli(
        [
            "custom",
            "--title",
            "Trails in the Sky 1st Chapter",
            "--target-market",
            "North America and Western Europe",
            "--platforms",
            "Nintendo Switch; Nintendo Switch 2; PlayStation 5; Steam",
            "--genre",
            "JRPG remake",
            "--audience",
            (
                "Newcomers and returning JRPG players interested in story-rich "
                "classic series remakes"
            ),
            "--business-question",
            TRAILS_BUSINESS_QUESTION,
            "--competitors",
            str(TRAILS_EXAMPLE_DIR / "competitors.csv"),
            "--feedback",
            str(TRAILS_EXAMPLE_DIR / "player_feedback.txt"),
            "--markdown-out",
            str(markdown_out),
            "--json-out",
            str(json_out),
        ],
        monkeypatch,
    )

    assert completed.returncode == 0, completed.stderr
    markdown, payload = _load_cli_outputs(markdown_out, json_out)
    assert "# Trails in the Sky 1st Chapter market intelligence brief" in markdown
    _assert_cli_markdown_export_contract(markdown)
    _assert_cli_markdown_has_matrix(markdown, payload)
    _assert_cli_json_export_contract(payload)
    assert payload["markdown"] == markdown

    game = payload["normalized_inputs"]["game"]
    assert game["name"] == "Trails in the Sky 1st Chapter"
    assert game["target_market"] == "North America and Western Europe"
    assert game["platforms"] == [
        "Nintendo Switch",
        "Nintendo Switch 2",
        "PlayStation 5",
        "Steam",
    ]
    assert game["genre"] == "JRPG remake"
    assert game["business_question"] == TRAILS_BUSINESS_QUESTION

    competitor_names = {
        competitor["name"] for competitor in payload["normalized_inputs"]["competitors"]
    }
    assert {
        "Persona 3 Reload",
        "DRAGON QUEST III HD-2D Remake",
    } <= competitor_names
    assert "Persona 3 Reload" in markdown
    assert "DRAGON QUEST III HD-2D Remake" in markdown


def test_cli_bad_custom_input_path_is_actionable(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    missing_csv = tmp_path / "missing.csv"
    completed = _run_cli(
        [
            "custom",
            "--title",
            "Missing CSV",
            "--competitors",
            str(missing_csv),
            "--feedback",
            str(SAMPLE_DIR / "player_feedback.txt"),
            "--markdown-out",
            str(tmp_path / "missing.md"),
            "--json-out",
            str(tmp_path / "missing.json"),
        ],
        monkeypatch,
    )

    assert completed.returncode != 0
    assert "Could not read competitor CSV" in completed.stderr
    assert str(missing_csv) in completed.stderr


def test_cli_malformed_custom_csv_is_actionable(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    malformed_csv = tmp_path / "malformed.csv"
    malformed_csv.write_text("name,genre\n", encoding="utf-8")

    completed = _run_cli(
        [
            "custom",
            "--title",
            "Malformed CSV",
            "--competitors",
            str(malformed_csv),
            "--feedback",
            str(SAMPLE_DIR / "player_feedback.txt"),
            "--markdown-out",
            str(tmp_path / "malformed.md"),
            "--json-out",
            str(tmp_path / "malformed.json"),
        ],
        monkeypatch,
    )

    assert completed.returncode != 0
    assert "missing columns" in completed.stderr
    assert str(malformed_csv) in completed.stderr
