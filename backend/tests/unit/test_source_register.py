from pydantic import AnyHttpUrl

from game_market_intel.analysis import build_source_register
from game_market_intel.ingestion import normalize_inputs
from game_market_intel.models import CompetitorInput, GameInput, PlayerFeedbackInput


def _project_inputs() -> tuple[
    GameInput,
    tuple[CompetitorInput, ...],
    tuple[PlayerFeedbackInput, ...],
]:
    return (
        GameInput(
            name="Source Register Fixture",
            genre="Action RPG",
            platforms=("PC",),
            target_market="North America",
            audience="Core players",
            business_question="Which supplied sources contributed evidence?",
            source_label="Unit fixture",
        ),
        (
            CompetitorInput(
                name="Shared Source Rival",
                genre="Action RPG",
                platforms=("PC",),
                positioning="Source-backed positioning.",
                differentiators=("Weapon variety",),
                source_label="Shared source",
                source_url=AnyHttpUrl("https://example.com/shared"),
            ),
            CompetitorInput(
                name="Second Rival",
                genre="Action roguelike",
                platforms=("PC", "Switch"),
                positioning="Second source-backed positioning.",
                differentiators=("Run variety",),
                source_label="Second competitor source",
                source_url=AnyHttpUrl("https://example.com/second-rival"),
                source_type="store page",
            ),
        ),
        (
            PlayerFeedbackInput(
                source_label="TXT feedback source",
                text="Combat feels responsive and replayable.",
            ),
            PlayerFeedbackInput(
                source_label="Shared source",
                source_url=AnyHttpUrl("https://example.com/shared"),
                text="Dialogue makes repeated runs feel like story progress.",
            ),
            PlayerFeedbackInput(
                source_label="CSV feedback source",
                source_url=AnyHttpUrl("https://example.com/reviews/1"),
                source_type="store review",
                text="Some upgrade choices were hard to understand.",
            ),
        ),
    )


def test_source_register_groups_by_supplied_source_metadata() -> None:
    project = normalize_inputs(*_project_inputs())

    rows = build_source_register(project)

    assert [row.source_label for row in rows] == [
        "Shared source",
        "Second competitor source",
        "TXT feedback source",
        "CSV feedback source",
    ]
    assert rows[0].source_type is None
    assert str(rows[0].source_url) == "https://example.com/shared"
    assert rows[0].evidence_scope == "competitor + player-feedback evidence"
    assert rows[0].evidence_ids == (
        project.competitors[0].evidence_id,
        project.player_feedback[1].evidence_id,
    )
    assert rows[1].source_type == "store page"
    assert rows[1].evidence_scope == "competitor evidence"
    assert rows[1].evidence_ids == (project.competitors[1].evidence_id,)
    assert rows[2].evidence_scope == "player-feedback evidence"
    assert rows[2].source_url is None
    assert rows[2].source_type is None
    assert rows[3].source_type == "store review"
    assert str(rows[3].source_url) == "https://example.com/reviews/1"
    assert rows[3].evidence_ids == (project.player_feedback[2].evidence_id,)

    normalized_evidence_ids = {item.evidence_id for item in project.competitors} | {
        item.evidence_id for item in project.player_feedback
    }
    registered_evidence_ids = {
        evidence_id for row in rows for evidence_id in row.evidence_ids
    }
    assert registered_evidence_ids == normalized_evidence_ids


def test_source_register_display_uses_clear_missing_values() -> None:
    project = normalize_inputs(*_project_inputs())

    txt_row = build_source_register(project)[2]

    assert txt_row.as_display_record() == {
        "Source label": "TXT feedback source",
        "Source type": "Not supplied",
        "Source URL": "Not supplied",
        "Evidence scope": "player-feedback evidence",
        "Evidence IDs": project.player_feedback[0].evidence_id,
    }
