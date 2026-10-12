"""Batch read safety boundaries, not fee or production database acceptance."""

import json
from copy import deepcopy
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.administration_notifications import (
    ApplyNotificationBatch,
    NotificationBatchStatus,
    NotificationReadState,
    PrepareNotificationBatch,
)

INCIDENT = "00000000-0000-0000-0000-000000000001"
REQUEST = "00000000-0000-0000-0000-000000000002"
SNAPSHOT = "00000000-0000-0000-0000-000000000003"


def observation() -> dict[str, object]:
    return {
        "incident_id": INCIDENT,
        "revision": 12,
        "notification_revision": 3,
        "notification_kind": "fault",
        "attention_mask": 1,
    }


@pytest.mark.parametrize(
    ("notification", "mask", "read_revision", "read_mask", "unread"),
    [
        (3, 1, 3, 1, False),  # Nine process updates do not relight the badge.
        (11, 1, 3, 1, True),  # A new final outcome remains unread.
        (3, 3, 3, 1, True),  # Risk escalation survives an older acknowledgement.
        (3, 0, 3, 1, False),  # Risk disappearing does not itself create unread.
        (0, 0, 0, 0, False),  # Timeline-only item.
        (0, 1, 0, 0, True),  # A timed risk boundary can notify without a new event.
    ],
)
def test_read_state_separates_progress_and_new_attention(
    notification: int, mask: int, read_revision: int, read_mask: int, unread: bool
) -> None:
    body = observation() | {
        "notification_revision": notification,
        "notification_kind": "outcome" if notification else None,
        "attention_mask": mask,
        "acknowledged_revision": read_revision,
        "acknowledged_mask": read_mask,
        "unread": unread,
    }
    result = NotificationReadState.model_validate_json(json.dumps(body))
    assert result.unread is unread
    body["unread"] = not unread
    with pytest.raises(ValidationError):
        NotificationReadState.model_validate_json(json.dumps(body))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("revision", 0),
        ("revision", True),
        ("notification_revision", 13),
        ("notification_revision", -1),
        ("notification_revision", 0),
        ("notification_kind", None),
        ("attention_mask", 4),
        ("attention_mask", True),
        ("incident_id", str(UUID(int=0))),
    ],
)
def test_page_rejects_invalid_observation(field: str, value: object) -> None:
    item = observation() | {field: value}
    with pytest.raises(ValidationError):
        PrepareNotificationBatch.model_validate_json(
            json.dumps({"request_id": REQUEST, "scope": "page", "items": [item]})
        )


def test_page_preserves_exact_old_revision_and_mask() -> None:
    value = PrepareNotificationBatch.model_validate_json(
        json.dumps({"request_id": REQUEST, "scope": "page", "items": [observation()]})
    )
    assert value.items[0].revision == 12
    assert value.items[0].notification_revision == 3
    assert value.items[0].attention_mask == 1
    assert "actor_user_id" not in value.model_fields_set


@pytest.mark.parametrize(
    ("scope", "items"),
    [
        ("page", []),
        ("all", [observation()]),
        ("page", [observation(), observation()]),
        (
            "page",
            [observation() | {"incident_id": str(UUID(int=i + 1))} for i in range(11)],
        ),
    ],
)
def test_capture_rejects_ambiguous_or_unbounded_selection(
    scope: str, items: list[dict[str, object]]
) -> None:
    with pytest.raises(ValidationError):
        PrepareNotificationBatch.model_validate_json(
            json.dumps({"request_id": REQUEST, "scope": scope, "items": items})
        )


def test_all_capture_does_not_accept_client_watermarks_or_actor() -> None:
    body = {"request_id": REQUEST, "scope": "all", "items": []}
    assert PrepareNotificationBatch.model_validate_json(json.dumps(body)).items == ()
    for extra in (
        {"actor_user_id": INCIDENT},
        {"before_revision": 400},
        {"before_time": "2026-10-11T22:00:00Z"},
        {"owner_user_id": INCIDENT},
    ):
        with pytest.raises(ValidationError):
            PrepareNotificationBatch.model_validate_json(json.dumps(body | extra))


def status() -> dict[str, Any]:
    return {
        "snapshot": {
            "snapshot_id": SNAPSHOT,
            "scope": "all",
            "observed_at": "2026-10-11T22:00:00Z",
            "expires_at": "2026-10-11T22:05:00Z",
            "item_count": 11,
        },
        "observed_at": "2026-10-11T22:05:00Z",
        "state": "expired",
        "receipt": None,
    }


def test_expiry_boundary_and_committed_receipt_are_distinct() -> None:
    value = status()
    expired = NotificationBatchStatus.model_validate_json(json.dumps(value))
    assert expired.state == "expired"
    value["state"] = "ready"
    with pytest.raises(ValidationError):
        NotificationBatchStatus.model_validate_json(json.dumps(value))
    value["state"] = "applied"
    value["receipt"] = {
        "snapshot_id": SNAPSHOT,
        "request_id": REQUEST,
        "acknowledged_at": "2026-10-11T22:04:59Z",
        "acknowledged_count": 11,
    }
    value["observed_at"] = "2026-10-12T22:05:00Z"
    result = NotificationBatchStatus.model_validate_json(json.dumps(value))
    assert result.receipt is not None
    assert result.receipt.request_id == UUID(REQUEST)
    assert result.state == "applied"


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("snapshot", "item_count"), 5001),
        (("snapshot", "scope"), "page"),
        (("snapshot", "expires_at"), "2026-10-11T22:06:00Z"),
        (("snapshot", "observed_at"), "2026-10-11T22:00:00"),
        (("observed_at",), "2026-10-11T21:59:59Z"),
        (("state",), "applied"),
        (("receipt",), {}),
    ],
)
def test_status_rejects_wrong_counts_clocks_and_missing_receipts(
    path: tuple[str, ...], value: object
) -> None:
    body = status()
    target = body if len(path) == 1 else body[path[0]]
    target[path[-1]] = value
    with pytest.raises(ValidationError):
        NotificationBatchStatus.model_validate_json(json.dumps(body))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("snapshot_id", INCIDENT),
        ("acknowledged_count", 12),
        ("acknowledged_at", "2026-10-11T22:05:00Z"),
        ("acknowledged_at", "2026-10-11T21:59:59Z"),
        ("request_id", str(UUID(int=0))),
    ],
)
def test_unrelated_late_or_incomplete_receipt_is_not_success(
    field: str, value: object
) -> None:
    body = deepcopy(status())
    body["state"] = "applied"
    body["receipt"] = {
        "snapshot_id": SNAPSHOT,
        "request_id": REQUEST,
        "acknowledged_at": "2026-10-11T22:04:00Z",
        "acknowledged_count": 11,
    } | {field: value}
    with pytest.raises(ValidationError):
        NotificationBatchStatus.model_validate_json(json.dumps(body))


def test_apply_request_cannot_replace_the_saved_snapshot() -> None:
    body = {"snapshot_id": SNAPSHOT, "request_id": REQUEST}
    request = ApplyNotificationBatch.model_validate_json(json.dumps(body))
    assert request.snapshot_id == UUID(SNAPSHOT)
    for extra in (
        {"items": [observation()]},
        {"scope": "all"},
        {"actor_user_id": INCIDENT},
    ):
        with pytest.raises(ValidationError):
            ApplyNotificationBatch.model_validate_json(json.dumps(body | extra))
