import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any
from uuid import uuid4

from pytest import MonkeyPatch

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = ROOT / "data" / "sample"
OUTPUT_ROOT = ROOT / "pytest_cli_outputs"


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
        capture_output=True,
        text=True,
        check=False,
    )


def _make_output_dir(name: str) -> Path:
    output_dir = OUTPUT_ROOT / f"{name}-{uuid4().hex}"
    output_dir.mkdir(parents=True, exist_ok=False)
    return output_dir


def _remove_output_dir(output_dir: Path) -> None:
    if output_dir.is_relative_to(OUTPUT_ROOT) and output_dir.exists():
        shutil.rmtree(output_dir)


def _assert_cli_markdown_has_matrix(markdown: str, payload: dict[str, Any]) -> None:
    matrix_start = markdown.index("## Competitor comparison matrix")
    summary_start = markdown.index("## Mock cited competitor summary")
    matrix_section = markdown[matrix_start:summary_start]
    competitors = payload["normalized_inputs"]["competitors"]

    assert matrix_start < summary_start
    for competitor in competitors:
        evidence_id = competitor["evidence_id"]
        assert competitor["name"] in matrix_section
        assert competitor["genre"] in matrix_section
        assert ", ".join(competitor["platforms"]) in matrix_section
        assert competitor["positioning"] in matrix_section
        assert ", ".join(competitor["differentiators"]) in matrix_section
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
    for row in rows:
        assert set(row) == {
            "analysis_output",
            "item",
            "evidence_scope",
            "resolved_evidence_ids",
        }
        resolved_ids = row["resolved_evidence_ids"]
        assert resolved_ids
        assert set(resolved_ids) <= available_ids
        assert all(
            re.fullmatch(r"(cmp|fb)-[0-9a-f]{12}", evidence_id)
            for evidence_id in resolved_ids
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


def test_cli_sample_writes_markdown_and_json(
    monkeypatch: MonkeyPatch,
) -> None:
    output_dir = _make_output_dir("sample")
    try:
        markdown_out = output_dir / "reports" / "sample.md"
        json_out = output_dir / "reports" / "sample.json"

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
        markdown = markdown_out.read_text(encoding="utf-8")
        payload = json.loads(json_out.read_text(encoding="utf-8"))
        assert "# Hades market intelligence brief" in markdown
        assert payload["schema_version"] == "2m.1"
        _assert_cli_markdown_has_matrix(markdown, payload)
        assert "## Executive snapshot (analysis/inference)" in markdown
        assert (
            markdown.index("## Scope and limitations")
            < markdown.index("## Executive snapshot (analysis/inference)")
            < markdown.index("## Competitor comparison matrix")
        )
        assert payload["executive_snapshot"]["items"]
        assert "## Recommendation candidates (analysis/inference)" in markdown
        assert "## Evidence audit / citation coverage map" in markdown
        assert "Competitor summary claim" in markdown
        assert "Player-feedback theme" in markdown
        assert "Recommendation candidate" in markdown
        assert payload["recommendation_candidates"]
        _assert_cli_json_evidence_audit_resolves(payload)
        _assert_cli_json_analysis_trace(payload)
        assert payload["markdown"] == markdown
    finally:
        _remove_output_dir(output_dir)


def test_cli_custom_reuses_existing_analysis_service(
    monkeypatch: MonkeyPatch,
) -> None:
    output_dir = _make_output_dir("custom")
    try:
        markdown_out = output_dir / "custom.md"
        json_out = output_dir / "custom.json"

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
                "What positioning signals should be considered?",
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
        markdown = markdown_out.read_text(encoding="utf-8")
        payload = json.loads(json_out.read_text(encoding="utf-8"))
        assert "# Custom Hades market intelligence brief" in markdown
        assert payload["schema_version"] == "2m.1"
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
        assert (
            game["business_question"]
            == "What positioning signals should be considered?"
        )
        assert "## Project context (user-supplied)" in markdown
        assert "- Target market: North America" in markdown
        assert "not observed market facts" in markdown
        _assert_cli_markdown_has_matrix(markdown, payload)
        assert "## Executive snapshot (analysis/inference)" in markdown
        assert (
            markdown.index("## Scope and limitations")
            < markdown.index("## Executive snapshot (analysis/inference)")
            < markdown.index("## Competitor comparison matrix")
        )
        assert payload["executive_snapshot"]["items"]
        assert "## Recommendation candidates (analysis/inference)" in markdown
        assert "## Evidence audit / citation coverage map" in markdown
        assert "Competitor summary claim" in markdown
        assert "Player-feedback theme" in markdown
        assert "Recommendation candidate" in markdown
        assert payload["recommendation_candidates"]
        _assert_cli_json_evidence_audit_resolves(payload)
        _assert_cli_json_analysis_trace(payload)
        assert payload["markdown"] == markdown
    finally:
        _remove_output_dir(output_dir)


def test_cli_bad_custom_input_path_is_actionable(
    monkeypatch: MonkeyPatch,
) -> None:
    output_dir = _make_output_dir("bad-path")
    try:
        missing_csv = output_dir / "missing.csv"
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
                str(output_dir / "missing.md"),
                "--json-out",
                str(output_dir / "missing.json"),
            ],
            monkeypatch,
        )

        assert completed.returncode != 0
        assert "Could not read competitor CSV" in completed.stderr
        assert str(missing_csv) in completed.stderr
    finally:
        _remove_output_dir(output_dir)


def test_cli_malformed_custom_csv_is_actionable(
    monkeypatch: MonkeyPatch,
) -> None:
    output_dir = _make_output_dir("malformed")
    try:
        malformed_csv = output_dir / "malformed.csv"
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
                str(output_dir / "malformed.md"),
                "--json-out",
                str(output_dir / "malformed.json"),
            ],
            monkeypatch,
        )

        assert completed.returncode != 0
        assert "missing columns" in completed.stderr
        assert str(malformed_csv) in completed.stderr
    finally:
        _remove_output_dir(output_dir)
