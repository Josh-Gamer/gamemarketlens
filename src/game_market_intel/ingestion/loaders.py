"""Load bounded JSON, CSV, and TXT inputs for offline analysis."""

import csv
import json
from collections.abc import Sequence
from io import StringIO
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from game_market_intel.models import CompetitorInput, GameInput, PlayerFeedbackInput

MAX_UPLOAD_BYTES = 1024 * 1024
MAX_CUSTOM_CONTEXT_CHARS = 500
_NOT_SUPPLIED = "Not supplied by custom upload"

_REQUIRED_COMPETITOR_COLUMNS = {
    "name",
    "genre",
    "platforms",
    "positioning",
    "differentiators",
    "source_label",
    "source_url",
}
_REQUIRED_FEEDBACK_CSV_COLUMNS = {
    "source_label",
    "feedback",
}


def _split_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(";") if item.strip())


def _clean_custom_context(value: str | None, field_label: str) -> str:
    if value is None or not value.strip():
        return _NOT_SUPPLIED
    cleaned = " ".join(value.split())
    if len(cleaned) > MAX_CUSTOM_CONTEXT_CHARS:
        raise ValueError(
            f"{field_label} exceeds the {MAX_CUSTOM_CONTEXT_CHARS} character limit"
        )
    return cleaned


def _clean_optional_metadata(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    return " ".join(value.split())


def _clean_custom_platforms(platforms: str | Sequence[str] | None) -> tuple[str, ...]:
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
        raise ValueError(
            f"Platforms exceeds the {MAX_CUSTOM_CONTEXT_CHARS} character limit"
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


def _decode_upload(contents: bytes, source_name: str, input_kind: str) -> str:
    if not contents:
        raise ValueError(f"{input_kind} {source_name} is empty")
    if len(contents) > MAX_UPLOAD_BYTES:
        raise ValueError(f"{input_kind} {source_name} exceeds the 1 MiB upload limit")
    try:
        return contents.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"{input_kind} {source_name} must be UTF-8 encoded") from None


def _parse_feedback_upload(
    contents: bytes,
    source_name: str,
) -> tuple[PlayerFeedbackInput, ...]:
    is_csv = Path(source_name).suffix.casefold() == ".csv"
    input_kind = "Feedback CSV" if is_csv else "Feedback TXT"
    text = _decode_upload(contents, source_name, input_kind)
    if is_csv:
        return _parse_feedback_csv(text, source_name)
    return _parse_feedback_txt(text, source_name)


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

    title = project_title.strip()
    if not title:
        raise ValueError("Project/game title is required for a custom analysis")

    game = GameInput(
        name=title,
        genre=_clean_custom_context(genre, "Genre"),
        platforms=_clean_custom_platforms(platforms),
        target_market=_clean_custom_context(target_market, "Target market"),
        audience=_clean_custom_context(audience, "Audience"),
        business_question=_clean_custom_context(business_question, "Business question"),
        source_label="Custom upload project title",
    )
    competitors = _parse_competitors(
        _decode_upload(competitor_csv, competitor_filename, "Competitor CSV"),
        competitor_filename,
    )
    feedback = _parse_feedback_upload(feedback_txt, feedback_filename)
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
