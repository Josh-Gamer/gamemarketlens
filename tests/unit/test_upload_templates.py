import csv
from io import StringIO
from pathlib import Path

from game_market_intel.ingestion import load_custom_inputs

TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "data" / "templates"
COMPETITOR_TEMPLATE = TEMPLATE_DIR / "competitors_template.csv"
FEEDBACK_TEMPLATE = TEMPLATE_DIR / "player_feedback_template.txt"
REQUIRED_COMPETITOR_COLUMNS = [
    "name",
    "genre",
    "platforms",
    "positioning",
    "differentiators",
    "source_label",
    "source_url",
]


def test_competitor_template_matches_required_custom_upload_columns() -> None:
    text = COMPETITOR_TEMPLATE.read_text(encoding="utf-8")
    reader = csv.DictReader(StringIO(text))
    rows = list(reader)

    assert reader.fieldnames == REQUIRED_COMPETITOR_COLUMNS
    assert len(rows) == 2
    assert all("Placeholder" in row["name"] for row in rows)
    assert all("Placeholder" in row["source_label"] for row in rows)


def test_player_feedback_template_uses_required_tab_delimited_format() -> None:
    lines = FEEDBACK_TEMPLATE.read_text(encoding="utf-8").splitlines()

    assert len(lines) == 3
    for line in lines:
        source_label, feedback = line.split("\t", maxsplit=1)
        assert source_label.startswith("Placeholder")
        assert feedback.startswith("Sample")


def test_custom_upload_templates_are_parseable_by_existing_ingestion() -> None:
    game, competitors, feedback = load_custom_inputs(
        "Template upload example",
        COMPETITOR_TEMPLATE.read_bytes(),
        FEEDBACK_TEMPLATE.read_bytes(),
        competitor_filename=COMPETITOR_TEMPLATE.name,
        feedback_filename=FEEDBACK_TEMPLATE.name,
    )

    assert game.name == "Template upload example"
    assert len(competitors) == 2
    assert len(feedback) == 3
