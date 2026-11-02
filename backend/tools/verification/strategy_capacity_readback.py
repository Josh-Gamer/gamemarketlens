"""Pure verification of retained terminal events and lease receipts."""

from datetime import datetime
from typing import Any


def verify_completed_lease(
    job: dict[str, Any],
    events: list[dict[str, Any]],
    renewals: list[dict[str, Any]],
    *,
    allow_one_unavailable: bool = False,
) -> dict[str, Any]:
    """Prove one live owner through completion, allowing only post-close denial."""
    assert job["state"] == "completed" and job["fence"] == 2
    assert job["worker_id"] is None and job["lease_expires_at"] is None
    assert job["reservation_pending"] is False
    identity = job["request_id"]
    closed = datetime.fromisoformat(job["closed_at"])
    lifecycle = [
        row
        for row in events
        if row["request_id"] == identity and row["action"] != "phase"
    ]
    assert [row["action"] for row in lifecycle] == ["accepted", "claimed", "completed"]
    assert datetime.fromisoformat(lifecycle[-1]["occurred_at"]) == closed
    rows = [row for row in renewals if row["request_id"] == identity]
    assert rows and len(rows) % 2 == 0
    assert len({row["worker_id"] for row in rows}) == 1
    assert all(row["fence"] == 1 and row["forced"] is False for row in rows)
    confirmed = datetime.fromisoformat(rows[0]["initial_expires_at"])
    margins, accepted, denied, unavailable = [], 0, 0, 0
    for index in range(0, len(rows), 2):
        begin, result = rows[index : index + 2]
        assert begin["event"] == "begin"
        assert result["event"] in {"returned", "unavailable"}
        started = datetime.fromisoformat(begin["at"])
        returned = datetime.fromisoformat(result["at"])
        assert started <= returned
        if result["event"] == "unavailable":
            unavailable += 1
            assert allow_one_unavailable and unavailable == 1
            assert result["category"] == "PersistenceUnavailableError"
            assert started < closed and returned < confirmed
            # A failed receipt adds no authority: retain the last confirmed expiry.
            continue
        if result["accepted"] is True:
            expiry = datetime.fromisoformat(result["expires_at"])
            assert started < closed and returned < confirmed < expiry
            margins.append((confirmed - returned).total_seconds())
            confirmed = expiry
            accepted += 1
        else:
            # The terminal trigger clears the worker and advances its fence.
            # A later heartbeat must be denied, not recreate the closed lease.
            assert result["accepted"] is False and result["expires_at"] is None
            assert closed <= started and closed < confirmed
            denied += 1
    assert accepted > 0 and closed < confirmed
    return dict(
        request_id=identity,
        accepted_renewals=accepted,
        unavailable_renewals=unavailable,
        post_close_denials=denied,
        minimum_confirmed_margin_seconds=min(margins),
        completion_margin_seconds=(confirmed - closed).total_seconds(),
    )
