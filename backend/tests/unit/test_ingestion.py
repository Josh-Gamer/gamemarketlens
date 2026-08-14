from pathlib import Path

import pytest

from game_market_intel.ingestion import (
    MAX_CUSTOM_CONTEXT_CHARS,
    MAX_UPLOAD_BYTES,
    CustomInputError,
    load_custom_inputs,
    load_sample_inputs,
    normalize_inputs,
    preview_custom_inputs,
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


def test_custom_input_preview_summarizes_feedback_txt_and_legacy_csv() -> None:
    competitor_csv, feedback_txt = _sample_uploads()

    preview = preview_custom_inputs(
        " Custom Hades ",
        competitor_csv,
        feedback_txt,
        target_market="North America",
        platforms="PC; Nintendo Switch",
        competitor_filename="competitors.csv",
        feedback_filename="player_feedback.txt",
    )

    assert preview.project_title == "Custom Hades"
    assert preview.competitor_display_label == "competitors.csv"
    assert preview.feedback_display_label == "player_feedback.txt"
    assert preview.competitor_input_kind == "CSV"
    assert preview.feedback_input_kind == "TXT"
    assert preview.competitor_record_count == 2
    assert preview.feedback_record_count == 4
    assert preview.required_competitor_columns_recognized == (
        "name",
        "genre",
        "platforms",
        "positioning",
        "differentiators",
        "source_label",
        "source_url",
    )
    assert preview.required_competitor_columns_missing == ()
    assert preview.competitor_source_type_column_present is False
    assert preview.competitor_source_type_values_present is False
    assert preview.competitor_source_label_count == 2
    assert preview.feedback_source_metadata_columns_recognized == ()
    assert preview.feedback_source_metadata_values_present is False
    assert preview.feedback_source_label_count == 4
    assert preview.context_fields[0].label == "Target market"
    assert preview.context_fields[0].supplied is True
    assert preview.context_fields[1].value == "PC, Nintendo Switch"


def test_custom_input_preview_summarizes_optional_source_metadata() -> None:
    _, feedback_txt = _sample_uploads()
    competitor_csv = (
        b"name,genre,platforms,positioning,differentiators,source_label,"
        b"source_url,source_type\n"
        b"Comparable Rival,Action roguelike,PC; Switch,Fast combat,"
        b"Weapon variety,Comparable source,"
        b"https://example.com/comparable-rival,store page\n"
        b"Second Rival,Action RPG,PC,Narrative-heavy runs,Story,"
        b"Second source,https://example.com/second-rival,\n"
    )
    feedback_csv = (
        b"source_label,source_url,source_type,feedback\n"
        b"CSV row 1,https://example.com/reviews/1,store review,"
        b"Responsive combat keeps runs interesting.\n"
        b"CSV row 2,,,Dialogue keeps story momentum.\n"
    )

    competitor_preview = preview_custom_inputs(
        "Custom Hades",
        competitor_csv,
        feedback_txt,
        competitor_filename="competitors.csv",
        feedback_filename="player_feedback.txt",
    )
    feedback_preview = preview_custom_inputs(
        "Custom Hades",
        competitor_csv,
        feedback_csv,
        competitor_filename="competitors.csv",
        feedback_filename="player_feedback.csv",
    )

    assert competitor_preview.competitor_source_type_column_present is True
    assert competitor_preview.competitor_source_type_values_present is True
    assert feedback_preview.feedback_input_kind == "CSV"
    assert feedback_preview.feedback_source_metadata_columns_recognized == (
        "source_url",
        "source_type",
    )
    assert feedback_preview.feedback_source_metadata_values_present is True
    assert feedback_preview.feedback_source_label_count == 2


def test_custom_input_preview_errors_remain_actionable() -> None:
    _, feedback_txt = _sample_uploads()

    with pytest.raises(ValueError, match="missing columns") as exc_info:
        preview_custom_inputs(
            "Custom Hades",
            b"name,genre\n",
            feedback_txt,
            competitor_filename="competitors.csv",
            feedback_filename="player_feedback.txt",
        )

    assert "source_label" in str(exc_info.value)


def test_custom_input_preview_has_no_project_storage_fields() -> None:
    competitor_csv, feedback_txt = _sample_uploads()

    preview = preview_custom_inputs(
        "Custom Hades",
        competitor_csv,
        feedback_txt,
        competitor_filename="competitors.csv",
        feedback_filename="player_feedback.txt",
    )
    serialized = repr(preview).lower()

    for forbidden in (
        "project_id",
        "storage_root",
        "manifest",
        "run_id",
        "markdown",
        "json_export",
        "generated_snapshot",
        "copied_raw_input",
    ):
        assert forbidden not in serialized


def test_custom_competitor_csv_preserves_optional_source_type_without_id_churn() -> (
    None
):
    _, feedback_txt = _sample_uploads()
    legacy_competitor_csv = (
        b"name,genre,platforms,positioning,differentiators,source_label,source_url\n"
        b"Comparable Rival,Action roguelike,PC; Switch,Fast replayable combat,"
        b"Weapon variety; Run pacing,Comparable source,"
        b"https://example.com/comparable-rival\n"
        b"Second Rival,Action RPG,PC,Narrative-heavy runs,Story momentum,"
        b"Second source,https://example.com/second-rival\n"
    )
    metadata_competitor_csv = (
        b"name,genre,platforms,positioning,differentiators,source_label,"
        b"source_url,source_type\n"
        b"Comparable Rival,Action roguelike,PC; Switch,Fast replayable combat,"
        b"Weapon variety; Run pacing,Comparable source,"
        b"https://example.com/comparable-rival, store   page \n"
        b"Second Rival,Action RPG,PC,Narrative-heavy runs,Story momentum,"
        b"Second source,https://example.com/second-rival,\n"
    )

    _, legacy_competitors, _ = load_custom_inputs(
        "Custom Hades",
        legacy_competitor_csv,
        feedback_txt,
        competitor_filename="legacy-competitors.csv",
        feedback_filename="custom.txt",
    )
    game, metadata_competitors, feedback = load_custom_inputs(
        "Custom Hades",
        metadata_competitor_csv,
        feedback_txt,
        competitor_filename="metadata-competitors.csv",
        feedback_filename="custom.txt",
    )
    legacy_project = normalize_inputs(game, legacy_competitors, feedback)
    metadata_project = normalize_inputs(game, metadata_competitors, feedback)

    assert metadata_project.competitors[0].source_type == "store page"
    assert metadata_project.competitors[1].source_type is None
    assert legacy_project.competitors[0].evidence_id == (
        metadata_project.competitors[0].evidence_id
    )
    assert legacy_project.competitors[1].evidence_id == (
        metadata_project.competitors[1].evidence_id
    )


def test_custom_feedback_csv_preserves_optional_source_metadata() -> None:
    competitor_csv, _ = _sample_uploads()
    feedback_csv = (
        b"source_label,source_url,source_type,feedback\n"
        b"CSV review row 1,https://example.com/reviews/1,store review,"
        b"The combat feels responsive and weapon variety keeps runs interesting.\n"
    )

    game, competitors, feedback = load_custom_inputs(
        "Custom Hades",
        competitor_csv,
        feedback_csv,
        competitor_filename="custom.csv",
        feedback_filename="player_feedback.csv",
    )
    project = normalize_inputs(game, competitors, feedback)
    feedback_record = project.player_feedback[0]

    assert feedback_record.source_label == "CSV review row 1"
    assert str(feedback_record.source_url) == "https://example.com/reviews/1"
    assert feedback_record.source_type == "store review"
    assert feedback_record.text == (
        "The combat feels responsive and weapon variety keeps runs interesting."
    )
    assert feedback_record.evidence_id.startswith("fb-")


def test_custom_feedback_csv_blank_optional_metadata_becomes_none() -> None:
    competitor_csv, _ = _sample_uploads()
    feedback_csv = (
        b"source_label,source_url,source_type,feedback\n"
        b"CSV review row 1,,,The combat feels responsive.\n"
    )

    _, _, feedback = load_custom_inputs(
        "Custom Hades",
        competitor_csv,
        feedback_csv,
        competitor_filename="custom.csv",
        feedback_filename="player_feedback.csv",
    )

    assert feedback[0].source_url is None
    assert feedback[0].source_type is None


@pytest.mark.parametrize(
    ("feedback_csv", "expected_error"),
    [
        (
            b"source_url,source_type,feedback\nhttps://example.com,review,Text",
            "source_label",
        ),
        (
            b"source_label,source_url,source_type\nSource,https://example.com,review",
            "feedback",
        ),
        (
            b"source_label,source_url,source_type,feedback\n"
            b",https://example.com,review,Text",
            "source_label",
        ),
        (
            b"source_label,source_url,source_type,feedback\n"
            b"Source,https://example.com,review,",
            "text",
        ),
    ],
)
def test_custom_feedback_csv_required_fields_are_actionable(
    feedback_csv: bytes, expected_error: str
) -> None:
    competitor_csv, _ = _sample_uploads()

    with pytest.raises(ValueError, match=expected_error):
        load_custom_inputs(
            "Custom Hades",
            competitor_csv,
            feedback_csv,
            competitor_filename="custom.csv",
            feedback_filename="player_feedback.csv",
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


def test_custom_input_error_preserves_cli_detail_and_controls_api_projection() -> None:
    _, feedback_txt = _sample_uploads()
    filename = "feedback character limit 1 MiB upload limit UTF-8.csv"

    with pytest.raises(CustomInputError) as exc_info:
        load_custom_inputs(
            "Custom Hades",
            b"name,genre\n",
            feedback_txt,
            competitor_filename=filename,
            feedback_filename="feedback.txt",
        )

    error = exc_info.value
    assert filename in str(error)
    assert error.kind == "input_validation"
    assert error.field == "competitors"
    assert error.api_message == "The competitor CSV could not be validated."
    assert filename not in error.api_message


def test_custom_context_error_has_exact_structured_field() -> None:
    competitor_csv, feedback_txt = _sample_uploads()

    with pytest.raises(CustomInputError) as exc_info:
        load_custom_inputs(
            "Custom Hades",
            competitor_csv,
            feedback_txt,
            business_question="x" * (MAX_CUSTOM_CONTEXT_CHARS + 1),
            competitor_filename="custom.csv",
            feedback_filename="custom.txt",
        )

    error = exc_info.value
    assert error.kind == "project_context"
    assert error.field == "business_question"
    assert error.api_message == str(error)
