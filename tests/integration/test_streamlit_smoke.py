from pathlib import Path

from pytest import MonkeyPatch
from streamlit.testing.v1 import AppTest

APP_PATH = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "game_market_intel"
    / "ui"
    / "streamlit_app.py"
)


def test_streamlit_sample_analysis_smoke(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    app = AppTest.from_file(str(APP_PATH)).run(timeout=10)
    assert not app.exception
    assert app.radio[0].value == "Bundled sample"
    assert app.radio[0].options == ["Bundled sample", "Custom upload"]

    app.button[0].click().run(timeout=10)

    assert not app.exception
    assert [metric.value for metric in app.metric] == ["2", "4", "4", "4", "4"]
    assert [item.value for item in app.subheader] == [
        "Executive snapshot (analysis/inference)",
        "Competitor comparison matrix",
        "Mock cited competitor summary",
        "Player feedback themes (analysis/inference)",
        "Opportunities and risks (analysis/inference)",
        "Recommendation candidates (analysis/inference)",
        "Evidence audit / citation coverage map",
        "Markdown report preview",
    ]
    assert len(app.get("download_button")) == 2


def _run_custom_app(
    monkeypatch: MonkeyPatch,
    competitor_csv: bytes,
    feedback_txt: bytes,
) -> AppTest:
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    app = AppTest.from_file(str(APP_PATH)).run(timeout=10)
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
    app.file_uploader[1].set_value(("player_feedback.txt", feedback_txt, "text/plain"))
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
    assert [metric.value for metric in app.metric] == ["2", "4", "4", "4", "4"]
    assert [item.value for item in app.subheader] == [
        "Executive snapshot (analysis/inference)",
        "Competitor comparison matrix",
        "Mock cited competitor summary",
        "Player feedback themes (analysis/inference)",
        "Opportunities and risks (analysis/inference)",
        "Recommendation candidates (analysis/inference)",
        "Evidence audit / citation coverage map",
        "Markdown report preview",
    ]
    assert len(app.get("download_button")) == 2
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
    assert '"schema_version": "2m.1"' in result.json_export
    assert "## Project context (user-supplied)" in result.markdown
    assert "## Executive snapshot (analysis/inference)" in result.markdown
    assert '"executive_snapshot": {' in result.json_export
    assert '"analysis_trace": {' in result.json_export
    assert "## Evidence audit / citation coverage map" in result.markdown
    assert '"evidence_audit": [' in result.json_export


def test_streamlit_custom_upload_handles_no_recommendation_candidates(
    monkeypatch: MonkeyPatch,
) -> None:
    competitor_csv = (
        APP_PATH.parents[3] / "data" / "sample" / "competitors.csv"
    ).read_bytes()
    feedback_txt = (
        APP_PATH.parents[3] / "data" / "sample" / "player_feedback.txt"
    ).read_bytes()

    def no_recommendation_candidates(project, opportunities_and_risks):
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
        assert not app.get("download_button")
