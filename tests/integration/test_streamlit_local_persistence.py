import json
from pathlib import Path

import pytest
from pytest import MonkeyPatch
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import Button

from game_market_intel.ingestion import preview_custom_inputs
from game_market_intel.models import AnalysisResult
from game_market_intel.services.analysis import run_custom_analysis
from game_market_intel.services.input_review import (
    custom_input_review_metadata_from_preview,
)
from game_market_intel.services.projects import ProjectPersistenceService
from game_market_intel.storage import CustomInputReviewMetadata
from game_market_intel.ui import streamlit_app as ui

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = ROOT / "data" / "sample"
APP_PATH = ROOT / "src" / "game_market_intel" / "ui" / "streamlit_app.py"


def _custom_result(monkeypatch: MonkeyPatch) -> AnalysisResult:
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


def _launch_mock_app(monkeypatch: MonkeyPatch) -> AppTest:
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    return AppTest.from_file(str(APP_PATH)).run(timeout=10)


def _set_text_input(app: AppTest, label: str, value: str) -> None:
    for text_input in app.text_input:
        if text_input.label == label:
            text_input.set_value(value)
            return
    raise AssertionError(f"Text input not found: {label}")


def _text_input_value(app: AppTest, label: str) -> str:
    for text_input in app.text_input:
        if text_input.label == label:
            return str(text_input.value)
    raise AssertionError(f"Text input not found: {label}")


def _button(app: AppTest, label: str) -> Button:
    for button in app.button:
        if button.label == label:
            return button
    raise AssertionError(f"Button not found: {label}")


def _table_text(app: AppTest) -> str:
    rendered: list[str] = []
    for table in app.table:
        value = table.value
        if hasattr(value, "to_csv"):
            rendered.append(value.to_csv(index=False))
        else:
            rendered.append(str(value))
    return "\n".join(rendered)


def _input_review_metadata() -> CustomInputReviewMetadata:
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
            "Value": ("Input review metadata was not stored for this older record."),
        }
    ]


def test_streamlit_saved_record_relink_context_values_skip_missing_fields(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    result = run_custom_analysis(
        project_title="Custom Hades",
        competitor_csv=(SAMPLE_DIR / "competitors.csv").read_bytes(),
        competitor_filename="competitors.csv",
        feedback_txt=(SAMPLE_DIR / "player_feedback.txt").read_bytes(),
        feedback_filename="player_feedback.txt",
        target_market="North America",
        platforms="PC; Nintendo Switch",
    )
    preview = preview_custom_inputs(
        project_title="Custom Hades",
        competitor_csv=(SAMPLE_DIR / "competitors.csv").read_bytes(),
        competitor_filename="competitors.csv",
        feedback_txt=(SAMPLE_DIR / "player_feedback.txt").read_bytes(),
        feedback_filename="player_feedback.txt",
        target_market="North America",
        platforms="PC; Nintendo Switch",
    )
    storage_root = tmp_path / "streamlit-records"

    project_id = ui._save_streamlit_custom_project(
        storage_root=storage_root,
        result=result,
        competitor_filename="competitors.csv",
        feedback_filename="player_feedback.txt",
        input_review_metadata=custom_input_review_metadata_from_preview(preview),
    )

    values = ui._custom_relink_context_values(
        ProjectPersistenceService(storage_root),
        project_id,
    )

    assert values[ui._CUSTOM_PROJECT_TITLE_STATE_KEY] == "Custom Hades"
    assert values[ui._CUSTOM_TARGET_MARKET_STATE_KEY] == "North America"
    assert values[ui._CUSTOM_PLATFORMS_STATE_KEY] == "PC; Nintendo Switch"
    assert values[ui._CUSTOM_GENRE_STATE_KEY] == ""
    assert values[ui._CUSTOM_AUDIENCE_STATE_KEY] == ""
    assert values[ui._CUSTOM_BUSINESS_QUESTION_STATE_KEY] == ""


def test_streamlit_saved_record_restore_uses_persisted_context_over_review_metadata(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    result = _custom_result(monkeypatch)
    inconsistent_review_metadata = _input_review_metadata().model_copy(
        update={
            "missing_project_context_fields": (
                "Target market",
                "Business question",
            ),
        }
    )
    storage_root = tmp_path / "streamlit-records"

    project_id = ui._save_streamlit_custom_project(
        storage_root=storage_root,
        result=result,
        competitor_filename="competitors.csv",
        feedback_filename="player_feedback.txt",
        input_review_metadata=inconsistent_review_metadata,
    )
    service = ProjectPersistenceService(storage_root)

    assert service.list_runs(project_id)[0].input_review_metadata == (
        inconsistent_review_metadata
    )
    values = ui._custom_relink_context_values(service, project_id)

    assert values[ui._CUSTOM_PROJECT_TITLE_STATE_KEY] == "Custom Hades"
    assert values[ui._CUSTOM_TARGET_MARKET_STATE_KEY] == "North America"
    assert values[ui._CUSTOM_PLATFORMS_STATE_KEY] == (
        "PC; Nintendo Switch; PlayStation; Xbox"
    )
    assert values[ui._CUSTOM_GENRE_STATE_KEY] == "Action roguelike"
    assert values[ui._CUSTOM_AUDIENCE_STATE_KEY] == (
        "Players interested in replayable combat"
    )
    assert values[ui._CUSTOM_BUSINESS_QUESTION_STATE_KEY] == (
        "What positioning signals should be considered?"
    )


def test_streamlit_saved_record_restore_prefills_context_and_requires_reupload(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    result = _custom_result(monkeypatch)
    storage_root = tmp_path / "streamlit-records"
    ui._save_streamlit_custom_project(
        storage_root=storage_root,
        result=result,
        competitor_filename="competitors.csv",
        feedback_filename="player_feedback.txt",
        input_review_metadata=_input_review_metadata(),
    )

    app = _launch_mock_app(monkeypatch)
    app.radio[0].set_value("Custom upload").run(timeout=10)
    _set_text_input(app, "Local project storage root", str(storage_root))
    app.run(timeout=10)

    captions = "\n".join(item.value for item in app.caption)
    tables = _table_text(app)
    assert "Use the selected saved record only to prefill display-safe" in captions
    assert "saved input review metadata is not treated as analysis input" in captions
    assert "Competitor input" in tables
    assert "CSV, 2 records" in tables
    assert "Player-feedback input" in tables
    assert "TXT, 4 records" in tables

    _button(app, "Use saved context for re-link / re-upload rerun").click().run(
        timeout=10
    )

    assert _text_input_value(app, "Project/game title") == "Custom Hades"
    assert _text_input_value(app, "Target market (optional)") == "North America"
    assert _text_input_value(app, "Platforms (optional)") == (
        "PC; Nintendo Switch; PlayStation; Xbox"
    )
    assert _text_input_value(app, "Genre (optional)") == "Action roguelike"
    assert _text_input_value(app, "Audience (optional)") == (
        "Players interested in replayable combat"
    )
    assert app.text_area[0].value == "What positioning signals should be considered?"
    assert any(
        "Saved context restored for a re-link / re-upload rerun" in item.value
        for item in app.info
    )

    _button(app, "Run custom analysis").click().run(timeout=10)

    assert not app.exception
    assert any("competitor CSV" in item.value for item in app.error)
    assert any("player-feedback TXT or CSV" in item.value for item in app.error)
    assert "analysis_result" not in app.session_state

    app.file_uploader[0].set_value(
        (
            "competitors.csv",
            (SAMPLE_DIR / "competitors.csv").read_bytes(),
            "text/csv",
        )
    )
    app.file_uploader[1].set_value(
        (
            "player_feedback.txt",
            (SAMPLE_DIR / "player_feedback.txt").read_bytes(),
            "text/plain",
        )
    )
    _button(app, "Run custom analysis").click().run(timeout=10)

    assert not app.exception
    assert not app.error
    rerun_result = app.session_state["analysis_result"]
    payload = json.loads(rerun_result.json_export)
    assert payload["schema_version"] == "3c.3"
    assert rerun_result.project.game.name == "Custom Hades"
    assert rerun_result.project.game.target_market == "North America"
    assert rerun_result.project.game.platforms == (
        "PC",
        "Nintendo Switch",
        "PlayStation",
        "Xbox",
    )
    serialized_payload = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    for forbidden in (
        "input_review_metadata",
        "storage_internal_reference",
        "project_id",
        "run_id",
        "generated_snapshot",
        "copied_raw_input",
    ):
        assert forbidden not in serialized_payload


def test_streamlit_saving_rerun_creates_new_metadata_record_without_mutation(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    result = _custom_result(monkeypatch)
    storage_root = tmp_path / "streamlit-records"
    original_project_id = ui._save_streamlit_custom_project(
        storage_root=storage_root,
        result=result,
        competitor_filename="competitors.csv",
        feedback_filename="player_feedback.txt",
        input_review_metadata=_input_review_metadata(),
    )
    service = ProjectPersistenceService(storage_root)
    original_manifest = service.read_project(original_project_id)
    original_runs = service.list_runs(original_project_id)

    rerun_project_id = ui._save_streamlit_custom_project(
        storage_root=storage_root,
        result=result,
        competitor_filename="relinked_competitors.csv",
        feedback_filename="relinked_player_feedback.txt",
        input_review_metadata=_input_review_metadata(),
    )

    assert rerun_project_id != original_project_id
    assert len(service.list_projects()) == 2
    assert service.read_project(original_project_id) == original_manifest
    assert service.list_runs(original_project_id) == original_runs
    assert service.read_project(rerun_project_id).title == "Custom Hades"

    serialized_storage = _serialized_storage(storage_root)
    competitor_csv = (SAMPLE_DIR / "competitors.csv").read_text(encoding="utf-8")
    assert competitor_csv not in serialized_storage
    for feedback_line in (
        (SAMPLE_DIR / "player_feedback.txt").read_text(encoding="utf-8").splitlines()
    ):
        source_label, feedback_text = feedback_line.split("\t", maxsplit=1)
        assert source_label not in serialized_storage
        assert feedback_text not in serialized_storage
    assert "markdown" not in serialized_storage.lower()
    assert "json_export" not in serialized_storage.lower()
    assert "generated_snapshot" not in serialized_storage.lower()
    assert "copied_raw_input" not in serialized_storage.lower()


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
