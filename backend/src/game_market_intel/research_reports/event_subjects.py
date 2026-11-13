"""Named event subjects, never proof that a feed item concerns that subject.

The execution owner derives these names from sealed original/identity records.
Exact inventory checks below bind a model input; they do not replace that owner
or semantic review of the event's action, participants and supporting content.
"""

from __future__ import annotations

from pydantic import Field, field_validator

from game_market_intel.research_reports.strategy_contract import Hash, Key
from game_market_intel.sources.itad_projection import Closed


class EventSubject(Closed):
    subject_id: Key
    name: str = Field(min_length=1, max_length=200)
    identity_sha256: Hash

    @field_validator("name")
    @classmethod
    def meaningful_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Event subject name is unavailable.")
        return value


def require_event_subjects(
    subjects: tuple[EventSubject, ...], source_subject_ids: tuple[str, ...]
) -> None:
    """Require the exact named manifest of model-permitted retained sources."""
    ids = tuple(row.subject_id for row in subjects)
    if not 1 <= len(subjects) <= 6 or ids != tuple(sorted(set(source_subject_ids))):
        raise ValueError("Event subject manifest differs from retained evidence.")
