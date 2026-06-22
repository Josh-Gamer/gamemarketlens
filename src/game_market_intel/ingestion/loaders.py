"""Load the bounded JSON, CSV, and TXT inputs used by the first slice."""

import csv
import json
from pathlib import Path
from typing import Any

from game_market_intel.models import CompetitorInput, GameInput, PlayerFeedbackInput

_REQUIRED_COMPETITOR_COLUMNS = {
    "name",
    "genre",
    "platforms",
    "positioning",
    "differentiators",
    "source_label",
    "source_url",
}


def _split_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(";") if item.strip())


def _load_game(path: Path) -> GameInput:
    try:
        payload: Any = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed game JSON in {path}: {exc.msg}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return GameInput.model_validate(payload)


def _load_competitors(path: Path) -> tuple[CompetitorInput, ...]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = set(reader.fieldnames or ())
        missing = _REQUIRED_COMPETITOR_COLUMNS - columns
        if missing:
            raise ValueError(
                f"Competitor CSV {path} is missing columns: "
                + ", ".join(sorted(missing))
            )
        records = tuple(
            CompetitorInput.model_validate(
                {
                    "name": row.get("name") or "",
                    "genre": row.get("genre") or "",
                    "platforms": _split_list(row.get("platforms") or ""),
                    "positioning": row.get("positioning") or "",
                    "differentiators": _split_list(row.get("differentiators") or ""),
                    "source_label": row.get("source_label") or "",
                    "source_url": row.get("source_url") or "",
                }
            )
            for row in reader
            if any(value and value.strip() for value in row.values())
        )
    if not records:
        raise ValueError(f"Competitor CSV {path} contains no records")
    return records


def _load_feedback(path: Path) -> tuple[PlayerFeedbackInput, ...]:
    records: list[PlayerFeedbackInput] = []
    for line_number, raw_line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not raw_line.strip():
            continue
        if "\t" not in raw_line:
            raise ValueError(
                f"Feedback TXT {path} line {line_number} must use "
                "<source label><TAB><feedback>"
            )
        source_label, text = raw_line.split("\t", maxsplit=1)
        records.append(PlayerFeedbackInput(source_label=source_label, text=text))
    if not records:
        raise ValueError(f"Feedback TXT {path} contains no records")
    return tuple(records)


def load_sample_inputs(
    sample_dir: Path,
) -> tuple[GameInput, tuple[CompetitorInput, ...], tuple[PlayerFeedbackInput, ...]]:
    """Load the complete bounded sample dataset from a directory."""

    return (
        _load_game(sample_dir / "game.json"),
        _load_competitors(sample_dir / "competitors.csv"),
        _load_feedback(sample_dir / "player_feedback.txt"),
    )
