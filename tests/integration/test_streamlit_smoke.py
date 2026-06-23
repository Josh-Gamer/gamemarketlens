from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "game_market_intel"
    / "ui"
    / "streamlit_app.py"
)


def test_streamlit_sample_analysis_smoke() -> None:
    app = AppTest.from_file(str(APP_PATH)).run()
    assert not app.exception

    app.button[0].click().run()

    assert not app.exception
    assert [metric.value for metric in app.metric] == ["2", "4", "4"]
    assert [item.value for item in app.subheader] == [
        "Mock cited competitor summary",
        "Player feedback themes (analysis/inference)",
        "Markdown report preview",
    ]
    assert len(app.get("download_button")) == 2
