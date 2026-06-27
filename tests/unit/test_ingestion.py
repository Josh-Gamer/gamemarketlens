from pathlib import Path

import pytest

from game_market_intel.ingestion import (
    MAX_CUSTOM_CONTEXT_CHARS,
    MAX_UPLOAD_BYTES,
    load_custom_inputs,
    load_sample_inputs,
    normalize_inputs,
)

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


def test_normalization_assigns_stable_unique_evidence_ids() -> None:
    loaded = load_sample_inputs(SAMPLE_DIR)

    first = normalize_inputs(*loaded)
    second = normalize_inputs(*loaded)

    first_ids = [
        *(item.evidence_id for item in first.competitors),
        *(item.evidence_id for item in first.player_feedback),
    ]
    second_ids = [
        *(item.evidence_id for item in second.competitors),
        *(item.evidence_id for item in second.player_feedback),
    ]
    assert first_ids == second_ids
    assert len(first_ids) == len(set(first_ids))
    assert all(item.startswith(("cmp-", "fb-")) for item in first_ids)


def test_normalization_preserves_source_labels() -> None:
    game, competitors, feedback = load_sample_inputs(SAMPLE_DIR)

    normalized = normalize_inputs(game, competitors, feedback)

    assert normalized.game.source_label == game.source_label
    assert [item.source_label for item in normalized.competitors] == [
        item.source_label for item in competitors
    ]
    assert [item.source_label for item in normalized.player_feedback] == [
        item.source_label for item in feedback
    ]


def _sample_uploads() -> tuple[bytes, bytes]:
    return (
        (SAMPLE_DIR / "competitors.csv").read_bytes(),
        (SAMPLE_DIR / "player_feedback.txt").read_bytes(),
    )


def test_custom_uploads_reuse_parsers_and_use_explicit_missing_values() -> None:
    competitor_csv, feedback_txt = _sample_uploads()

    game, competitors, feedback = load_custom_inputs(
        "  Custom Hades  ",
        b"\xef\xbb\xbf" + competitor_csv,
        feedback_txt,
        competitor_filename="custom.csv",
        feedback_filename="custom.txt",
    )
    project = normalize_inputs(game, competitors, feedback)

    assert project.game.name == "Custom Hades"
    assert project.game.genre == "Not supplied by custom upload"
    assert project.game.platforms == ("Not supplied by custom upload",)
    assert project.game.target_market == "Not supplied by custom upload"
    assert project.game.audience == "Not supplied by custom upload"
    assert project.game.business_question == "Not supplied by custom upload"
    assert len(project.competitors) == 2
    assert len(project.player_feedback) == 4
    assert all(item.evidence_id.startswith("cmp-") for item in project.competitors)
    assert all(item.evidence_id.startswith("fb-") for item in project.player_feedback)


def test_custom_uploads_accept_supplied_project_context() -> None:
    competitor_csv, feedback_txt = _sample_uploads()

    game, competitors, feedback = load_custom_inputs(
        "Custom Hades",
        competitor_csv,
        feedback_txt,
        target_market="  North   America  ",
        platforms=" PC; Nintendo Switch; PC ",
        genre=" Action   roguelike ",
        audience=" Players interested in replayable combat ",
        business_question=" What positioning signals should be considered? ",
        competitor_filename="custom.csv",
        feedback_filename="custom.txt",
    )
    project = normalize_inputs(game, competitors, feedback)

    assert project.game.name == "Custom Hades"
    assert project.game.target_market == "North America"
    assert project.game.platforms == ("PC", "Nintendo Switch")
    assert project.game.genre == "Action roguelike"
    assert project.game.audience == "Players interested in replayable combat"
    assert (
        project.game.business_question
        == "What positioning signals should be considered?"
    )


@pytest.mark.parametrize(
    ("competitor_csv", "expected_error"),
    [
        (b"", "is empty"),
        (b"name,genre\n", "missing columns"),
        (b"\xff", "must be UTF-8 encoded"),
        (
            (SAMPLE_DIR / "competitors.csv").read_bytes().splitlines()[0]
            + b'\n"unterminated',
            "is malformed near line 2",
        ),
    ],
)
def test_custom_competitor_upload_errors_are_actionable(
    competitor_csv: bytes, expected_error: str
) -> None:
    _, feedback_txt = _sample_uploads()

    with pytest.raises(ValueError, match=expected_error):
        load_custom_inputs(
            "Custom Hades",
            competitor_csv,
            feedback_txt,
            competitor_filename="custom.csv",
            feedback_filename="custom.txt",
        )


@pytest.mark.parametrize(
    ("feedback_txt", "expected_error"),
    [
        (b"", "is empty"),
        (b"missing tab separator", "must use"),
        (b"\xff", "must be UTF-8 encoded"),
    ],
)
def test_custom_feedback_upload_errors_are_actionable(
    feedback_txt: bytes, expected_error: str
) -> None:
    competitor_csv, _ = _sample_uploads()

    with pytest.raises(ValueError, match=expected_error):
        load_custom_inputs(
            "Custom Hades",
            competitor_csv,
            feedback_txt,
            competitor_filename="custom.csv",
            feedback_filename="custom.txt",
        )


def test_custom_upload_limit_is_enforced() -> None:
    _, feedback_txt = _sample_uploads()

    with pytest.raises(ValueError, match="exceeds the 1 MiB upload limit"):
        load_custom_inputs(
            "Custom Hades",
            b"x" * (MAX_UPLOAD_BYTES + 1),
            feedback_txt,
            competitor_filename="large.csv",
            feedback_filename="custom.txt",
        )


def test_custom_context_limit_is_enforced() -> None:
    competitor_csv, feedback_txt = _sample_uploads()

    with pytest.raises(
        ValueError,
        match=f"Target market exceeds the {MAX_CUSTOM_CONTEXT_CHARS} character limit",
    ):
        load_custom_inputs(
            "Custom Hades",
            competitor_csv,
            feedback_txt,
            target_market="x" * (MAX_CUSTOM_CONTEXT_CHARS + 1),
            competitor_filename="custom.csv",
            feedback_filename="custom.txt",
        )


def test_custom_validation_error_does_not_echo_raw_row_content() -> None:
    header = (SAMPLE_DIR / "competitors.csv").read_bytes().splitlines()[0]
    sensitive_marker = b"credential-shaped-content"
    invalid_row = b'Bad,Genre,PC,"credential-shaped-content",Feature,Label,not-a-url'
    _, feedback_txt = _sample_uploads()

    with pytest.raises(ValueError) as exc_info:
        load_custom_inputs(
            "Custom Hades",
            header + b"\n" + invalid_row,
            feedback_txt,
            competitor_filename="custom.csv",
            feedback_filename="custom.txt",
        )

    assert "invalid fields: source_url" in str(exc_info.value)
    assert sensitive_marker.decode() not in str(exc_info.value)
