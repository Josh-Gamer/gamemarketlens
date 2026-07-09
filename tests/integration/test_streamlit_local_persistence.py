import json
from pathlib import Path

import pytest
from pytest import MonkeyPatch

from game_market_intel.ingestion import preview_custom_inputs
from game_market_intel.services.analysis import run_custom_analysis
from game_market_intel.services.input_review import (
    custom_input_review_metadata_from_preview,
)
from game_market_intel.services.projects import ProjectPersistenceService
from game_market_intel.ui import streamlit_app as ui

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = ROOT / "data" / "sample"


def _custom_result(monkeypatch: MonkeyPatch):
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    return run_custom_analysis(
        project_title="Custom Hades",
        competitor_csv=(SAMPLE_DIR / "competitors.csv").read_bytes(),
        competitor_filename="competitors.csv",
        feedback_txt=(SAMPLE_DIR / "player_feedback.txt").read_bytes(),
        feedback_filename="player_feedback.txt",
        target_market="North America",
        platforms="PC; Nintendo Switch; PlayStation; Xbox",
        genre="Action roguelike",
        audience="Players interested in replayable combat",
        business_question="What positioning signals should be considered?",
    )


def _input_review_metadata():
    preview = preview_custom_inputs(
        project_title="Custom Hades",
        competitor_csv=(SAMPLE_DIR / "competitors.csv").read_bytes(),
        competitor_filename="competitors.csv",
        feedback_txt=(SAMPLE_DIR / "player_feedback.txt").read_bytes(),
        feedback_filename="player_feedback.txt",
        target_market="North America",
        platforms="PC; Nintendo Switch; PlayStation; Xbox",
        genre="Action roguelike",
        audience="Players interested in replayable combat",
        business_question="What positioning signals should be considered?",
    )
    return custom_input_review_metadata_from_preview(preview)


def _serialized_storage(storage_root: Path) -> str:
    return "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted(storage_root.rglob("*.json"))
    )


def test_streamlit_custom_save_list_detail_delete_is_display_safe(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    result = _custom_result(monkeypatch)
    review_metadata = _input_review_metadata()
    storage_root = tmp_path / "streamlit-records"
    original_markdown = result.markdown
    original_payload = json.loads(result.json_export)

    project_id = ui._save_streamlit_custom_project(
        storage_root=storage_root,
        result=result,
        competitor_filename=r"C:\Users\Private\competitors.csv",
        feedback_filename="/Users/private/player_feedback.txt",
        input_review_metadata=review_metadata,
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
        "Streamlit browser upload: competitors.csv",
        "Streamlit browser upload: player_feedback.txt",
    ]
    assert all(
        reference.last_known_safe_metadata["input_kind"] == "browser_upload"
        for reference in manifest.input_references
    )
    assert len(runs) == 1
    assert runs[0].provider_mode == "offline"
    assert runs[0].public_json_schema_version == "3c.3"
    assert runs[0].safe_analysis_trace.provider == "mock"
    assert runs[0].safe_analysis_trace.model == "deterministic-mock-v1"
    assert runs[0].input_review_metadata == review_metadata

    summaries = ui._project_summary_rows(service)
    details = ui._project_detail_tables(service, project_id)
    assert summaries == [
        {
            "Project ID": project_id,
            "Title": "Custom Hades",
            "Updated": manifest.updated_at.isoformat(),
            "Runs": "1",
        }
    ]
    assert any(
        row["Display label"] == "Streamlit browser upload: competitors.csv"
        for row in details["inputs"]
    )
    assert details["runs"][0]["Schema"] == "3c.3"
    assert details["runs"][0]["Model"] == "deterministic-mock-v1"
    assert {row["Fact"]: row["Value"] for row in details["input_review"]} == {
        "Competitor input": "CSV, 2 records",
        "Required competitor columns present": (
            "name, genre, platforms, positioning, differentiators, "
            "source_label, source_url"
        ),
        "Required competitor columns missing": "None",
        "Competitor source-label coverage": "2/2 records",
        "Competitor optional source metadata": "source_type: Not supplied",
        "Player-feedback input": "TXT, 4 records",
        "Player-feedback metadata columns present": "None",
        "Player-feedback source-label coverage": "4/4 records",
        "Player-feedback optional source metadata": "Not applicable for TXT input",
        "Project context supplied": (
            "Target market, Platforms, Genre, Audience, Business question"
        ),
        "Project context missing": "None",
    }

    serialized_storage = _serialized_storage(storage_root)
    competitor_csv = (SAMPLE_DIR / "competitors.csv").read_text(encoding="utf-8")
    feedback_lines = (
        (SAMPLE_DIR / "player_feedback.txt").read_text(encoding="utf-8").splitlines()
    )
    assert competitor_csv not in serialized_storage
    for line in feedback_lines:
        source_label, feedback_text = line.split("\t", maxsplit=1)
        assert source_label not in serialized_storage
        assert feedback_text not in serialized_storage
    for forbidden in (
        "markdown",
        "json_export",
        "generated_snapshot",
        "copied_raw_input",
        "api_key",
        "credential",
        "C:\\Users\\Private",
        "/Users/private",
    ):
        assert forbidden.lower() not in serialized_storage.lower()

    assert result.markdown == original_markdown
    assert json.loads(result.json_export) == original_payload
    assert original_payload["schema_version"] == "3c.3"
    assert original_payload["provider_metadata"]["provider"] == "mock"

    service.delete_project(project_id)
    assert service.list_projects() == ()


def test_streamlit_project_detail_tables_handle_missing_input_review_metadata(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    result = _custom_result(monkeypatch)
    storage_root = tmp_path / "streamlit-records"

    project_id = ui._save_streamlit_custom_project(
        storage_root=storage_root,
        result=result,
        competitor_filename="competitors.csv",
        feedback_filename="player_feedback.txt",
    )

    details = ui._project_detail_tables(
        ProjectPersistenceService(storage_root),
        project_id,
    )

    assert details["input_review"] == [
        {
            "Run ID": details["runs"][0]["Run ID"],
            "Fact": "Input review metadata",
            "Value": "Not stored for this record.",
        }
    ]


def test_streamlit_persistence_helpers_require_explicit_root_and_classify_uploads() -> (
    None
):
    with pytest.raises(ValueError, match="explicit local project storage root"):
        ui._explicit_storage_root("   ")

    references = ui._streamlit_input_references(
        competitor_filename="competitors.csv",
        feedback_filename="player_feedback.csv",
    )

    assert references[0].kind == "competitor_csv"
    assert references[1].kind == "feedback_csv"
    assert references[1].display_label == (
        "Streamlit browser upload: player_feedback.csv"
    )
    assert references[1].last_known_safe_metadata == {
        "filename": "player_feedback.csv",
        "input_kind": "browser_upload",
        "extension": ".csv",
    }
    assert references[1].storage_internal_reference == (
        "streamlit-upload-labels/player-feedback"
    )
