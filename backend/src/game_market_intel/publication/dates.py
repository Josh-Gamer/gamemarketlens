"""Readable UTC timestamps for PDF display; saved evidence retains its precision."""

from datetime import UTC, date, datetime


def reader_timestamp(value: date | str) -> str:
    # A supplier date has no clock or zone; do not invent either.
    if isinstance(value, date) and not isinstance(value, datetime):
        return value.isoformat()
    instant = datetime.fromisoformat(value) if isinstance(value, str) else value
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("Publication timestamp requires an explicit time zone.")
    return instant.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
