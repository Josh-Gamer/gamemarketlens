from pathlib import Path

from pytest import MonkeyPatch
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import DownloadButton

from game_market_intel.ingestion import preview_custom_inputs
from game_market_intel.models import (
    AnalysisResult,
    NormalizedProject,
    OpportunityRiskItem,
    RecommendationCandidate,
)
from game_market_intel.ui import streamlit_app as ui

APP_PATH = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "game_market_intel"
    / "ui"
    / "streamlit_app.py"
)
TRAILS_EXAMPLE_LABEL = "Trails in the Sky 1st Chapter offline example pack"
TEMPLATE_DOWNLOAD_LABELS = {
    "Download competitor CSV template",
    "Download player-feedback TXT template",
    "Download player-feedback CSV template",
}
EXPORT_DOWNLOAD_LABELS = {"Export Markdown", "Export JSON"}


def _launch_mock_app(monkeypatch: MonkeyPatch) -> AppTest:
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    return AppTest.from_file(str(APP_PATH)).run(timeout=10)


def _download_button_labels(app: AppTest) -> list[str]:
    labels: list[str] = []
    for button in app.get("download_button"):
        assert isinstance(button, DownloadButton)
        labels.append(button.label)
    return labels


def _text_input_labels(app: AppTest) -> list[str]:
    return [text_input.label for text_input in app.text_input]


def _table_text(app: AppTest) -> str:
    rendered: list[str] = []
    for table in app.table:
        value = table.value
        if hasattr(value, "to_csv"):
            rendered.append(value.to_csv(index=False))
        else:
            rendered.append(str(value))
    return "\n".join(rendered)


def _assert_custom_input_preview(
    app: AppTest,
    *,
    feedback_kind: str,
    feedback_metadata: str,
) -> None:
    markdown_values = [item.value for item in app.markdown]
    captions = "\n".join(item.value for item in app.caption)
    tables = _table_text(app)

    assert "**Custom input review preview**" in markdown_values
    assert "**Project context (user-supplied scope)**" in markdown_values
    assert "Factual input recognition only" in captions
    assert "no source scoring" in captions
    assert "dataset readiness scoring" in captions
    assert "source candidates" in captions
    assert "generated snapshot retention" in captions
    assert "competitors.csv" in tables
    assert "player_feedback" in tables
    assert "Competitor file" in tables
    assert "Player-feedback file" in tables
    assert "Required columns recognized" in tables
    assert "2/2 records" in tables
    assert "4/4 records" in tables
    assert feedback_kind in tables
    assert feedback_metadata in tables
    assert "Project context (user-supplied)" not in tables


def _assert_streamlit_result_sections(app: AppTest) -> None:
    assert [metric.value for metric in app.metric] == ["2", "4", "4", "4", "4"]
    assert [item.value for item in app.subheader] == [
        "Executive snapshot (analysis/inference)",
        "Competitor comparison matrix",
        "Mock cited competitor summary",
        "Player feedback themes (analysis/inference)",
        "Opportunities and risks (analysis/inference)",
        "Recommendation candidates (analysis/inference)",
        "Evidence audit / citation coverage map",
        "Source register",
        "Markdown report preview",
    ]
    assert EXPORT_DOWNLOAD_LABELS <= set(_download_button_labels(app))


def _assert_streamlit_export_contract(result: AnalysisResult) -> None:
    json_export = result.json_export
    assert '"schema_version": "3c.3"' in json_export
    assert '"executive_snapshot": {' in json_export
    assert '"analysis_trace": {' in json_export
    assert '"evidence_audit": [' in json_export
    assert '"source_register": [' in json_export
    assert result.summary.provider == "mock"


def test_streamlit_default_hades_example_smoke(monkeypatch: MonkeyPatch) -> None:
    app = _launch_mock_app(monkeypatch)
    assert not app.exception
    assert app.radio[0].value == "Example pack"
    assert app.radio[0].options == ["Example pack", "Custom upload"]
    assert app.selectbox[0].value == "Hades bundled sample"
    assert app.selectbox[0].options == [
        "Hades bundled sample",
        TRAILS_EXAMPLE_LABEL,
    ]
    assert not (TEMPLATE_DOWNLOAD_LABELS & set(_download_button_labels(app)))
    assert "Local project storage root" not in _text_input_labels(app)

    app.button[0].click().run(timeout=10)

    assert not app.exception
    assert not app.error
    _assert_streamlit_result_sections(app)
    result = app.session_state["analysis_result"]
    assert app.session_state["analysis_result_example_key"] == "hades_bundled_sample"
    assert result.project.game.name == "Hades"
    _assert_streamlit_export_contract(result)


def test_streamlit_trails_example_pack_smoke(monkeypatch: MonkeyPatch) -> None:
    app = _launch_mock_app(monkeypatch)
    app.selectbox[0].set_value(TRAILS_EXAMPLE_LABEL).run(timeout=10)
    assert any("not live research" in item.value for item in app.caption)
    assert not (TEMPLATE_DOWNLOAD_LABELS & set(_download_button_labels(app)))

    app.button[0].click().run(timeout=10)

    assert not app.exception
    assert not app.error
    _assert_streamlit_result_sections(app)
    result = app.session_state["analysis_result"]
    assert app.session_state["analysis_result_example_key"] == "trails_first_chapter"
    assert result.project.game.name == "Trails in the Sky 1st Chapter"
    assert result.project.game.target_market == "North America and Western Europe"
    assert result.project.game.platforms == (
        "Nintendo Switch",
        "Nintendo Switch 2",
        "PlayStation 5",
        "Steam",
    )
    assert result.project.game.genre == "JRPG remake"
    assert "Persona 3 Reload" in result.markdown
    assert "DRAGON QUEST III HD-2D Remake" in result.markdown
    _assert_streamlit_export_contract(result)


def test_streamlit_custom_upload_exposes_template_downloads_only_in_custom_mode(
    monkeypatch: MonkeyPatch,
) -> None:
    app = _launch_mock_app(monkeypatch)
    assert not (TEMPLATE_DOWNLOAD_LABELS & set(_download_button_labels(app)))

    app.radio[0].set_value("Custom upload").run(timeout=10)

    download_labels = set(_download_button_labels(app))
    assert TEMPLATE_DOWNLOAD_LABELS <= download_labels
    assert not (EXPORT_DOWNLOAD_LABELS & download_labels)
    assert "Local project storage root" in _text_input_labels(app)
    captions = "\n".join(item.value for item in app.caption)
    assert "display-safe metadata storage" in captions
    assert "explicit storage root" in captions
    assert "No raw uploads are copied" in captions
    assert "no generated Markdown/JSON snapshots are retained" in captions
    assert "re-link / re-upload rerun" in captions
    assert "cannot run analysis from saved metadata" in captions
    assert any("metadata-only project records" in item.value for item in app.info)


def _run_custom_app(
    monkeypatch: MonkeyPatch,
    competitor_csv: bytes,
    feedback_txt: bytes,
    *,
    feedback_filename: str = "player_feedback.txt",
    feedback_mime: str = "text/plain",
) -> AppTest:
    app = _launch_mock_app(monkeypatch)
    app.radio[0].set_value("Custom upload").run(timeout=10)
    app.text_input[0].set_value("Custom Hades")
    app.text_input[1].set_value("North America")
    app.text_input[2].set_value("PC; Nintendo Switch; PlayStation; Xbox")
    app.text_input[3].set_value("Action roguelike")
    app.text_input[4].set_value(
        "Players interested in replayable combat and narrative progression"
    )
    app.text_area[0].set_value("What positioning signals should be considered?")
    app.file_uploader[0].set_value(("competitors.csv", competitor_csv, "text/csv"))
    app.file_uploader[1].set_value((feedback_filename, feedback_txt, feedback_mime))
    app.button[0].click().run(timeout=10)
    return app


def test_streamlit_custom_upload_smoke(monkeypatch: MonkeyPatch) -> None:
    competitor_csv = (
        APP_PATH.parents[3] / "data" / "sample" / "competitors.csv"
    ).read_bytes()
    feedback_txt = (
        APP_PATH.parents[3] / "data" / "sample" / "player_feedback.txt"
    ).read_bytes()

    app = _run_custom_app(monkeypatch, competitor_csv, feedback_txt)

    assert not app.exception
    assert not app.error
    _assert_custom_input_preview(
        app,
        feedback_kind="TXT",
        feedback_metadata="Not applicable for TXT input",
    )
    _assert_streamlit_result_sections(app)
    result = app.session_state["analysis_result"]
    assert result.project.game.name == "Custom Hades"
    assert result.project.game.target_market == "North America"
    assert result.project.game.platforms == (
        "PC",
        "Nintendo Switch",
        "PlayStation",
        "Xbox",
    )
    assert result.project.game.genre == "Action roguelike"
    _assert_streamlit_export_contract(result)
    assert "## Project context (user-supplied)" in result.markdown
    assert "## Executive snapshot (analysis/inference)" in result.markdown
    assert "## Evidence audit / citation coverage map" in result.markdown
    assert "## Source register" in result.markdown


def test_streamlit_custom_upload_accepts_feedback_csv(
    monkeypatch: MonkeyPatch,
) -> None:
    competitor_csv = (
        APP_PATH.parents[3] / "data" / "sample" / "competitors.csv"
    ).read_bytes()
    feedback_csv = (
        b"source_label,source_url,source_type,feedback\n"
        b"CSV review row 1,https://example.com/reviews/1,store review,"
        b"Combat feels responsive and weapon variety keeps runs interesting.\n"
        b"CSV review row 2,,forum excerpt,"
        b"Dialogue makes failed runs feel like story progress.\n"
        b"CSV review row 3,https://example.com/reviews/3,,"
        b"Some upgrade choices were hard to understand during first runs.\n"
        b"CSV review row 4,,,"
        b"Repeated rooms became familiar but dialogue kept momentum.\n"
    )

    app = _run_custom_app(
        monkeypatch,
        competitor_csv,
        feedback_csv,
        feedback_filename="player_feedback.csv",
        feedback_mime="text/csv",
    )

    assert not app.exception
    assert not app.error
    _assert_custom_input_preview(
        app,
        feedback_kind="CSV",
        feedback_metadata="Present",
    )
    _assert_streamlit_result_sections(app)
    result = app.session_state["analysis_result"]
    assert result.project.player_feedback[0].source_type == "store review"
    assert str(result.project.player_feedback[0].source_url) == (
        "https://example.com/reviews/1"
    )
    assert result.project.player_feedback[1].source_url is None
    assert "Source type: store review" in result.markdown
    assert "Source URL: https://example.com/reviews/1" in result.markdown
    _assert_streamlit_export_contract(result)


def test_streamlit_custom_upload_preview_uses_display_safe_upload_labels() -> None:
    competitor_csv = (
        APP_PATH.parents[3] / "data" / "sample" / "competitors.csv"
    ).read_bytes()
    feedback_txt = (
        APP_PATH.parents[3] / "data" / "sample" / "player_feedback.txt"
    ).read_bytes()
    competitor_label = ui._safe_uploaded_filename(
        r"C:\Users\Private\competitors.csv",
        "competitors.csv",
    )
    feedback_label = ui._safe_uploaded_filename(
        "/Users/private/player_feedback.txt",
        "player_feedback.txt",
    )

    preview = preview_custom_inputs(
        "Custom Hades",
        competitor_csv,
        feedback_txt,
        competitor_filename=competitor_label,
        feedback_filename=feedback_label,
    )

    assert preview.competitor_display_label == "competitors.csv"
    assert preview.feedback_display_label == "player_feedback.txt"
    serialized = repr(preview)
    assert "C:\\Users\\Private" not in serialized
    assert "/Users/private" not in serialized
    assert ".env" not in serialized
    assert "raw_provider" not in serialized


def test_streamlit_custom_upload_handles_no_recommendation_candidates(
    monkeypatch: MonkeyPatch,
) -> None:
    competitor_csv = (
        APP_PATH.parents[3] / "data" / "sample" / "competitors.csv"
    ).read_bytes()
    feedback_txt = (
        APP_PATH.parents[3] / "data" / "sample" / "player_feedback.txt"
    ).read_bytes()

    def no_recommendation_candidates(
        project: NormalizedProject,
        opportunities_and_risks: tuple[OpportunityRiskItem, ...],
    ) -> tuple[RecommendationCandidate, ...]:
        return ()

    monkeypatch.setattr(
        "game_market_intel.services.analysis.analyze_recommendation_candidates",
        no_recommendation_candidates,
    )

    app = _run_custom_app(monkeypatch, competitor_csv, feedback_txt)

    assert not app.exception
    assert not app.error
    result = app.session_state["analysis_result"]
    assert result.recommendation_candidates == ()
    assert "No supported recommendation candidates" in result.markdown


def test_streamlit_custom_upload_errors_are_actionable(
    monkeypatch: MonkeyPatch,
) -> None:
    competitor_csv = (
        APP_PATH.parents[3] / "data" / "sample" / "competitors.csv"
    ).read_bytes()
    feedback_txt = (
        APP_PATH.parents[3] / "data" / "sample" / "player_feedback.txt"
    ).read_bytes()
    cases = (
        (b"", feedback_txt, "is empty"),
        (b"name,genre\n", feedback_txt, "missing columns"),
        (competitor_csv, b"missing tab", "must use"),
    )

    for uploaded_csv, uploaded_txt, expected_error in cases:
        app = _run_custom_app(monkeypatch, uploaded_csv, uploaded_txt)

        assert not app.exception
        assert len(app.error) == 1
        assert expected_error in app.error[0].value
        assert set(_download_button_labels(app)) == TEMPLATE_DOWNLOAD_LABELS
