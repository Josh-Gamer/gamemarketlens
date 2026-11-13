"""Prove an execution interval from accepted leases and its owned end receipt."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any


def verify_interval(
    selected: Sequence[dict[str, Any]], end: datetime
) -> dict[str, int | float]:
    assert selected and len(selected) % 2 == 0
    confirmed = datetime.fromisoformat(selected[0]["initial_expires_at"])
    failed, recovered, accepted = [], 0, 0
    for index in range(0, len(selected), 2):
        begin, result = selected[index : index + 2]
        assert begin["event"] == "begin"
        assert begin["worker_id"] == result["worker_id"]
        assert begin["fence"] == result["fence"]
        assert begin["request_id"] == result["request_id"]
        started = datetime.fromisoformat(begin["at"])
        finished = datetime.fromisoformat(result["at"])
        assert started <= finished
        if result["event"] == "unavailable":
            assert result["category"] == "PersistenceUnavailableError"
            assert finished < confirmed
            failed.append(finished)
            continue
        assert result["event"] == "returned"
        if result["accepted"]:
            expires = datetime.fromisoformat(result["expires_at"])
            assert started < end and finished < confirmed <= expires
            recovered += len(failed)
            failed.clear()
            confirmed = expires
            accepted += 1
        else:
            # An already started renewal can race the owned pause/close receipt.
            # A null response never grants a replacement lease.
            assert end <= finished and result["expires_at"] is None
    assert accepted > 0 and end < confirmed
    # The caller independently proves the exact owned pause/terminal transition.
    # That transition can end the interval before another renewal is necessary.
    # Keep these failures distinct from successful same-fence renewal recovery.
    assert all(finished < end for finished in failed)
    return dict(
        accepted=accepted,
        recovered_failures=recovered,
        failures_followed_by_owned_end=len(failed),
        end_margin_seconds=(confirmed - end).total_seconds(),
    )
