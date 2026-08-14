"""Load bounded JSON, CSV, and TXT inputs for offline analysis."""

import csv
import json
from collections.abc import Sequence
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from game_market_intel.models import CompetitorInput, GameInput, PlayerFeedbackInput

MAX_UPLOAD_BYTES = 1024 * 1024
MAX_CUSTOM_CONTEXT_CHARS = 500
_NOT_SUPPLIED = "Not supplied by custom upload"

type CustomInputErrorKind = Literal[
    "input_recognition",
    "input_validation",
    "upload_limit",
    "project_context",
]
type CustomInputField = Literal[
    "title",
    "target_market",
    "platforms",
    "genre",
    "audience",
    "business_question",
    "competitors",
    "feedback",
]

_REQUIRED_COMPETITOR_COLUMN_ORDER = (
    "name",
    "genre",
    "platforms",
    "positioning",
    "differentiators",
    "source_label",
    "source_url",
)
_REQUIRED_COMPETITOR_COLUMNS = set(_REQUIRED_COMPETITOR_COLUMN_ORDER)
_REQUIRED_FEEDBACK_CSV_COLUMNS = {
    "source_label",
    "feedback",
}
_FEEDBACK_SOURCE_METADATA_COLUMNS = ("source_url", "source_type")


class CustomInputError(ValueError):
    """Structured custom-input failure with a controlled API-safe projection."""

    def __init__(
        self,
        message: str,
        *,
        kind: CustomInputErrorKind,
        field: CustomInputField,
        api_message: str,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.field = field
        self.api_message = api_message


@dataclass(frozen=True)
class CustomContextPreviewField:
    """Display-safe summary of one user-supplied custom context field."""

    label: str
    value: str
    supplied: bool


@dataclass(frozen=True)
class CustomInputPreview:
    """Display-safe recognition summary for custom competitor/feedback inputs."""

    project_title: str
    competitor_display_label: str
    feedback_display_label: str
    competitor_input_kind: Literal["CSV"]
    feedback_input_kind: Literal["TXT", "CSV"]
    competitor_record_count: int
    feedback_record_count: int
    required_competitor_columns_recognized: tuple[str, ...]
    required_competitor_columns_missing: tuple[str, ...]
    competitor_source_type_column_present: bool
    competitor_source_type_values_present: bool
    competitor_source_label_count: int
    feedback_source_metadata_columns_recognized: tuple[str, ...]
    feedback_source_metadata_values_present: bool
    feedback_source_label_count: int
    context_fields: tuple[CustomContextPreviewField, ...]


def _split_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(";") if item.strip())


def normalize_custom_title(project_title: str) -> str:
    """Normalize and validate a title for the shared Custom workflow."""

    title = project_title.strip()
    if not title:
        message = "Project/game title is required for a custom analysis"
        raise CustomInputError(
            message,
            kind="project_context",
            field="title",
            api_message="Project/game title is required for custom analysis.",
        )
    return title


def normalize_custom_context(
    value: str | None,
    field_label: str,
    field: CustomInputField,
) -> str:
    if value is None or not value.strip():
        return _NOT_SUPPLIED
    cleaned = " ".join(value.split())
    if len(cleaned) > MAX_CUSTOM_CONTEXT_CHARS:
        message = (
            f"{field_label} exceeds the {MAX_CUSTOM_CONTEXT_CHARS} character limit"
        )
        raise CustomInputError(
            message,
            kind="project_context",
            field=field,
            api_message=message,
        )
    return cleaned


def _clean_optional_metadata(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    return " ".join(value.split())


def normalize_custom_platforms(
    platforms: str | Sequence[str] | None,
) -> tuple[str, ...]:
    if platforms is None:
        return (_NOT_SUPPLIED,)
    raw_items = platforms.split(";") if isinstance(platforms, str) else platforms
    cleaned_items = tuple(
        dict.fromkeys(" ".join(item.split()) for item in raw_items if item.strip())
    )
    if not cleaned_items:
        return (_NOT_SUPPLIED,)
    joined = "; ".join(cleaned_items)
    if len(joined) > MAX_CUSTOM_CONTEXT_CHARS:
        message = f"Platforms exceeds the {MAX_CUSTOM_CONTEXT_CHARS} character limit"
        raise CustomInputError(
            message,
            kind="project_context",
            field="platforms",
            api_message=message,
        )
    return cleaned_items


def _load_game(path: Path) -> GameInput:
    try:
        payload: Any = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed game JSON in {path}: {exc.msg}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return GameInput.model_validate(payload)


def _csv_fieldnames(text: str) -> tuple[str, ...]:
    reader = csv.DictReader(StringIO(text, newline=""), strict=True)
    return tuple(reader.fieldnames or ())


def _validation_fields(exc: ValidationError) -> str:
    fields = {".".join(str(part) for part in error["loc"]) for error in exc.errors()}
    return ", ".join(sorted(fields)) or "record"


def _parse_competitors(text: str, source_name: str) -> tuple[CompetitorInput, ...]:
    reader = csv.DictReader(StringIO(text, newline=""), strict=True)
    try:
        columns = set(reader.fieldnames or ())
        missing = _REQUIRED_COMPETITOR_COLUMNS - columns
        if missing:
            raise ValueError(
                f"Competitor CSV {source_name} is missing columns: "
                + ", ".join(sorted(missing))
            )
        records: list[CompetitorInput] = []
        for row in reader:
            if not any(
                isinstance(value, str) and value.strip() for value in row.values()
            ):
                continue
            try:
                records.append(
                    CompetitorInput.model_validate(
                        {
                            "name": row.get("name") or "",
                            "genre": row.get("genre") or "",
                            "platforms": _split_list(row.get("platforms") or ""),
                            "positioning": row.get("positioning") or "",
                            "differentiators": _split_list(
                                row.get("differentiators") or ""
                            ),
                            "source_label": row.get("source_label") or "",
                            "source_url": row.get("source_url") or "",
                            "source_type": _clean_optional_metadata(
                                row.get("source_type")
                            ),
                        }
                    )
                )
            except ValidationError as exc:
                raise ValueError(
                    f"Competitor CSV {source_name} row {reader.line_num} has "
                    f"invalid fields: {_validation_fields(exc)}"
                ) from None
    except csv.Error:
        raise ValueError(
            f"Competitor CSV {source_name} is malformed near line {reader.line_num + 1}"
        ) from None
    if not records:
        raise ValueError(f"Competitor CSV {source_name} contains no records")
    return tuple(records)


def _parse_feedback_txt(text: str, source_name: str) -> tuple[PlayerFeedbackInput, ...]:
    records: list[PlayerFeedbackInput] = []
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        if not raw_line.strip():
            continue
        if "\t" not in raw_line:
            raise ValueError(
                f"Feedback TXT {source_name} line {line_number} must use "
                "<source label><TAB><feedback>"
            )
        source_label, feedback_text = raw_line.split("\t", maxsplit=1)
        try:
            records.append(
                PlayerFeedbackInput(source_label=source_label, text=feedback_text)
            )
        except ValidationError as exc:
            raise ValueError(
                f"Feedback TXT {source_name} line {line_number} has invalid "
                f"fields: {_validation_fields(exc)}"
            ) from None
    if not records:
        raise ValueError(f"Feedback TXT {source_name} contains no records")
    return tuple(records)


def _parse_feedback_csv(text: str, source_name: str) -> tuple[PlayerFeedbackInput, ...]:
    reader = csv.DictReader(StringIO(text, newline=""), strict=True)
    try:
        columns = set(reader.fieldnames or ())
        missing = _REQUIRED_FEEDBACK_CSV_COLUMNS - columns
        if missing:
            raise ValueError(
                f"Feedback CSV {source_name} is missing columns: "
                + ", ".join(sorted(missing))
            )
        records: list[PlayerFeedbackInput] = []
        for row in reader:
            if not any(
                isinstance(value, str) and value.strip() for value in row.values()
            ):
                continue
            try:
                records.append(
                    PlayerFeedbackInput.model_validate(
                        {
                            "source_label": row.get("source_label") or "",
                            "source_url": _clean_optional_metadata(
                                row.get("source_url")
                            ),
                            "source_type": _clean_optional_metadata(
                                row.get("source_type")
                            ),
                            "text": row.get("feedback") or "",
                        }
                    )
                )
            except ValidationError as exc:
                raise ValueError(
                    f"Feedback CSV {source_name} row {reader.line_num} has "
                    f"invalid fields: {_validation_fields(exc)}"
                ) from None
    except csv.Error:
        raise ValueError(
            f"Feedback CSV {source_name} is malformed near line {reader.line_num + 1}"
        ) from None
    if not records:
        raise ValueError(f"Feedback CSV {source_name} contains no records")
    return tuple(records)


def _decode_upload(
    contents: bytes,
    source_name: str,
    input_kind: str,
    *,
    field: Literal["competitors", "feedback"] | None = None,
) -> str:
    if not contents:
        message = f"{input_kind} {source_name} is empty"
        if field is not None:
            label = "competitors" if field == "competitors" else "feedback"
            raise CustomInputError(
                message,
                kind="input_recognition",
                field=field,
                api_message=f"The {label} file is empty.",
            )
        raise ValueError(message)
    if len(contents) > MAX_UPLOAD_BYTES:
        message = f"{input_kind} {source_name} exceeds the 1 MiB upload limit"
        if field is not None:
            label = "Competitor" if field == "competitors" else "Feedback"
            raise CustomInputError(
                message,
                kind="upload_limit",
                field=field,
                api_message=f"{label} file exceeds the 1 MiB upload limit.",
            )
        raise ValueError(message)
    try:
        return contents.decode("utf-8-sig")
    except UnicodeDecodeError:
        message = f"{input_kind} {source_name} must be UTF-8 encoded"
        if field is not None:
            label = "competitor CSV" if field == "competitors" else "feedback file"
            raise CustomInputError(
                message,
                kind="input_recognition",
                field=field,
                api_message=f"The {label} must be UTF-8 encoded.",
            ) from None
        raise ValueError(message) from None


def _parse_feedback_upload(
    contents: bytes,
    source_name: str,
    *,
    field: Literal["feedback"] | None = None,
) -> tuple[PlayerFeedbackInput, ...]:
    is_csv = Path(source_name).suffix.casefold() == ".csv"
    input_kind = "Feedback CSV" if is_csv else "Feedback TXT"
    text = _decode_upload(contents, source_name, input_kind, field=field)
    if is_csv:
        return _parse_feedback_csv(text, source_name)
    return _parse_feedback_txt(text, source_name)


def _context_preview_fields(game: GameInput) -> tuple[CustomContextPreviewField, ...]:
    context_values = (
        ("Target market", game.target_market),
        ("Platforms", ", ".join(game.platforms)),
        ("Genre", game.genre),
        ("Audience", game.audience),
        ("Business question", game.business_question),
    )
    return tuple(
        CustomContextPreviewField(
            label=label,
            value=value,
            supplied=value != _NOT_SUPPLIED,
        )
        for label, value in context_values
    )


def preview_custom_inputs(
    project_title: str,
    competitor_csv: bytes,
    feedback_txt: bytes,
    *,
    target_market: str | None = None,
    platforms: str | Sequence[str] | None = None,
    genre: str | None = None,
    audience: str | None = None,
    business_question: str | None = None,
    competitor_filename: str = "uploaded competitors.csv",
    feedback_filename: str = "uploaded player feedback.txt",
) -> CustomInputPreview:
    """Build a display-safe recognition preview using custom upload validation."""

    game, competitors, feedback = load_custom_inputs(
        project_title,
        competitor_csv,
        feedback_txt,
        competitor_filename=competitor_filename,
        feedback_filename=feedback_filename,
        target_market=target_market,
        platforms=platforms,
        genre=genre,
        audience=audience,
        business_question=business_question,
    )
    competitor_text = _decode_upload(
        competitor_csv,
        competitor_filename,
        "Competitor CSV",
        field="competitors",
    )
    feedback_is_csv = Path(feedback_filename).suffix.casefold() == ".csv"
    feedback_input_kind: Literal["TXT", "CSV"] = "CSV" if feedback_is_csv else "TXT"
    feedback_text = _decode_upload(
        feedback_txt,
        feedback_filename,
        "Feedback CSV" if feedback_is_csv else "Feedback TXT",
        field="feedback",
    )
    competitor_columns = set(_csv_fieldnames(competitor_text))
    feedback_columns = set(_csv_fieldnames(feedback_text)) if feedback_is_csv else set()

    return CustomInputPreview(
        project_title=game.name,
        competitor_display_label=competitor_filename,
        feedback_display_label=feedback_filename,
        competitor_input_kind="CSV",
        feedback_input_kind=feedback_input_kind,
        competitor_record_count=len(competitors),
        feedback_record_count=len(feedback),
        required_competitor_columns_recognized=tuple(
            column
            for column in _REQUIRED_COMPETITOR_COLUMN_ORDER
            if column in competitor_columns
        ),
        required_competitor_columns_missing=tuple(
            column
            for column in _REQUIRED_COMPETITOR_COLUMN_ORDER
            if column not in competitor_columns
        ),
        competitor_source_type_column_present="source_type" in competitor_columns,
        competitor_source_type_values_present=any(
            competitor.source_type is not None for competitor in competitors
        ),
        competitor_source_label_count=sum(
            1 for competitor in competitors if competitor.source_label
        ),
        feedback_source_metadata_columns_recognized=tuple(
            column
            for column in _FEEDBACK_SOURCE_METADATA_COLUMNS
            if column in feedback_columns
        ),
        feedback_source_metadata_values_present=any(
            item.source_url is not None or item.source_type is not None
            for item in feedback
        ),
        feedback_source_label_count=sum(1 for item in feedback if item.source_label),
        context_fields=_context_preview_fields(game),
    )


def load_custom_inputs(
    project_title: str,
    competitor_csv: bytes,
    feedback_txt: bytes,
    *,
    target_market: str | None = None,
    platforms: str | Sequence[str] | None = None,
    genre: str | None = None,
    audience: str | None = None,
    business_question: str | None = None,
    competitor_filename: str = "uploaded competitors.csv",
    feedback_filename: str = "uploaded player feedback.txt",
) -> tuple[GameInput, tuple[CompetitorInput, ...], tuple[PlayerFeedbackInput, ...]]:
    """Load bounded custom uploads without depending on a delivery framework."""

    title = normalize_custom_title(project_title)

    game = GameInput(
        name=title,
        genre=normalize_custom_context(genre, "Genre", "genre"),
        platforms=normalize_custom_platforms(platforms),
        target_market=normalize_custom_context(
            target_market, "Target market", "target_market"
        ),
        audience=normalize_custom_context(audience, "Audience", "audience"),
        business_question=normalize_custom_context(
            business_question, "Business question", "business_question"
        ),
        source_label="Custom upload project title",
    )
    competitor_text = _decode_upload(
        competitor_csv,
        competitor_filename,
        "Competitor CSV",
        field="competitors",
    )
    try:
        competitors = _parse_competitors(competitor_text, competitor_filename)
    except ValueError as exc:
        raise CustomInputError(
            str(exc),
            kind="input_validation",
            field="competitors",
            api_message="The competitor CSV could not be validated.",
        ) from None

    try:
        feedback = _parse_feedback_upload(
            feedback_txt,
            feedback_filename,
            field="feedback",
        )
    except CustomInputError:
        raise
    except ValueError as exc:
        raise CustomInputError(
            str(exc),
            kind="input_validation",
            field="feedback",
            api_message="The player-feedback upload could not be validated.",
        ) from None
    return game, competitors, feedback


def load_sample_inputs(
    sample_dir: Path,
) -> tuple[GameInput, tuple[CompetitorInput, ...], tuple[PlayerFeedbackInput, ...]]:
    """Load the complete bounded sample dataset from a directory."""

    return (
        _load_game(sample_dir / "game.json"),
        _parse_competitors(
            (sample_dir / "competitors.csv").read_text(encoding="utf-8-sig"),
            str(sample_dir / "competitors.csv"),
        ),
        _parse_feedback_txt(
            (sample_dir / "player_feedback.txt").read_text(encoding="utf-8"),
            str(sample_dir / "player_feedback.txt"),
        ),
    )
