"""Readable UTC timestamps for PDF display; saved evidence retains its precision."""

import re
from datetime import UTC, date, datetime


def reader_timestamp(value: date | str) -> str:
    # A supplier date has no clock or zone; do not invent either.
    if isinstance(value, date) and not isinstance(value, datetime):
        return value.isoformat()
    instant = datetime.fromisoformat(value) if isinstance(value, str) else value
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("Publication timestamp requires an explicit time zone.")
    return instant.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


_NOTE_TIMESTAMP = re.compile(
    r"(?<![\w/])\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}"
    r"(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})(?![\w/])"
)


def reader_note_timestamps(text: str) -> str:
    """Format zoned instants in a display copy, preserving other saved wording."""

    def replace(match: re.Match[str]) -> str:
        try:
            return reader_timestamp(match[0])
        except ValueError:
            # Malformed saved values remain visible; never invent an instant.
            return match[0]

    return _NOTE_TIMESTAMP.sub(replace, text)
