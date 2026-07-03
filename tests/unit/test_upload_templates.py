import csv
from io import StringIO
from pathlib import Path

from game_market_intel.ingestion import load_custom_inputs

TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "data" / "templates"
COMPETITOR_TEMPLATE = TEMPLATE_DIR / "competitors_template.csv"
FEEDBACK_TXT_TEMPLATE = TEMPLATE_DIR / "player_feedback_template.txt"
FEEDBACK_CSV_TEMPLATE = TEMPLATE_DIR / "player_feedback_template.csv"
COMPETITOR_TEMPLATE_COLUMNS = [
    "name",
    "genre",
    "platforms",
    "positioning",
    "differentiators",
    "source_label",
    "source_url",
    "source_type",
]


def test_competitor_template_includes_optional_source_type_column() -> None:
    text = COMPETITOR_TEMPLATE.read_text(encoding="utf-8")
    reader = csv.DictReader(StringIO(text))
    rows = list(reader)

    assert reader.fieldnames == COMPETITOR_TEMPLATE_COLUMNS
    assert len(rows) == 2
    assert all("Placeholder" in row["name"] for row in rows)
    assert all("Placeholder" in row["source_label"] for row in rows)
    assert rows[0]["source_type"] == "store page"
    assert rows[1]["source_type"] == ""


def test_player_feedback_template_uses_required_tab_delimited_format() -> None:
    lines = FEEDBACK_TXT_TEMPLATE.read_text(encoding="utf-8").splitlines()

    assert len(lines) == 3
    for line in lines:
        source_label, feedback = line.split("\t", maxsplit=1)
        assert source_label.startswith("Placeholder")
        assert feedback.startswith("Sample")


def test_custom_upload_templates_are_parseable_by_existing_ingestion() -> None:
    game, competitors, feedback = load_custom_inputs(
        "Template upload example",
        COMPETITOR_TEMPLATE.read_bytes(),
        FEEDBACK_TXT_TEMPLATE.read_bytes(),
        competitor_filename=COMPETITOR_TEMPLATE.name,
        feedback_filename=FEEDBACK_TXT_TEMPLATE.name,
    )

    assert game.name == "Template upload example"
    assert len(competitors) == 2
    assert len(feedback) == 3


def test_player_feedback_csv_template_matches_metadata_format() -> None:
    text = FEEDBACK_CSV_TEMPLATE.read_text(encoding="utf-8")
    reader = csv.DictReader(StringIO(text))
    rows = list(reader)

    assert reader.fieldnames == [
        "source_label",
        "source_url",
        "source_type",
        "feedback",
    ]
    assert len(rows) == 3
    assert all(row["source_label"].startswith("Placeholder") for row in rows)
    assert rows[1]["source_url"] == ""
    assert rows[2]["source_type"] == ""


def test_player_feedback_csv_template_is_parseable_by_existing_ingestion() -> None:
    _, _, feedback = load_custom_inputs(
        "Template upload example",
        COMPETITOR_TEMPLATE.read_bytes(),
        FEEDBACK_CSV_TEMPLATE.read_bytes(),
        competitor_filename=COMPETITOR_TEMPLATE.name,
        feedback_filename=FEEDBACK_CSV_TEMPLATE.name,
    )

    assert len(feedback) == 3
    assert str(feedback[0].source_url) == "https://example.com/reviews/placeholder-1"
    assert feedback[0].source_type == "store review"
    assert feedback[1].source_url is None
    assert feedback[2].source_type is None
