"""A lease may yield to existing local transactions without acquiring authority."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from game_market_intel.storage.postgresql import owner_transaction_activity as activity


@pytest.mark.parametrize("end", ["commit", "rollback", "close"])
def test_marker_survives_savepoint_and_is_removed_on_outer_end(end: str) -> None:
    owner, other = uuid4(), uuid4()
    with Session() as session:
        session.begin()
        with session.begin_nested():
            activity.note_owner_transaction(session, owner)
            activity.note_owner_transaction(session, owner)
        assert not activity.wait_for_owner_transactions(owner, 0)
        assert activity.wait_for_owner_transactions(other, 0)
        getattr(session, end)()
        assert activity.wait_for_owner_transactions(owner, 0)


def test_later_transactions_cannot_starve_a_waiting_heartbeat(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = uuid4()
    waiting = Event()
    wait = activity._changed.wait

    def observed(timeout: float | None = None) -> bool:
        waiting.set()
        return wait(timeout)

    monkeypatch.setattr(activity._changed, "wait", observed)
    with Session() as first, Session() as later, ThreadPoolExecutor(1) as pool:
        first.begin()
        activity.note_owner_transaction(first, owner)
        finished = pool.submit(activity.wait_for_owner_transactions, owner, 2)
        assert waiting.wait(1)
        later.begin()
        activity.note_owner_transaction(later, owner)
        first.commit()
        assert finished.result(timeout=1)
        assert not activity.wait_for_owner_transactions(owner, 0)
    assert activity.wait_for_owner_transactions(owner, 0)
