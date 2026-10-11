"""Attention is an acknowledgement view, not recovery or zero-fee evidence."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.administration_attention import IncidentAttention

NOW = datetime(2026, 10, 10, 12, tzinfo=UTC)


def snapshot(**updates: Any) -> dict[str, Any]:
    return (
        dict(
            incident_id=UUID(int=1),
            owner_user_id=UUID(int=2),
            revision=4,
            observed_at=NOW,
            cost_state="pending_cost",
            pending_since=NOW - timedelta(days=1),
            recent_incidents=0,
            attention_mask=1,
            acknowledged_revision=4,
            acknowledged_mask=0,
            unread=True,
        )
        | updates
    )


def test_time_escalation_is_unread_without_a_new_history_revision() -> None:
    result = IncidentAttention.model_validate(snapshot())
    assert result.unread and result.revision == result.acknowledged_revision
    read = IncidentAttention.model_validate(snapshot(acknowledged_mask=1, unread=False))
    assert (
        read.cost_state == "pending_cost" and read.pending_since == result.pending_since
    )


def test_escalation_decrease_does_not_create_another_unread_notification() -> None:
    result = IncidentAttention.model_validate(
        snapshot(
            cost_state="no_pending_cost",
            pending_since=None,
            attention_mask=0,
            acknowledged_mask=3,
            unread=False,
        )
    )
    assert not result.unread
    # A later journal revision still needs acknowledgement.
    assert IncidentAttention.model_validate(
        {**result.model_dump(), "revision": 5, "unread": True}
    ).unread


@pytest.mark.parametrize(
    "updates",
    [
        {"cost_state": "no_pending_cost"},
        {"pending_since": None},
        {"pending_since": NOW + timedelta(seconds=1)},
        {"pending_since": NOW.replace(tzinfo=None)},
        {"attention_mask": 0},
        {"attention_mask": True},
        {"recent_incidents": 3},
        {"recent_incidents": -1},
        {"acknowledged_mask": 4},
        {"acknowledged_revision": 5},
        {"unread": False},
        {"private_body": "not accepted"},
    ],
)
def test_inconsistent_or_private_snapshots_are_refused(updates: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        IncidentAttention.model_validate(snapshot(**updates))


@pytest.mark.parametrize("missing", [True, False])
def test_hour_burst_and_day_boundary_are_independent(missing: bool) -> None:
    value = snapshot(
        cost_state="records_missing" if missing else "pending_cost",
        pending_since=NOW - timedelta(days=1) + timedelta(microseconds=1),
        recent_incidents=3,
        attention_mask=2,
    )
    assert IncidentAttention.model_validate(value).attention_mask == 2
    value.update(pending_since=NOW - timedelta(days=1), attention_mask=3)
    assert IncidentAttention.model_validate(value).attention_mask == 3
