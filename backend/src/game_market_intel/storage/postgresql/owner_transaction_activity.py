"""Process-local scheduling hints for leases contending with an account transaction."""

from threading import Condition
from uuid import UUID

from sqlalchemy import event
from sqlalchemy.orm import Session, SessionTransaction

_changed = Condition()
_active: dict[UUID, set[object]] = {}
_SESSION_KEY = "gmi_owner_transaction_activity"


def note_owner_transaction(session: Session, owner: UUID) -> None:
    """Track the outer transaction through commit, rollback or close."""
    if not isinstance(session, Session) or not isinstance(
        session.get_transaction(), SessionTransaction
    ):
        return
    markers: dict[UUID, object] = session.info.setdefault(_SESSION_KEY, {})
    if owner not in markers:
        token = object()
        with _changed:
            markers[owner] = token
            _active.setdefault(owner, set()).add(token)


@event.listens_for(Session, "after_transaction_end")
def _transaction_ended(session: Session, transaction: SessionTransaction) -> None:
    if transaction.parent is not None:
        return
    markers = session.info.pop(_SESSION_KEY, None)
    if markers:
        with _changed:
            for owner, token in markers.items():
                _active[owner].remove(token)
                if not _active[owner]:
                    del _active[owner]
            _changed.notify_all()


def wait_for_owner_transactions(owner: UUID, seconds: float) -> bool:
    """Wait only for transactions already in progress. No connection is held."""
    with _changed:
        existing = frozenset(_active.get(owner, ()))
        return _changed.wait_for(
            lambda: existing.isdisjoint(_active.get(owner, ())), timeout=seconds
        )
