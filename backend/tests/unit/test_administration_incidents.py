"""Incident boundary rejects omissions, stale cursors and non-allowlisted facts."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.administration_incidents import (
    IncidentAcknowledgementRequest,
    IncidentPage,
    IncidentQuery,
    IncidentSummary,
    IncidentTimeline,
    IncidentTimelineQuery,
    IsolationEvent,
    IsolationFacts,
)

NOW = datetime(2026, 10, 10, 12, tzinfo=UTC)
SUMMARY = IncidentSummary(
    incident_id=UUID(int=1),
    owner_user_id=UUID(int=2),
    scope="product",
    subject_id=UUID(int=3),
    revision=1,
    acknowledged_revision=0,
    first_recorded_at=NOW,
    last_recorded_at=NOW,
    latest_event="execution_isolated",
)
EVENT = IsolationEvent(
    revision=1,
    event="execution_isolated",
    occurred_at=NOW,
    recorded_at=NOW,
    facts=IsolationFacts(
        operation_kind="research",
        operation_id=UUID(int=4),
        held_at_isolation=100,
        isolated_at=NOW,
        remote_status_known_at=None,
    ),
)
PAGE = IncidentPage(observed_at=NOW, items=(SUMMARY,), next_cursor=None)
TIMELINE = IncidentTimeline(
    observed_at=NOW,
    incident=SUMMARY,
    after_revision=0,
    through_revision=1,
    events=(EVENT,),
    next_after_revision=None,
)
ACK = IncidentAcknowledgementRequest(
    incident_id=SUMMARY.incident_id,
    acknowledged_revision=1,
    request_id=UUID(int=5),
)


@pytest.mark.parametrize(
    "update",
    [
        {"events": ()},
        {"events": (EVENT, EVENT)},
        {"through_revision": 2},
        {"after_revision": 1},
        {"next_after_revision": 1},
        {"events": (EVENT.model_copy(update={"revision": 2}),)},
    ],
)
def test_incomplete_or_duplicated_timeline_cannot_be_success(
    update: dict[str, Any],
) -> None:
    raw = {**TIMELINE.model_dump(), **update}
    with pytest.raises(ValidationError):
        IncidentTimeline.model_validate(raw)


@pytest.mark.parametrize(
    "update",
    [
        {"after_revision": 1},
        {"after_revision": -1},
        {"after_revision": 2, "through_revision": 2},
        {"incident_id": UUID(int=0)},
        {"through_revision": True},
        {"private_body": "not-allowed"},
    ],
)
def test_invalid_cursor_is_not_coerced(update: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        IncidentTimelineQuery(**{"incident_id": SUMMARY.incident_id, **update})


def test_safe_roundtrip_preserves_unknown_fee_and_read_state() -> None:
    result = IncidentTimeline.model_validate_json(TIMELINE.model_dump_json())
    assert result == TIMELINE
    assert result.incident.acknowledged_revision == 0
    assert result.events[0].event == "execution_isolated"
    assert "actual_units" not in result.events[0].facts.model_dump()
    assert IncidentPage.model_validate_json(PAGE.model_dump_json()) == PAGE
    assert IncidentQuery().cursor is None


@pytest.mark.parametrize(
    "field", ["response_id", "observation", "report_body", "email"]
)
def test_private_or_unreviewed_facts_fail_closed(field: str) -> None:
    raw = TIMELINE.model_dump(mode="json")
    raw["events"][0]["facts"][field] = "PRIVATE"
    with pytest.raises(ValidationError):
        IncidentTimeline.model_validate_json(json.dumps(raw))


def test_naive_and_non_utc_source_dates_fail_closed() -> None:
    for value in (
        NOW.replace(tzinfo=None),
        NOW.astimezone(timezone(timedelta(hours=1))),
    ):
        with pytest.raises(ValidationError):
            IsolationFacts(**{**EVENT.facts.model_dump(), "isolated_at": value})


def test_list_order_and_future_acknowledgement_are_rejected() -> None:
    with pytest.raises(ValidationError):
        IncidentPage(observed_at=NOW, items=(SUMMARY, SUMMARY), next_cursor=None)
    with pytest.raises(ValidationError):
        IncidentSummary(**{**SUMMARY.model_dump(), "acknowledged_revision": 2})
